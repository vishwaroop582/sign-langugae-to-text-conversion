"""
MediaPipe Hand Detection Utilities
Provides hand landmark detection and normalization for gesture recognition
Configured for single-hand detection (Phase 1)
"""

import os
import time
from typing import Optional, Tuple, List
import numpy as np
import cv2

# MediaPipe imports
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

# Global detector instance
_hand_detector: Optional[vision.HandLandmarker] = None
_detector_initialized = False

# Model path
MODEL_PATH = os.getenv("MODEL_PATH", "./model/hand_landmarker.task")


def initialize_hand_detector() -> bool:
    """
    Initialize the MediaPipe Hand Landmarker
    Returns True if successful, False otherwise
    """
    global _hand_detector, _detector_initialized
    
    try:
        # Check if model file exists
        if not os.path.exists(MODEL_PATH):
            print(f"⚠️ Model file not found at {MODEL_PATH}")
            print("📥 Downloading hand_landmarker.task...")
            if not download_model():
                return False
        
        # Create hand landmarker options
        base_options = python.BaseOptions(
            model_asset_path=MODEL_PATH
        )
        
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.IMAGE,  # Process individual frames
            num_hands=1,  # Single hand detection (Phase 1)
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5
        )
        
        _hand_detector = vision.HandLandmarker.create_from_options(options)
        _detector_initialized = True
        
        print("✅ Hand detector initialized successfully")
        return True
        
    except Exception as e:
        print(f"❌ Failed to initialize hand detector: {e}")
        _detector_initialized = False
        return False


def download_model() -> bool:
    """Download the MediaPipe hand landmarker model"""
    import urllib.request
    
    model_url = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
    
    try:
        # Create model directory
        os.makedirs(os.path.dirname(MODEL_PATH) or "./model", exist_ok=True)
        
        print(f"📥 Downloading from {model_url}...")
        urllib.request.urlretrieve(model_url, MODEL_PATH)
        print(f"✅ Model downloaded to {MODEL_PATH}")
        return True
        
    except Exception as e:
        print(f"❌ Failed to download model: {e}")
        return False


def detector_available() -> bool:
    """Check if the hand detector is available"""
    return _detector_initialized and _hand_detector is not None


def detect_hands(frame: np.ndarray) -> Tuple[Optional[List[List[float]]], Optional[str]]:
    """
    Detect hands in a frame and return normalized landmarks
    
    Args:
        frame: BGR image from OpenCV (numpy array)
    
    Returns:
        Tuple of (landmarks, handedness):
        - landmarks: List of 21 [x, y, z] coordinates, normalized
        - handedness: "Left" or "Right" (from camera's perspective)
        
        Returns (None, None) if no hand detected
    """
    global _hand_detector
    
    if not detector_available():
        return None, None
    
    try:
        # Convert BGR to RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Create MediaPipe Image
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        
        # Detect hands
        result = _hand_detector.detect(mp_image)
        
        # Check if hands detected
        if not result.hand_landmarks or len(result.hand_landmarks) == 0:
            return None, None
        
        # Get first hand (single-hand mode)
        hand_landmarks = result.hand_landmarks[0]
        
        # Get handedness
        handedness = "Right"
        if result.handedness and len(result.handedness) > 0:
            handedness = result.handedness[0][0].category_name
        
        # Extract landmarks as list of [x, y, z]
        landmarks = []
        for lm in hand_landmarks:
            landmarks.append([lm.x, lm.y, lm.z])
        
        return landmarks, handedness
        
    except Exception as e:
        print(f"❌ Hand detection error: {e}")
        return None, None


def normalize_landmarks(landmarks: List[List[float]]) -> Optional[List[float]]:
    """
    Normalize hand landmarks for gesture classification
    
    Normalization process:
    1. Center on wrist (landmark 0)
    2. Scale by palm size (wrist to middle finger MCP distance)
    3. Flatten to 63-element feature vector
    
    Args:
        landmarks: List of 21 [x, y, z] coordinates
    
    Returns:
        Normalized feature vector of 63 floats, or None if invalid
    """
    if landmarks is None or len(landmarks) != 21:
        return None
    
    try:
        # Convert to numpy for easier math
        points = np.array(landmarks)
        
        # Center on wrist (landmark 0)
        wrist = points[0]
        centered = points - wrist
        
        # Scale by palm size (wrist to middle finger MCP - landmark 9)
        mcp_middle = centered[9]
        scale = np.linalg.norm(mcp_middle)
        
        if scale > 0:
            normalized = centered / scale
        else:
            normalized = centered
        
        # Flatten to 1D vector (63 elements: 21 landmarks × 3 coords)
        feature_vector = normalized.flatten().tolist()
        
        return feature_vector
        
    except Exception as e:
        print(f"❌ Normalization error: {e}")
        return None


