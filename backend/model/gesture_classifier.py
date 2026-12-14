"""
Gesture Classification Module
Provides base classifier and dummy implementation for ASL/BSL gesture recognition
"""

import os
import random
from abc import ABC, abstractmethod
from typing import Tuple, Optional, List, Dict
import numpy as np
import joblib
import json
import cv2
import tensorflow as tf

from mediapipe_utils import normalize_landmarks, calculate_finger_states


# ============================================================================
# ASL Static Letter Classification (Rule-Based)
# ============================================================================

def _dist(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.linalg.norm(a - b))


def _angle(v1: np.ndarray, v2: np.ndarray) -> float:
    """Return angle between vectors in degrees"""
    denom = (np.linalg.norm(v1) * np.linalg.norm(v2))
    if denom == 0:
        return 180.0
    cos_theta = np.clip(np.dot(v1, v2) / denom, -1.0, 1.0)
    return float(np.degrees(np.arccos(cos_theta)))


def _finger_curl_angle(points: np.ndarray, mcp: int, pip: int, dip: int, tip: int) -> float:
    """Calculate the curl angle of a finger (0 = straight, higher = more curled)"""
    vec1 = points[pip] - points[mcp]
    vec2 = points[dip] - points[pip]
    vec3 = points[tip] - points[dip]
    angle1 = _angle(vec1, vec2)
    angle2 = _angle(vec2, vec3)
    return (angle1 + angle2) / 2.0


def _finger_extended(points: np.ndarray, wrist_idx: int, mcp: int, pip: int, dip: int, tip: int, scale: float) -> bool:
    """Check if finger is extended using multiple criteria"""
    wrist = points[wrist_idx]
    tip_d = _dist(points[tip], wrist)
    pip_d = _dist(points[pip], wrist)
    mcp_d = _dist(points[mcp], wrist)
    
    # Distance-based check
    dist_extended = (tip_d > pip_d > mcp_d) and ((tip_d - pip_d) > 0.08 * scale)
    
    # Curl angle check (finger should be relatively straight)
    curl = _finger_curl_angle(points, mcp, pip, dip, tip)
    curl_extended = curl < 45  # Less than 45 degrees average curl
    
    # Both criteria should agree for robustness
    return dist_extended and curl_extended


def _finger_curled(points: np.ndarray, mcp: int, pip: int, dip: int, tip: int, scale: float) -> bool:
    """Check if finger is curled (bent inward)"""
    curl = _finger_curl_angle(points, mcp, pip, dip, tip)
    return curl > 60  # More than 60 degrees = definitely curled


def _thumb_extended(points: np.ndarray, wrist_idx: int, cmc: int, mcp: int, ip: int, tip: int, scale: float) -> bool:
    """Check if thumb is extended using multiple criteria"""
    wrist = points[wrist_idx]
    tip_d = _dist(points[tip], wrist)
    ip_d = _dist(points[ip], wrist)
    mcp_d = _dist(points[mcp], wrist)
    
    # Distance-based check
    dist_extended = (tip_d > ip_d > mcp_d) and ((tip_d - ip_d) > 0.06 * scale)
    
    # Angle check: thumb should be away from palm
    thumb_vec = points[tip] - points[cmc]
    index_mcp = points[5]
    palm_vec = index_mcp - wrist
    thumb_palm_angle = _angle(thumb_vec, palm_vec)
    angle_extended = thumb_palm_angle > 30  # Thumb should be at least 30 degrees from palm direction
    
    return dist_extended and angle_extended


