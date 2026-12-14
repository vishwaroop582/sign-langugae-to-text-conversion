"""
WebSocket endpoint for real-time sign language detection
Implements frame streaming with keyframe sampling and stability filtering
"""

import asyncio
import time
import json
import numpy as np
import cv2
from typing import Dict, Optional
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from mediapipe_utils import detect_hands, detector_available
from model.gesture_classifier import get_classifier

router = APIRouter()


class ConnectionManager:
    """Manages WebSocket connections for real-time detection"""
    
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.frame_counters: Dict[str, int] = {}
        self.last_gestures: Dict[str, str] = {}
        self.gesture_streaks: Dict[str, int] = {}
        self.last_emitted: Dict[str, Optional[str]] = {}
        self.last_emit_time: Dict[str, float] = {}
    
    async def connect(self, websocket: WebSocket, client_id: str):
        """Accept and register a new connection"""
        await websocket.accept()
        self.active_connections[client_id] = websocket
        self.frame_counters[client_id] = 0
        self.last_gestures[client_id] = None
        self.gesture_streaks[client_id] = 0
        self.last_emitted[client_id] = None
        self.last_emit_time[client_id] = 0.0
        print(f"✅ Client connected: {client_id}")
    
    def disconnect(self, client_id: str):
        """Remove a connection"""
        if client_id in self.active_connections:
            del self.active_connections[client_id]
        if client_id in self.frame_counters:
            del self.frame_counters[client_id]
        if client_id in self.last_gestures:
            del self.last_gestures[client_id]
        if client_id in self.gesture_streaks:
            del self.gesture_streaks[client_id]
        if client_id in self.last_emitted:
            del self.last_emitted[client_id]
        if client_id in self.last_emit_time:
            del self.last_emit_time[client_id]
        print(f"👋 Client disconnected: {client_id}")
    
    def increment_frame(self, client_id: str) -> int:
        """Increment and return frame counter"""
        self.frame_counters[client_id] = self.frame_counters.get(client_id, 0) + 1
        return self.frame_counters[client_id]
    
    def should_process_frame(self, client_id: str, sample_rate: int = 3) -> bool:
        """Check if this frame should be processed (keyframe sampling)"""
        count = self.frame_counters.get(client_id, 0)
        return count % sample_rate == 0
    
    def update_last_gesture(self, client_id: str, gesture: Optional[str]):
        """Update the last detected gesture for a client"""
        self.last_gestures[client_id] = gesture
    
    def get_last_gesture(self, client_id: str) -> Optional[str]:
        """Get the last detected gesture for a client"""
        return self.last_gestures.get(client_id)

    def update_streak(self, client_id: str, gesture: Optional[str]) -> int:
        """Update the gesture streak for a client and return current streak"""
        if not gesture:
            self.gesture_streaks[client_id] = 0
            self.last_gestures[client_id] = None
            return 0

        last = self.last_gestures.get(client_id)
        if last == gesture:
            self.gesture_streaks[client_id] = self.gesture_streaks.get(client_id, 0) + 1
        else:
            self.gesture_streaks[client_id] = 1
            self.last_gestures[client_id] = gesture

        return self.gesture_streaks[client_id]

    def should_emit(self, client_id: str, gesture: Optional[str], now: float, min_interval_ms: int) -> bool:
        """Debounce emissions to reduce flicker and false positives"""
        if not gesture:
            return False

        last_gesture = self.last_emitted.get(client_id)
        last_time = self.last_emit_time.get(client_id, 0.0)
        elapsed_ms = (now - last_time) * 1000.0

        if last_gesture == gesture and elapsed_ms < min_interval_ms:
            return False

        self.last_emitted[client_id] = gesture
        self.last_emit_time[client_id] = now
        return True
    
    async def send_json(self, client_id: str, data: dict):
        """Send JSON data to a specific client"""
        websocket = self.active_connections.get(client_id)
        if websocket:
            await websocket.send_json(data)


# Global connection manager
manager = ConnectionManager()


