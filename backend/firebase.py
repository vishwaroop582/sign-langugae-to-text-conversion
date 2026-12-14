"""
Firebase Integration Module
Provides anonymous authentication, session storage, and history management
"""

import os
from typing import Optional, Dict, List, Any
from datetime import datetime
import json

# Firebase Admin SDK
_firebase_initialized = False
_firestore_db = None

try:
    import firebase_admin
    from firebase_admin import credentials, firestore, auth
    from google.auth.credentials import AnonymousCredentials
    FIREBASE_AVAILABLE = True
except ImportError:
    FIREBASE_AVAILABLE = False
    print("⚠️ firebase-admin not installed - Firebase features disabled")


class _EmulatorCredential(credentials.Base):
    """Credential wrapper for Firebase emulator-only access."""

    def get_credential(self):
        return AnonymousCredentials()


def initialize_firebase() -> bool:
    """
    Initialize Firebase Admin SDK
    Returns True if successful, False otherwise
    """
    global _firebase_initialized, _firestore_db
    
    if not FIREBASE_AVAILABLE:
        return False
    
    if _firebase_initialized:
        return True
    
    try:
        # Local emulator mode does not require service-account credentials
        emulator_host = os.getenv("FIRESTORE_EMULATOR_HOST")
        auth_emulator_host = os.getenv("FIREBASE_AUTH_EMULATOR_HOST")
        project_id = os.getenv("FIREBASE_PROJECT_ID")

        if emulator_host and project_id:
            firebase_admin.initialize_app(
                credential=_EmulatorCredential(),
                options={"projectId": project_id}
            )
            _firestore_db = firestore.client()
            _firebase_initialized = True
            print(f"✅ Firebase initialized for local emulators (project: {project_id})")
            if auth_emulator_host:
                print(f"✅ Auth emulator: {auth_emulator_host}")
            print(f"✅ Firestore emulator: {emulator_host}")
            return True

        # Try to load credentials from file
        cred_path = os.getenv("FIREBASE_CREDENTIALS_PATH", "./firebase-credentials.json")
        
        if os.path.exists(cred_path):
            cred = credentials.Certificate(cred_path)
            firebase_admin.initialize_app(cred)
            _firestore_db = firestore.client()
            _firebase_initialized = True
            print(f"✅ Firebase initialized from {cred_path}")
            return True
        
        # Try environment variables
        project_id = os.getenv("FIREBASE_PROJECT_ID")
        if project_id:
            # Build credentials from environment
            cred_dict = {
                "type": "service_account",
                "project_id": project_id,
                "private_key_id": os.getenv("FIREBASE_PRIVATE_KEY_ID", ""),
                "private_key": os.getenv("FIREBASE_PRIVATE_KEY", "").replace("\\n", "\n"),
                "client_email": os.getenv("FIREBASE_CLIENT_EMAIL", ""),
                "client_id": os.getenv("FIREBASE_CLIENT_ID", ""),
                "auth_uri": os.getenv("FIREBASE_AUTH_URI", "https://accounts.google.com/o/oauth2/auth"),
                "token_uri": os.getenv("FIREBASE_TOKEN_URI", "https://oauth2.googleapis.com/token"),
            }
            
            cred = credentials.Certificate(cred_dict)
            firebase_admin.initialize_app(cred)
            _firestore_db = firestore.client()
            _firebase_initialized = True
            print("✅ Firebase initialized from environment variables")
            return True
        
        print("⚠️ No Firebase credentials found - Firebase features disabled")
        return False
        
    except Exception as e:
        print(f"❌ Failed to initialize Firebase: {e}")
        return False


def firebase_available() -> bool:
    """Check if Firebase is available and initialized"""
    return _firebase_initialized and _firestore_db is not None


def get_firestore() -> Optional[Any]:
    """Get Firestore database instance"""
    return _firestore_db


# ============================================================================
# Anonymous Authentication
# ============================================================================

def create_anonymous_user() -> Optional[Dict[str, str]]:
    """
    Create an anonymous user for session tracking
    Returns user info dict or None if failed
    """
    if not firebase_available():
        # Return mock user for local development
        return {
            "uid": f"local_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "provider": "anonymous",
            "created_at": datetime.now().isoformat()
        }
    
    try:
        user = auth.create_user()
        return {
            "uid": user.uid,
            "provider": "anonymous",
            "created_at": datetime.now().isoformat()
        }
    except Exception as e:
        print(f"❌ Failed to create anonymous user: {e}")
        return None


def create_custom_token(uid: str) -> Optional[str]:
    """
    Create a custom token for client-side authentication
    """
    if not firebase_available():
        return None
    
    try:
        token = auth.create_custom_token(uid)
        return token.decode() if isinstance(token, bytes) else token
    except Exception as e:
        print(f"❌ Failed to create custom token: {e}")
        return None


def verify_token(id_token: str) -> Optional[Dict]:
    """
    Verify a Firebase ID token
    Returns decoded token or None if invalid
    """
    if not firebase_available():
        return None
    
    try:
        decoded = auth.verify_id_token(id_token)
        return decoded
    except Exception as e:
        print(f"❌ Token verification failed: {e}")
        return None


# ============================================================================
# Session Management
# ============================================================================