def classify_asl_static(landmarks: List[List[float]], handedness: Optional[str] = None) -> Tuple[Optional[str], float]:
    """
    Rule-based classifier for static ASL letters based on standard ASL alphabet.
    Returns (gesture, confidence) or (None, 0.0) if not confident.
    
    Reference: Standard ASL fingerspelling alphabet (A-Y, excluding J and Z which require motion)
    """
    if landmarks is None or len(landmarks) != 21:
        return None, 0.0

    points = np.array(landmarks, dtype=np.float32)

    wrist = points[0]
    middle_mcp = points[9]
    scale = _dist(wrist, middle_mcp) or 1.0
    
    # Minimum scale threshold to filter out bad detections
    if scale < 0.05:
        return None, 0.0

    # Key landmark points
    thumb_cmc = points[1]
    thumb_mcp = points[2]
    thumb_ip = points[3]
    thumb_tip = points[4]
    
    index_mcp = points[5]
    index_pip = points[6]
    index_dip = points[7]
    index_tip = points[8]
    
    middle_mcp_pt = points[9]
    middle_pip = points[10]
    middle_dip = points[11]
    middle_tip = points[12]
    
    ring_mcp = points[13]
    ring_pip = points[14]
    ring_dip = points[15]
    ring_tip = points[16]
    
    pinky_mcp = points[17]
    pinky_pip = points[18]
    pinky_dip = points[19]
    pinky_tip = points[20]

    # Finger extension states
    thumb_ext = _thumb_extended(points, 0, 1, 2, 3, 4, scale)
    index_ext = _finger_extended(points, 0, 5, 6, 7, 8, scale)
    middle_ext = _finger_extended(points, 0, 9, 10, 11, 12, scale)
    ring_ext = _finger_extended(points, 0, 13, 14, 15, 16, scale)
    pinky_ext = _finger_extended(points, 0, 17, 18, 19, 20, scale)
    
    # Finger curl states
    index_curled = _finger_curled(points, 5, 6, 7, 8, scale)
    middle_curled = _finger_curled(points, 9, 10, 11, 12, scale)
    ring_curled = _finger_curled(points, 13, 14, 15, 16, scale)
    pinky_curled = _finger_curled(points, 17, 18, 19, 20, scale)
    
    # Curl angles for more precise detection
    index_curl = _finger_curl_angle(points, 5, 6, 7, 8)
    middle_curl = _finger_curl_angle(points, 9, 10, 11, 12)
    ring_curl = _finger_curl_angle(points, 13, 14, 15, 16)
    pinky_curl = _finger_curl_angle(points, 17, 18, 19, 20)

    extended_count = sum([thumb_ext, index_ext, middle_ext, ring_ext, pinky_ext])
    curled_count = sum([index_curled, middle_curled, ring_curled, pinky_curled])

    # Normalized distances
    thumb_index_dist = _dist(thumb_tip, index_tip) / scale
    thumb_middle_dist = _dist(thumb_tip, middle_tip) / scale
    thumb_ring_dist = _dist(thumb_tip, ring_tip) / scale
    thumb_pinky_dist = _dist(thumb_tip, pinky_tip) / scale
    index_middle_dist = _dist(index_tip, middle_tip) / scale
    middle_ring_dist = _dist(middle_tip, ring_tip) / scale
    
    # Thumb position relative to index
    thumb_to_index_mcp = _dist(thumb_tip, index_mcp) / scale
    thumb_to_middle_mcp = _dist(thumb_tip, middle_mcp_pt) / scale
    
    # Check if thumb is tucked (close to palm/fingers)
    thumb_tucked = thumb_to_index_mcp < 0.5 and not thumb_ext
    
    # Finger tip heights relative to their MCPs (for detecting pointing direction)
    index_pointing_up = index_tip[1] < index_mcp[1]  # y decreases upward
    middle_pointing_up = middle_tip[1] < middle_mcp_pt[1]
    
    # Angle between thumb and index vectors
    thumb_vec = thumb_tip - thumb_mcp
    index_vec = index_tip - index_mcp
    angle_thumb_index = _angle(thumb_vec, index_vec)
    
    # Check if index and middle are crossed (for R)
    index_middle_crossed = index_tip[0] > middle_tip[0] if handedness == "Right" else index_tip[0] < middle_tip[0]

    # =====================
    # ASL ALPHABET DETECTION (A-Y, excluding J and Z which need motion)
    # =====================

    # --- Y: Thumb and pinky extended, others curled (shaka sign) ---
    if thumb_ext and pinky_ext and not index_ext and not middle_ext and not ring_ext:
        if index_curled and middle_curled and ring_curled:
            return "Y", 0.92

    # --- I: Only pinky extended upward, thumb tucked ---
    if pinky_ext and not index_ext and not middle_ext and not ring_ext:
        if index_curled and middle_curled and ring_curled:
            if not thumb_ext or thumb_tucked:
                return "I", 0.88

    # --- L: Index up + thumb out perpendicular (L shape) ---
    if index_ext and thumb_ext and not middle_ext and not ring_ext and not pinky_ext:
        if angle_thumb_index > 60:  # Wide angle for L
            if middle_curled and ring_curled and pinky_curled:
                return "L", 0.90

    # --- G: Index + thumb pointing forward/sideways (like pointing gun) ---
    # Thumb and index roughly parallel, pointing same direction
    if index_ext and thumb_ext and not middle_ext and not ring_ext and not pinky_ext:
        if angle_thumb_index < 45:  # Thumb and index close together
            if middle_curled and ring_curled:
                return "G", 0.85

    # --- H: Index + middle pointing sideways (horizontal) ---
    if index_ext and middle_ext and not ring_ext and not pinky_ext and not thumb_ext:
        # Check if pointing more horizontal than vertical
        index_horizontal = abs(index_tip[0] - index_mcp[0]) > abs(index_tip[1] - index_mcp[1])
        if index_horizontal and ring_curled and pinky_curled:
            return "H", 0.85

    # --- K: Index + middle in V shape with thumb between them ---
    if index_ext and middle_ext and thumb_ext and not ring_ext and not pinky_ext:
        if index_middle_dist > 0.25:  # Spread apart
            # Thumb should be between index and middle
            return "K", 0.85

    # --- V: Index + middle extended and spread (peace sign), thumb tucked ---
    if index_ext and middle_ext and not ring_ext and not pinky_ext and not thumb_ext:
        if ring_curled and pinky_curled:
            if index_middle_dist > 0.25:  # Spread apart
                if index_pointing_up and middle_pointing_up:
                    return "V", 0.88

    # --- U: Index + middle extended and together, pointing up ---
    if index_ext and middle_ext and not ring_ext and not pinky_ext and not thumb_ext:
        if ring_curled and pinky_curled:
            if index_middle_dist <= 0.25:  # Close together
                if index_pointing_up:
                    return "U", 0.87

    # --- R: Index + middle crossed ---
    if index_ext and middle_ext and not ring_ext and not pinky_ext:
        if index_middle_crossed and index_middle_dist < 0.2:
            return "R", 0.85

    # --- W: Index + middle + ring extended and spread ---
    if index_ext and middle_ext and ring_ext and not pinky_ext:
        if pinky_curled:
            if not thumb_ext or thumb_tucked:
                return "W", 0.87

    # --- B: Four fingers extended upward, thumb tucked across palm ---
    if index_ext and middle_ext and ring_ext and pinky_ext and not thumb_ext:
        if thumb_tucked:
            return "B", 0.90

    # --- D: Index pointing up, thumb + middle/ring form circle ---
    if index_ext and not middle_ext and not ring_ext and not pinky_ext:
        # Thumb should be touching middle finger area
        if thumb_middle_dist < 0.4 or thumb_to_middle_mcp < 0.4:
            if middle_curled and ring_curled and pinky_curled:
                return "D", 0.85

    # --- F: Thumb + index form circle, middle/ring/pinky extended ---
    if middle_ext and ring_ext and pinky_ext and not index_ext:
        if thumb_index_dist < 0.35:  # Thumb and index touching
            return "F", 0.88

    # --- O: All fingers curved to meet thumb (circle shape) ---
    all_close_to_thumb = (thumb_index_dist < 0.45 and 
                          thumb_middle_dist < 0.45 and 
                          thumb_ring_dist < 0.55)
    if all_close_to_thumb and curled_count >= 2:
        if not index_ext and not middle_ext:
            return "O", 0.85

    # --- C: Curved hand shape (like holding a cup) ---
    # Fingers curved but not fully closed, thumb opposed
    if not index_ext and not middle_ext and not ring_ext and not pinky_ext:
        # Check for partial curl (not fully curled like fist)
        avg_curl = (index_curl + middle_curl + ring_curl + pinky_curl) / 4
        if 30 < avg_curl < 80:  # Partially curved
            if 0.4 < thumb_index_dist < 1.0:  # Gap between thumb and fingers
                return "C", 0.82

    # --- A: Fist with thumb alongside (thumb up, resting on side) ---
    if not index_ext and not middle_ext and not ring_ext and not pinky_ext:
        if thumb_ext and curled_count >= 3:
            # Thumb should be beside the fist, not across
            if thumb_tip[1] < index_pip[1]:  # Thumb tip higher than index pip
                return "A", 0.85

    # --- S: Fist with thumb across fingers ---
    if not index_ext and not middle_ext and not ring_ext and not pinky_ext and not thumb_ext:
        if curled_count >= 3:
            if thumb_tucked:  # Thumb across the front
                return "S", 0.83

    # --- E: Fingers curled, thumb tucked under/across ---
    if curled_count >= 3 and not thumb_ext:
        # Fingertips should be near palm/thumb
        avg_tip_to_thumb = (thumb_index_dist + thumb_middle_dist + thumb_ring_dist) / 3
        if avg_tip_to_thumb < 0.5:
            return "E", 0.80

    # --- T: Fist with thumb between index and middle ---
    if not index_ext and not middle_ext and not ring_ext and not pinky_ext:
        thumb_between = (index_pip[0] < thumb_tip[0] < middle_pip[0]) or \
                       (middle_pip[0] < thumb_tip[0] < index_pip[0])
        if thumb_between and curled_count >= 3:
            return "T", 0.82

    # --- N: Fist with thumb under index and middle fingers ---
    if not index_ext and not middle_ext and not ring_ext and not pinky_ext:
        if curled_count >= 3:
            # Thumb should be under/beside index and middle
            thumb_near_index_middle = thumb_to_index_mcp < 0.4 or thumb_to_middle_mcp < 0.4
            if thumb_near_index_middle and not thumb_ext:
                # Check thumb is lower (tucked under)
                if thumb_tip[1] > index_pip[1]:  # Thumb tip lower than index pip
                    return "N", 0.78

    # --- M: Fist with thumb under index, middle, and ring ---
    if not index_ext and not middle_ext and not ring_ext and not pinky_ext:
        if curled_count >= 4:
            # All four fingers over thumb
            if not thumb_ext and thumb_tip[1] > middle_pip[1]:
                return "M", 0.78

    # --- X: Index finger bent/hooked ---
    if not index_ext and not middle_ext and not ring_ext and not pinky_ext:
        # Index should be partially curled (hooked), not fully curled
        if 40 < index_curl < 90 and middle_curled and ring_curled and pinky_curled:
            # Index tip should be visible/forward
            if not thumb_ext:
                return "X", 0.80

    # --- P: Like K but pointing downward ---
    if index_ext and middle_ext and thumb_ext and not ring_ext and not pinky_ext:
        # Check if pointing down
        index_pointing_down = index_tip[1] > index_mcp[1]
        if index_pointing_down:
            return "P", 0.82

    # --- Q: Like G but pointing downward ---
    if index_ext and thumb_ext and not middle_ext and not ring_ext and not pinky_ext:
        if angle_thumb_index < 45:
            index_pointing_down = index_tip[1] > index_mcp[1]
            if index_pointing_down:
                return "Q", 0.80

    # Fallback: no confident detection
    return None, 0.0


