"""
AI Sign Language to Text - FastAPI Backend
Main entry point with REST API routes and WebSocket endpoint
"""

import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from contextlib import asynccontextmanager

from websocket import router as websocket_router
from firebase import initialize_firebase, firebase_available

# Load environment variables
load_dotenv()

# Lifespan context manager for startup/shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize resources on startup, cleanup on shutdown"""
    # Startup
    print("🚀 Starting Sign Language Detection API...")
    
    # Initialize Firebase (optional - continues if not configured)
    if initialize_firebase():
        print("✅ Firebase initialized successfully")
    else:
        print("⚠️ Firebase not configured - history features disabled")
    
    # Load MediaPipe model
    from mediapipe_utils import initialize_hand_detector
    if initialize_hand_detector():
        print("✅ MediaPipe Hand Detector initialized")
    else:
        print("❌ Failed to initialize MediaPipe - detection will not work")
    
    yield
    
    # Shutdown
    print("👋 Shutting down Sign Language Detection API...")

# Create FastAPI app
app = FastAPI(
    title="Sign Language to Text API",
    description="Real-time ASL & BSL sign language detection using MediaPipe",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include WebSocket router
app.include_router(websocket_router)

# ============================================================================
# REST API Routes
# ============================================================================

@app.get("/")
async def root():
    """Root endpoint with API info"""
    return {
        "name": "Sign Language to Text API",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "health": "/health",
            "languages": "/languages",
            "detect": "/detect-sign",
            "websocket": "/ws/detect"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    from mediapipe_utils import detector_available
    
    return {
        "status": "healthy",
        "services": {
            "api": True,
            "mediapipe": detector_available(),
            "firebase": firebase_available()
        }
    }


@app.get("/languages")
async def get_supported_languages():
    """Get supported sign languages and their gestures"""
    from model.gesture_classifier import get_supported_gestures
    
    return {
        "languages": ["ASL", "BSL"],
        "default": "ASL",
        "gestures": get_supported_gestures()
    }


@app.post("/detect-sign")
async def detect_sign_from_image(
    image_data: dict
):
    """
    Detect sign from a single image frame (base64 encoded)
    For real-time detection, use the WebSocket endpoint instead
    """
    import base64
    import numpy as np
    import cv2
    from mediapipe_utils import detect_hands, detector_available
    from model.gesture_classifier import get_classifier
    
    if not detector_available():
        raise HTTPException(
            status_code=503,
            detail="MediaPipe detector not available"
        )
    
    try:
        # Decode base64 image
        image_b64 = image_data.get("image", "")
        language = image_data.get("language", "ASL")
        
        if not image_b64:
            raise HTTPException(status_code=400, detail="No image data provided")
        
        # Remove data URL prefix if present
        if "," in image_b64:
            image_b64 = image_b64.split(",")[1]
        
        # Decode image
        image_bytes = base64.b64decode(image_b64)
        nparr = np.frombuffer(image_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if frame is None:
            raise HTTPException(status_code=400, detail="Invalid image data")
        
        # Detect hands
        landmarks, handedness = detect_hands(frame)
        
        if landmarks is None:
            return {
                "detected": False,
                "gesture": None,
                "confidence": 0.0,
                "landmarks": None
            }
        
        # Classify gesture
        classifier = get_classifier()
        if hasattr(classifier, "predict_from_frame"):
            gesture, confidence = classifier.predict_from_frame(
                frame,
                landmarks=landmarks,
                language=language,
                handedness=handedness
            )
        else:
            gesture, confidence = classifier.predict(
                landmarks,
                language=language,
                handedness=handedness
            )
        
        return {
            "detected": True,
            "gesture": gesture,
            "confidence": round(confidence, 3),
            "handedness": handedness,
            "landmarks": landmarks
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Run with Uvicorn
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", 8000))
    debug = os.getenv("DEBUG", "true").lower() == "true"
    
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=debug,
        ws_ping_interval=20,
        ws_ping_timeout=20
    )