def create_session(user_id: str, language: str = "ASL") -> Optional[str]:
    """
    Create a new detection session
    Returns session ID or None if failed
    """
    if not firebase_available():
        # Return mock session for local development
        return f"session_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    
    try:
        db = get_firestore()
        session_ref = db.collection("sessions").document()
        
        session_data = {
            "user_id": user_id,
            "language": language,
            "created_at": firestore.SERVER_TIMESTAMP,
            "updated_at": firestore.SERVER_TIMESTAMP,
            "gesture_count": 0,
            "status": "active"
        }
        
        session_ref.set(session_data)
        return session_ref.id
        
    except Exception as e:
        print(f"❌ Failed to create session: {e}")
        return None


def update_session(session_id: str, gesture: str, confidence: float) -> bool:
    """
    Update session with detected gesture
    """
    if not firebase_available():
        return True  # Mock success for local development
    
    try:
        db = get_firestore()
        session_ref = db.collection("sessions").document(session_id)
        
        session_ref.update({
            "updated_at": firestore.SERVER_TIMESTAMP,
            "gesture_count": firestore.Increment(1),
            "last_gesture": gesture,
            "last_confidence": confidence
        })
        
        return True
        
    except Exception as e:
        print(f"❌ Failed to update session: {e}")
        return False


def end_session(session_id: str) -> bool:
    """
    Mark session as ended
    """
    if not firebase_available():
        return True
    
    try:
        db = get_firestore()
        session_ref = db.collection("sessions").document(session_id)
        
        session_ref.update({
            "status": "ended",
            "ended_at": firestore.SERVER_TIMESTAMP
        })
        
        return True
        
    except Exception as e:
        print(f"❌ Failed to end session: {e}")
        return False


# ============================================================================
# History Management
# ============================================================================

def save_detection(
    user_id: str,
    session_id: str,
    gesture: str,
    confidence: float,
    language: str,
    landmarks: Optional[List] = None
) -> Optional[str]:
    """
    Save a detection to history
    Returns detection ID or None if failed
    """
    if not firebase_available():
        return f"detection_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    
    try:
        db = get_firestore()
        detection_ref = db.collection("detections").document()
        
        detection_data = {
            "user_id": user_id,
            "session_id": session_id,
            "gesture": gesture,
            "confidence": confidence,
            "language": language,
            "timestamp": firestore.SERVER_TIMESTAMP
        }
        
        # Optionally save landmarks for model improvement
        if landmarks and os.getenv("SAVE_LANDMARKS", "false").lower() == "true":
            detection_data["landmarks"] = landmarks
        
        detection_ref.set(detection_data)
        return detection_ref.id
        
    except Exception as e:
        print(f"❌ Failed to save detection: {e}")
        return None


def get_user_history(
    user_id: str, 
    limit: int = 50,
    session_id: Optional[str] = None
) -> List[Dict]:
    """
    Get detection history for a user
    """
    if not firebase_available():
        return []
    
    try:
        db = get_firestore()
        query = db.collection("detections").where("user_id", "==", user_id)
        
        if session_id:
            query = query.where("session_id", "==", session_id)
        
        query = query.order_by("timestamp", direction=firestore.Query.DESCENDING)
        query = query.limit(limit)
        
        docs = query.stream()
        
        history = []
        for doc in docs:
            data = doc.to_dict()
            data["id"] = doc.id
            # Convert timestamp to ISO string
            if data.get("timestamp"):
                data["timestamp"] = data["timestamp"].isoformat()
            history.append(data)
        
        return history
        
    except Exception as e:
        print(f"❌ Failed to get history: {e}")
        return []


def clear_user_history(user_id: str) -> bool:
    """
    Clear all detection history for a user
    """
    if not firebase_available():
        return True
    
    try:
        db = get_firestore()
        docs = db.collection("detections").where("user_id", "==", user_id).stream()
        
        batch = db.batch()
        count = 0
        
        for doc in docs:
            batch.delete(doc.reference)
            count += 1
            
            # Firestore batch limit is 500
            if count >= 500:
                batch.commit()
                batch = db.batch()
                count = 0
        
        if count > 0:
            batch.commit()
        
        return True
        
    except Exception as e:
        print(f"❌ Failed to clear history: {e}")
        return False


# ============================================================================
# Gesture Sample Storage (for future model training)
# ============================================================================

def save_gesture_sample(
    user_id: str,
    gesture_label: str,
    language: str,
    landmarks: List[List[float]],
    is_verified: bool = False
) -> Optional[str]:
    """
    Save a gesture sample for future model training
    Only saves if SAVE_TRAINING_DATA is enabled
    """
    if not firebase_available():
        return None
    
    if os.getenv("SAVE_TRAINING_DATA", "false").lower() != "true":
        return None
    
    try:
        db = get_firestore()
        sample_ref = db.collection("training_samples").document()
        
        sample_data = {
            "user_id": user_id,
            "gesture": gesture_label,
            "language": language,
            "landmarks": landmarks,
            "is_verified": is_verified,
            "created_at": firestore.SERVER_TIMESTAMP
        }
        
        sample_ref.set(sample_data)
        return sample_ref.id
        
    except Exception as e:
        print(f"❌ Failed to save gesture sample: {e}")
        return None