# ============================================================================
# Gesture Definitions
# ============================================================================

# ASL Alphabet and common signs (letters only, no numbers)
ASL_GESTURES = {
    "alphabet": list("ABCDEFGHIKLMNOPQRSTUVWXY"),  # Excludes J and Z (require motion)
    "words": [
        "Hello", "Thank You", "Yes", "No", "Please",
        "Sorry", "Help", "Love", "Friend", "Family",
        "Good", "Bad", "More", "Done", "Wait"
    ]
}

# BSL Alphabet and common signs (BSL uses two-handed alphabet, simplified for Phase 1)
BSL_GESTURES = {
    "alphabet": list("ABCDEFGHIKLMNOPQRSTUVWXY"),  # Excludes J and Z (require motion)
    "words": [
        "Hello", "Thank You", "Yes", "No", "Please",
        "Sorry", "Help", "Good", "Bad", "Name",
        "What", "Where", "When", "Who", "Why"
    ]
}


def get_supported_gestures() -> Dict[str, Dict]:
    """Get all supported gestures for each language"""
    return {
        "ASL": ASL_GESTURES,
        "BSL": BSL_GESTURES
    }


# ============================================================================
# Base Classifier
# ============================================================================

class GestureClassifier(ABC):
    """Abstract base class for gesture classifiers"""
    
    def __init__(self, confidence_threshold: float = 0.5):
        self.confidence_threshold = confidence_threshold
        self.last_gesture: Optional[str] = None
        self.gesture_history: List[str] = []
        self.max_history = 10
    
    @abstractmethod
    def predict(
        self, 
        landmarks: List[List[float]], 
        language: str = "ASL",
        handedness: Optional[str] = None
    ) -> Tuple[Optional[str], float]:
        """
        Predict gesture from landmarks
        
        Args:
            landmarks: List of 21 [x, y, z] coordinates
            language: "ASL" or "BSL"
        
        Returns:
            Tuple of (gesture_name, confidence)
        """
        pass
    
    def update_history(self, gesture: str):
        """Add gesture to history"""
        self.gesture_history.append(gesture)
        if len(self.gesture_history) > self.max_history:
            self.gesture_history.pop(0)

    def predict_from_frame(
        self,
        frame: np.ndarray,
        landmarks: Optional[List[List[float]]] = None,
        language: str = "ASL",
        handedness: Optional[str] = None
    ) -> Tuple[Optional[str], float]:
        """Optional frame-based prediction (defaults to landmark-based)."""
        if landmarks is None:
            return None, 0.0
        return self.predict(landmarks, language=language, handedness=handedness)
    
    def get_stable_gesture(self, gesture: str, required_count: int = 3) -> Optional[str]:
        """
        Return gesture only if it's been detected multiple times in a row
        Helps reduce flickering
        """
        self.update_history(gesture)
        
        # Check last N entries
        if len(self.gesture_history) >= required_count:
            recent = self.gesture_history[-required_count:]
            if all(g == gesture for g in recent):
                return gesture
        
        return None