@router.websocket("/ws/detect")
async def websocket_detect_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for real-time sign detection
    
    Protocol:
    - Client sends: Binary JPEG frames OR JSON with base64 image
    - Server responds: JSON with detection results
    
    Message format (client -> server):
    - Binary: Raw JPEG bytes
    - JSON: {"image": "base64...", "language": "ASL"|"BSL"}
    
    Message format (server -> client):
    {
        "type": "detection",
        "detected": true|false,
        "gesture": "A"|"Hello"|null,
        "confidence": 0.95,
        "handedness": "Right"|"Left",
        "landmarks": [[x, y, z], ...] (21 points),
        "frame_number": 123,
        "timestamp": 1234567890.123
    }
    """
    # Generate unique client ID
    client_id = f"client_{id(websocket)}_{int(time.time() * 1000)}"
    
    # Check if detector is available
    if not detector_available():
        await websocket.accept()
        await websocket.send_json({
            "type": "error",
            "message": "MediaPipe detector not initialized"
        })
        await websocket.close()
        return
    
    await manager.connect(websocket, client_id)
    
    # Get classifier instance
    classifier = get_classifier()
    
    # Default language
    current_language = "ASL"
    
    # Keyframe sampling rate (process every Nth frame)
    sample_rate = 10
    # Stability filter to reduce false detections
    min_confidence = 0.80
    min_streak = 4
    # Debounce output (ms) to avoid rapid switching
    min_emit_interval_ms = 600
    # Minimum hand area in normalized coords (skip tiny/partial hands)
    min_hand_area = 0.02
    
    try:
        # Send connection success message
        await websocket.send_json({
            "type": "connected",
            "client_id": client_id,
            "message": "Connected to sign detection service",
            "sample_rate": sample_rate
        })
        
        while True:
            try:
                # Try to receive data (binary or text)
                message = await websocket.receive()
                
                # Handle disconnect messages explicitly
                if message.get("type") == "websocket.disconnect":
                    break
                
                # Increment frame counter
                frame_number = manager.increment_frame(client_id)
                
                # Handle different message types
                if "bytes" in message:
                    # Binary frame data
                    frame_bytes = message["bytes"]
                    
                    # Keyframe sampling - skip if not a keyframe
                    if not manager.should_process_frame(client_id, sample_rate):
                        continue
                    
                    # Decode JPEG
                    nparr = np.frombuffer(frame_bytes, np.uint8)
                    frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                    
                elif "text" in message:
                    # JSON message
                    data = json.loads(message["text"])
                    
                    # Handle control messages
                    if data.get("type") == "config":
                        current_language = data.get("language", current_language)
                        sample_rate = data.get("sample_rate", sample_rate)
                        min_confidence = data.get("min_confidence", min_confidence)
                        min_streak = data.get("min_streak", min_streak)
                        min_emit_interval_ms = data.get("min_emit_interval_ms", min_emit_interval_ms)
                        min_hand_area = data.get("min_hand_area", min_hand_area)
                        await websocket.send_json({
                            "type": "config_updated",
                            "language": current_language,
                            "sample_rate": sample_rate,
                            "min_confidence": min_confidence,
                            "min_streak": min_streak,
                            "min_emit_interval_ms": min_emit_interval_ms,
                            "min_hand_area": min_hand_area
                        })
                        continue
                    
                    if data.get("type") == "ping":
                        await websocket.send_json({"type": "pong"})
                        continue
                    
                    # Image data in JSON
                    image_b64 = data.get("image", "")
                    current_language = data.get("language", current_language)
                    
                    # Keyframe sampling
                    if not manager.should_process_frame(client_id, sample_rate):
                        continue
                    
                    if not image_b64:
                        continue
                    
                    # Remove data URL prefix
                    if "," in image_b64:
                        image_b64 = image_b64.split(",")[1]
                    
                    import base64
                    frame_bytes = base64.b64decode(image_b64)
                    nparr = np.frombuffer(frame_bytes, np.uint8)
                    frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                else:
                    continue
                
                # Skip if frame decode failed
                if frame is None:
                    await websocket.send_json({
                        "type": "error",
                        "message": "Failed to decode frame",
                        "frame_number": frame_number
                    })
                    continue
                
                # Detect hands using MediaPipe
                landmarks, handedness = detect_hands(frame)
                
                timestamp = time.time()
                
                if landmarks is None:
                    # No hand detected
                    await websocket.send_json({
                        "type": "detection",
                        "detected": False,
                        "gesture": None,
                        "confidence": 0.0,
                        "handedness": None,
                        "landmarks": None,
                        "frame_number": frame_number,
                        "timestamp": timestamp
                    })
                    continue
                
                # Filter out tiny/partial hands to reduce false positives
                xs = [p[0] for p in landmarks]
                ys = [p[1] for p in landmarks]
                hand_area = (max(xs) - min(xs)) * (max(ys) - min(ys))
                if hand_area < min_hand_area:
                    await websocket.send_json({
                        "type": "detection",
                        "detected": False,
                        "gesture": None,
                        "confidence": 0.0,
                        "handedness": handedness,
                        "landmarks": landmarks,
                        "frame_number": frame_number,
                        "timestamp": timestamp,
                        "language": current_language,
                        "hand_area": round(hand_area, 4)
                    })
                    continue

                # Classify gesture
                if hasattr(classifier, "predict_from_frame"):
                    gesture, confidence = classifier.predict_from_frame(
                        frame,
                        landmarks=landmarks,
                        language=current_language,
                        handedness=handedness
                    )
                else:
                    gesture, confidence = classifier.predict(
                        landmarks,
                        language=current_language,
                        handedness=handedness
                    )
                
                # Stability filtering to reduce false detections
                streak = 0
                if confidence >= min_confidence:
                    streak = manager.update_streak(client_id, gesture)
                else:
                    manager.update_streak(client_id, None)

                stable_gesture = gesture if (streak >= min_streak) else None
                can_emit = manager.should_emit(
                    client_id,
                    stable_gesture,
                    timestamp,
                    min_emit_interval_ms
                )
                
                # Send detection result
                await websocket.send_json({
                    "type": "detection",
                    "detected": bool(stable_gesture and can_emit),
                    "gesture": stable_gesture if can_emit else None,
                    "confidence": round(confidence, 3),
                    "handedness": handedness,
                    "landmarks": landmarks,
                    "frame_number": frame_number,
                    "timestamp": timestamp,
                    "language": current_language,
                    "streak": streak,
                    "min_streak": min_streak,
                    "min_confidence": min_confidence,
                    "min_emit_interval_ms": min_emit_interval_ms,
                    "hand_area": round(hand_area, 4)
                })
                
            except WebSocketDisconnect:
                break
            except asyncio.CancelledError:
                break
                
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"❌ WebSocket error for {client_id}: {e}")
        try:
            await websocket.send_json({
                "type": "error",
                "message": str(e)
            })
        except:
            pass
    finally:
        manager.disconnect(client_id)


@router.websocket("/ws/health")
async def websocket_health(websocket: WebSocket):
    """Simple WebSocket health check endpoint"""
    await websocket.accept()
    await websocket.send_json({
        "status": "healthy",
        "detector_available": detector_available()
    })
    await websocket.close()