def calculate_finger_states(landmarks: List[List[float]], handedness: str = "Right") -> dict:
    """
    Calculate which fingers are extended using distance-based detection.
    More robust than simple y-comparison.
    
    Args:
        landmarks: List of 21 [x, y, z] coordinates
        handedness: "Left" or "Right" (affects thumb detection)
    
    Returns dict with finger states:
    - thumb: bool
    - index: bool
    - middle: bool
    - ring: bool
    - pinky: bool
    """
    if landmarks is None or len(landmarks) != 21:
        return {}
    
    try:
        points = np.array(landmarks)
        wrist = points[0]
        
        # Calculate palm scale for normalization
        middle_mcp = points[9]
        scale = np.linalg.norm(middle_mcp - wrist)
        if scale < 0.01:
            return {}
        
        def is_finger_extended(tip_idx: int, pip_idx: int, mcp_idx: int) -> bool:
            """Check if finger is extended based on distances from wrist"""
            tip_dist = np.linalg.norm(points[tip_idx] - wrist)
            pip_dist = np.linalg.norm(points[pip_idx] - wrist)
            mcp_dist = np.linalg.norm(points[mcp_idx] - wrist)
            
            # Tip should be further from wrist than PIP, and PIP further than MCP
            # Also check that tip-pip distance is significant
            return (tip_dist > pip_dist > mcp_dist) and ((tip_dist - pip_dist) > 0.05 * scale)
        
        def is_thumb_extended() -> bool:
            """Check if thumb is extended - uses both distance and angle"""
            thumb_tip = points[4]
            thumb_ip = points[3]
            thumb_mcp = points[2]
            index_mcp = points[5]
            
            # Distance from wrist
            tip_dist = np.linalg.norm(thumb_tip - wrist)
            ip_dist = np.linalg.norm(thumb_ip - wrist)
            
            dist_check = tip_dist > ip_dist and (tip_dist - ip_dist) > 0.04 * scale
            
            # Also check thumb is away from palm (towards x direction)
            thumb_vec = thumb_tip - thumb_mcp
            palm_vec = index_mcp - wrist
            
            # Cross product z-component tells us if thumb is out
            cross_z = thumb_vec[0] * palm_vec[1] - thumb_vec[1] * palm_vec[0]
            
            # Direction depends on handedness
            if handedness == "Right":
                angle_check = cross_z > 0  # Thumb should be to the left of palm direction
            else:
                angle_check = cross_z < 0  # Opposite for left hand
            
            return dist_check and angle_check
        
        thumb_extended = is_thumb_extended()
        index_extended = is_finger_extended(8, 6, 5)
        middle_extended = is_finger_extended(12, 10, 9)
        ring_extended = is_finger_extended(16, 14, 13)
        pinky_extended = is_finger_extended(20, 18, 17)
        
        return {
            "thumb": bool(thumb_extended),
            "index": bool(index_extended),
            "middle": bool(middle_extended),
            "ring": bool(ring_extended),
            "pinky": bool(pinky_extended)
        }
        
    except Exception as e:
        print(f"❌ Finger state calculation error: {e}")
        return {}


def get_landmark_connections() -> List[Tuple[int, int]]:
    """
    Get the connections between landmarks for visualization
    Returns list of (start_idx, end_idx) tuples
    """
    return [
        # Thumb
        (0, 1), (1, 2), (2, 3), (3, 4),
        # Index finger
        (0, 5), (5, 6), (6, 7), (7, 8),
        # Middle finger
        (0, 9), (9, 10), (10, 11), (11, 12),
        # Ring finger
        (0, 13), (13, 14), (14, 15), (15, 16),
        # Pinky
        (0, 17), (17, 18), (18, 19), (19, 20),
        # Palm
        (5, 9), (9, 13), (13, 17)
    ]


# Landmark names for reference
LANDMARK_NAMES = [
    "WRIST",
    "THUMB_CMC", "THUMB_MCP", "THUMB_IP", "THUMB_TIP",
    "INDEX_MCP", "INDEX_PIP", "INDEX_DIP", "INDEX_TIP",
    "MIDDLE_MCP", "MIDDLE_PIP", "MIDDLE_DIP", "MIDDLE_TIP",
    "RING_MCP", "RING_PIP", "RING_DIP", "RING_TIP",
    "PINKY_MCP", "PINKY_PIP", "PINKY_DIP", "PINKY_TIP"
]