# ============================================================================
# Dummy Classifier (for testing pipeline)
# ============================================================================

class DummyGestureClassifier(GestureClassifier):
    """
    Dummy classifier for testing the pipeline before a real model is trained.
    Uses simple finger state heuristics for basic gestures.
    Falls back to random selection for unknown poses.
    """
    
    def __init__(self, confidence_threshold: float = 0.5):
        super().__init__(confidence_threshold)
        self._frame_count = 0
        self._current_gesture = None
        self._gesture_frames = 0
    
    def predict(
        self, 
        landmarks: List[List[float]], 
        language: str = "ASL",
        handedness: Optional[str] = None
    ) -> Tuple[Optional[str], float]:
        """
        Predict gesture using simple heuristics
        """
        if landmarks is None or len(landmarks) != 21:
            return None, 0.0
        
        self._frame_count += 1
        
        # Prefer ASL static letter classifier for higher accuracy
        if language == "ASL":
            asl_gesture, asl_conf = classify_asl_static(landmarks, handedness)
            if asl_gesture and asl_conf >= self.confidence_threshold:
                self.last_gesture = asl_gesture
                return asl_gesture, asl_conf
        
        # Get finger states for heuristic-based recognition (fallback)
        finger_states = calculate_finger_states(landmarks, handedness or "Right")
        
        if not finger_states:
            return None, 0.0
        
        # Simple heuristic-based gesture recognition
        gesture, confidence = self._heuristic_classify(finger_states, language)
        
        # Apply smoothing - keep gesture for a few frames
        if gesture == self._current_gesture:
            self._gesture_frames += 1
            # Increase confidence for stable gestures
            confidence = min(1.0, confidence + (self._gesture_frames * 0.05))
        else:
            self._current_gesture = gesture
            self._gesture_frames = 1
        
        # Only return if above threshold
        if confidence >= self.confidence_threshold:
            self.last_gesture = gesture
            return gesture, confidence
        
        return self.last_gesture, confidence * 0.5
    
    def _heuristic_classify(
        self, 
        finger_states: dict, 
        language: str
    ) -> Tuple[str, float]:
        """
        Simple finger-state based classification
        Maps common hand poses to ASL letters only (no numbers)
        """
        thumb = finger_states.get("thumb", False)
        index = finger_states.get("index", False)
        middle = finger_states.get("middle", False)
        ring = finger_states.get("ring", False)
        pinky = finger_states.get("pinky", False)
        
        # Count extended fingers
        extended_count = sum([thumb, index, middle, ring, pinky])
        
        # Fist (no fingers extended) - could be 'A' or 'S'
        if extended_count == 0:
            return "S", 0.70
        
        # All fingers extended - open hand (B with thumb out)
        if extended_count == 5:
            return "B", 0.75
        
        # Only index extended - D
        if index and not middle and not ring and not pinky:
            if thumb:
                return "G", 0.75
            return "D", 0.80
        
        # Index and middle extended
        if index and middle and not ring and not pinky:
            if thumb:
                return "K", 0.80
            return "V", 0.80
        
        # Thumb up only - A
        if thumb and not index and not middle and not ring and not pinky:
            return "A", 0.80
        
        # Index, middle, ring extended - W
        if index and middle and ring and not pinky:
            return "W", 0.80
        
        # Index and pinky extended (rock sign) - not a standard letter, skip
        if index and pinky and not middle and not ring:
            return None, 0.0
        
        # Four fingers (no thumb) - B
        if extended_count == 4 and not thumb:
            return "B", 0.80
        
        # Pinky only - I
        if pinky and not index and not middle and not ring:
            return "I", 0.80
        
        # Thumb and pinky - Y
        if thumb and pinky and not index and not middle and not ring:
            return "Y", 0.85
        
        # Default: no confident match
        return None, 0.50


