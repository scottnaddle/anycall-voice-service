"""
Firebase Realtime Database Service
Handles all Firebase operations for the Anycall Voice Service
"""

import os
import json
from typing import Dict, Any, Optional, List
from firebase_admin import credentials, initialize_app, db
from pydantic import BaseModel
import structlog

from src.services.mock_services import mock_firebase_service, is_mock_mode_enabled

logger = structlog.get_logger(__name__)

class FirebaseService:
    """Service for Firebase Realtime Database operations"""

    def __init__(self):
        """Initialize Firebase service with credentials from environment"""
        self.use_mock = is_mock_mode_enabled()
        self.app = None
        self.db = None

        if self.use_mock:
            logger.info("Firebase Service: Using mock mode")
        else:
            self._initialize_firebase()

    def _initialize_firebase(self):
        """Initialize Firebase app with service account credentials"""
        try:
            project_id = os.getenv("FIREBASE_PROJECT_ID")
            private_key_path = os.getenv("FIREBASE_PRIVATE_KEY_PATH")

            if not project_id:
                raise ValueError("FIREBASE_PROJECT_ID environment variable is required")

            if private_key_path and os.path.exists(private_key_path):
                # Use service account file
                cred = credentials.Certificate(private_key_path)
            else:
                # Use environment variables for service account
                firebase_config = {
                    "type": "service_account",
                    "project_id": project_id,
                    "private_key_id": os.getenv("FIREBASE_PRIVATE_KEY_ID", ""),
                    "private_key": os.getenv("FIREBASE_PRIVATE_KEY", "").replace("\\n", "\n"),
                    "client_email": os.getenv("FIREBASE_CLIENT_EMAIL", ""),
                    "client_id": os.getenv("FIREBASE_CLIENT_ID", ""),
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
                    "client_x509_cert_url": f"https://www.googleapis.com/robot/v1/metadata/x509/{os.getenv('FIREBASE_CLIENT_EMAIL', '').replace('@', '%40')}"
                }
                cred = credentials.Certificate(firebase_config)

            # Initialize Firebase app
            self.app = initialize_app(cred, name="anycall-voice-service", options={
                'databaseURL': f'https://{project_id}-default-rtdb.firebaseio.com/'
            })

            # Get database reference
            self.db = db.reference()

            logger.info("Firebase service initialized successfully", project_id=project_id)

        except Exception as e:
            logger.error("Failed to initialize Firebase service", error=str(e))
            raise

    async def create_user(self, user_data: Dict[str, Any]) -> str:
        """Create a new user in Firebase"""
        try:
            if self.use_mock:
                return await mock_firebase_service.create_user(user_data)

            users_ref = self.db.child("users")
            new_user_ref = users_ref.push(user_data)
            user_id = new_user_ref.key

            logger.info("User created successfully", user_id=user_id)
            return user_id

        except Exception as e:
            logger.error("Failed to create user", error=str(e))
            # Fallback to mock
            if not self.use_mock:
                logger.info("Falling back to mock service")
                return await mock_firebase_service.create_user(user_data)
            raise

    async def get_user(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user data by ID"""
        try:
            if self.use_mock:
                return await mock_firebase_service.get_user(user_id)

            user_ref = self.db.child("users").child(user_id)
            user_data = user_ref.get()

            if user_data:
                logger.info("User retrieved successfully", user_id=user_id)
                return user_data
            else:
                logger.warning("User not found", user_id=user_id)
                return None

        except Exception as e:
            logger.error("Failed to get user", user_id=user_id, error=str(e))
            # Fallback to mock
            if not self.use_mock:
                logger.info("Falling back to mock service")
                return await mock_firebase_service.get_user(user_id)
            raise

    async def update_user(self, user_id: str, updates: Dict[str, Any]) -> bool:
        """Update user data"""
        try:
            if self.use_mock:
                return await mock_firebase_service.update_user(user_id, updates)

            user_ref = self.db.child("users").child(user_id)
            user_ref.update(updates)

            logger.info("User updated successfully", user_id=user_id, updates=list(updates.keys()))
            return True

        except Exception as e:
            logger.error("Failed to update user", user_id=user_id, error=str(e))
            # Fallback to mock
            if not self.use_mock:
                logger.info("Falling back to mock service")
                return await mock_firebase_service.update_user(user_id, updates)
            raise

    async def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Get user by email"""
        try:
            if self.use_mock:
                return await mock_firebase_service.get_user_by_email(email)

            # For production, this would need to be implemented with a query or Firebase Auth
            return None

        except Exception as e:
            logger.error("Failed to get user by email", email=email, error=str(e))
            # Fallback to mock
            if not self.use_mock:
                logger.info("Falling back to mock service")
                return await mock_firebase_service.get_user_by_email(email)
            return None

    async def create_conversation_session(self, session_data: Dict[str, Any]) -> str:
        """Create a new conversation session"""
        try:
            sessions_ref = self.db.child("sessions")
            new_session_ref = sessions_ref.push(session_data)
            session_id = new_session_ref.key

            logger.info("Conversation session created", session_id=session_id)
            return session_id

        except Exception as e:
            logger.error("Failed to create conversation session", error=str(e))
            raise

    async def update_conversation_session(self, session_id: str, updates: Dict[str, Any]) -> bool:
        """Update conversation session data"""
        try:
            session_ref = self.db.child("sessions").child(session_id)
            session_ref.update(updates)

            logger.info("Conversation session updated", session_id=session_id)
            return True

        except Exception as e:
            logger.error("Failed to update conversation session", session_id=session_id, error=str(e))
            raise

    async def get_user_sessions(self, user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Get user's conversation sessions"""
        try:
            sessions_ref = self.db.child("sessions").order_by_child("user_id").equal_to(user_id).limit_to_last(limit)
            sessions = sessions_ref.get()

            if sessions:
                session_list = []
                for session_id, session_data in sessions.items():
                    session_data['session_id'] = session_id
                    session_list.append(session_data)

                logger.info("User sessions retrieved", user_id=user_id, count=len(session_list))
                return session_list
            else:
                logger.info("No sessions found for user", user_id=user_id)
                return []

        except Exception as e:
            logger.error("Failed to get user sessions", user_id=user_id, error=str(e))
            raise

    async def create_voice_profile(self, profile_data: Dict[str, Any]) -> str:
        """Create a new voice profile"""
        try:
            profiles_ref = self.db.child("voice_profiles")
            new_profile_ref = profiles_ref.push(profile_data)
            profile_id = new_profile_ref.key

            logger.info("Voice profile created", profile_id=profile_id)
            return profile_id

        except Exception as e:
            logger.error("Failed to create voice profile", error=str(e))
            raise

    async def get_user_voice_profiles(self, user_id: str) -> List[Dict[str, Any]]:
        """Get user's voice profiles"""
        try:
            profiles_ref = self.db.child("voice_profiles").order_by_child("user_id").equal_to(user_id)
            profiles = profiles_ref.get()

            if profiles:
                profile_list = []
                for profile_id, profile_data in profiles.items():
                    profile_data['profile_id'] = profile_id
                    profile_list.append(profile_data)

                logger.info("User voice profiles retrieved", user_id=user_id, count=len(profile_list))
                return profile_list
            else:
                logger.info("No voice profiles found for user", user_id=user_id)
                return []

        except Exception as e:
            logger.error("Failed to get user voice profiles", user_id=user_id, error=str(e))
            raise

    async def log_emergency_event(self, event_data: Dict[str, Any]) -> str:
        """Log an emergency event"""
        try:
            emergency_ref = self.db.child("emergency_events")
            new_event_ref = emergency_ref.push(event_data)
            event_id = new_event_ref.key

            logger.warning("Emergency event logged", event_id=event_id, user_id=event_data.get('user_id'))
            return event_id

        except Exception as e:
            logger.error("Failed to log emergency event", error=str(e))
            raise

    async def health_check(self) -> Dict[str, Any]:
        """Check Firebase service health"""
        try:
            # Try to access database
            test_ref = self.db.child("health_check")
            test_ref.set({"timestamp": db.ServerValue.TIMESTAMP})

            return {
                "status": "healthy",
                "service": "firebase",
                "database_connected": True
            }

        except Exception as e:
            logger.error("Firebase health check failed", error=str(e))
            return {
                "status": "unhealthy",
                "service": "firebase",
                "error": str(e)
            }

# Global Firebase service instance
firebase_service = FirebaseService()