# ============================================================================
# Trained Classifier (RandomForest)
# ============================================================================

class TrainedGestureClassifier(GestureClassifier):
    """
    Trained ML classifier for static ASL letters.
    Expects a joblib payload containing:
    - model: sklearn classifier with predict_proba
    - labels: list[str] mapping class index -> letter
    """

    def __init__(self, model_path: str, confidence_threshold: float = 0.5):
        super().__init__(confidence_threshold)
        payload = joblib.load(model_path)

        if isinstance(payload, dict) and "model" in payload and "labels" in payload:
            self.model = payload["model"]
            self.labels = payload["labels"]
        else:
            self.model = payload
            self.labels = None

        if self.labels is None and hasattr(self.model, "classes_"):
            self.labels = [str(c) for c in self.model.classes_]

        self.supported_letters = set(self.labels or [])

    def predict(
        self,
        landmarks: List[List[float]],
        language: str = "ASL",
        handedness: Optional[str] = None
    ) -> Tuple[Optional[str], float]:
        if landmarks is None or len(landmarks) != 21:
            return None, 0.0

        normalized = normalize_landmarks(landmarks)
        if not normalized:
            return None, 0.0

        features = np.array([normalized], dtype=np.float32)
        try:
            proba = self.model.predict_proba(features)[0]
            best_idx = int(np.argmax(proba))
            confidence = float(proba[best_idx])

            label = None
            if self.labels and best_idx < len(self.labels):
                label = self.labels[best_idx]
            else:
                label = str(self.model.predict(features)[0])

            if confidence >= self.confidence_threshold:
                self.last_gesture = label
                return label, confidence

            return None, 0.0
        except Exception:
            return None, 0.0


# ============================================================================
# CNN Classifier (Raw Images)
# ============================================================================

class CnnGestureClassifier(GestureClassifier):
    """
    CNN-based classifier using raw images (optionally cropped with landmarks).
    Expects a Keras model and labels JSON.
    """

    def __init__(
        self,
        model_path: str,
        labels_path: str,
        confidence_threshold: float = 0.5
    ):
        super().__init__(confidence_threshold)
        self.model = tf.keras.models.load_model(model_path)
        with open(labels_path, "r") as f:
            self.labels = json.load(f)

        input_shape = self.model.input_shape
        self.input_size = (int(input_shape[1]), int(input_shape[2]))

    def _crop_with_landmarks(self, frame: np.ndarray, landmarks: List[List[float]]) -> np.ndarray:
        h, w = frame.shape[:2]
        xs = [p[0] for p in landmarks]
        ys = [p[1] for p in landmarks]
        x_min = max(0, int((min(xs) - 0.15) * w))
        x_max = min(w, int((max(xs) + 0.15) * w))
        y_min = max(0, int((min(ys) - 0.15) * h))
        y_max = min(h, int((max(ys) + 0.15) * h))

        if x_max <= x_min or y_max <= y_min:
            return frame
        return frame[y_min:y_max, x_min:x_max]

    def predict_from_frame(
        self,
        frame: np.ndarray,
        landmarks: Optional[List[List[float]]] = None,
        language: str = "ASL",
        handedness: Optional[str] = None
    ) -> Tuple[Optional[str], float]:
        if frame is None:
            return None, 0.0

        if landmarks is not None:
            frame = self._crop_with_landmarks(frame, landmarks)

        resized = cv2.resize(frame, self.input_size, interpolation=cv2.INTER_AREA)
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        x = rgb.astype(np.float32) / 255.0
        x = np.expand_dims(x, axis=0)

        preds = self.model.predict(x, verbose=0)[0]
        best_idx = int(np.argmax(preds))
        confidence = float(preds[best_idx])

        if confidence >= self.confidence_threshold:
            label = self.labels[best_idx]
            self.last_gesture = label
            return label, confidence

        return None, 0.0


# ============================================================================
# Classifier Factory
# ============================================================================

_classifier_instance: Optional[GestureClassifier] = None


def get_classifier() -> GestureClassifier:
    """Get or create the gesture classifier instance"""
    global _classifier_instance
    
    if _classifier_instance is None:
        # Check for CNN model first
        cnn_model_path = os.getenv("CNN_MODEL_PATH", "./model/gesture_model.keras")
        cnn_labels_path = os.getenv("CNN_LABELS_PATH", "./model/gesture_labels.json")

        if os.path.exists(cnn_model_path) and os.path.exists(cnn_labels_path):
            try:
                threshold = float(os.getenv("CONFIDENCE_THRESHOLD", "0.5"))
                _classifier_instance = CnnGestureClassifier(
                    model_path=cnn_model_path,
                    labels_path=cnn_labels_path,
                    confidence_threshold=threshold
                )
                print("✅ Using CnnGestureClassifier")
            except Exception as e:
                print(f"⚠️ Failed to load CNN model: {e}")

        # Check for trained landmark model
        model_path = os.getenv("GESTURE_MODEL_PATH", "./model/gesture_model.pkl")
        
        if _classifier_instance is None and os.path.exists(model_path):
            try:
                threshold = float(os.getenv("CONFIDENCE_THRESHOLD", "0.5"))
                _classifier_instance = TrainedGestureClassifier(
                    model_path=model_path,
                    confidence_threshold=threshold
                )
                print("✅ Using TrainedGestureClassifier")
            except Exception as e:
                print(f"⚠️ Failed to load trained model: {e}")
        
        # Fall back to dummy classifier
        if _classifier_instance is None:
            threshold = float(os.getenv("CONFIDENCE_THRESHOLD", "0.5"))
            _classifier_instance = DummyGestureClassifier(
                confidence_threshold=threshold
            )
            print("📊 Using DummyGestureClassifier (heuristic-based)")
    
    return _classifier_instance


def reset_classifier():
    """Reset the classifier instance (useful for testing)"""
    global _classifier_instance
    _classifier_instance = None
