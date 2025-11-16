"""
Pytest configuration and fixtures for Anycall Voice Service API tests
"""

import os
import pytest
import tempfile
from unittest.mock import Mock, AsyncMock
from fastapi.testclient import TestClient
from src.main import app
from src.services.firebase_service import FirebaseService
from src.middleware.auth import AuthService
from src.middleware.encryption import EncryptionService

# Test client fixture
@pytest.fixture
def client():
    """Create test client for FastAPI app"""
    return TestClient(app)

# Mock services fixtures
@pytest.fixture
def mock_firebase_service():
    """Mock Firebase service for testing"""
    mock_service = Mock(spec=FirebaseService)
    mock_service.create_user = AsyncMock(return_value="test_user_id")
    mock_service.get_user = AsyncMock(return_value={"user_id": "test_user_id", "name": "Test User"})
    mock_service.update_user = AsyncMock(return_value=True)
    mock_service.create_conversation_session = AsyncMock(return_value="test_session_id")
    mock_service.update_conversation_session = AsyncMock(return_value=True)
    mock_service.get_user_sessions = AsyncMock(return_value=[])
    mock_service.create_voice_profile = AsyncMock(return_value="test_profile_id")
    mock_service.get_user_voice_profiles = AsyncMock(return_value=[])
    mock_service.log_emergency_event = AsyncMock(return_value="test_event_id")
    mock_service.health_check = AsyncMock(return_value={"status": "healthy", "service": "firebase"})
    return mock_service

@pytest.fixture
def mock_auth_service():
    """Mock authentication service for testing"""
    mock_service = Mock(spec=AuthService)
    mock_service.create_access_token.return_value = "test_access_token"
    mock_service.verify_token.return_value = {"sub": "test_user_id", "type": "access"}
    mock_service.create_refresh_token.return_value = "test_refresh_token"
    mock_service.refresh_access_token.return_value = "new_access_token"
    return mock_service

@pytest.fixture
def mock_encryption_service():
    """Mock encryption service for testing"""
    mock_service = Mock(spec=EncryptionService)
    mock_service.encrypt_data.return_value = "encrypted_data"
    mock_service.decrypt_data.return_value = "decrypted_data"
    mock_service.encrypt_dict.return_value = {"field": "encrypted_data"}
    mock_service.decrypt_dict.return_value = {"field": "decrypted_data"}
    return mock_service

# Test user fixtures
@pytest.fixture
def test_user_data():
    """Test user data"""
    return {
        "phone_number": "+821012345678",
        "name": "테스트 사용자",
        "date_of_birth": "1950-01-01",
        "language_preference": "ko-KR",
        "accessibility_settings": {
            "text_size": "large",
            "high_contrast": True,
            "voice_commands_only": False
        }
    }

@pytest.fixture
def test_voice_profile_data():
    """Test voice profile data"""
    return {
        "user_id": "test_user_id",
        "voice_type": "family",
        "voice_name": "아들 목소리",
        "voice_id": "voice_model_123",
        "speech_rate": 1.0,
        "pitch": 1.0,
        "volume": 0.8,
        "emotional_tone": "warm",
        "is_active": True
    }

@pytest.fixture
def test_conversation_session_data():
    """Test conversation session data"""
    return {
        "user_id": "test_user_id",
        "voice_profile_id": "test_profile_id",
        "started_at": "2025-01-01T10:00:00Z",
        "topic_summary": "일상 대화",
        "emotional_state": "positive",
        "interaction_count": 5
    }

# Environment configuration for testing
@pytest.fixture(autouse=True)
def set_test_environment():
    """Set test environment variables"""
    os.environ.update({
        "GOOGLE_SPEECH_API_KEY": "test_google_speech_key",
        "GEMINI_API_KEY": "test_gemini_key",
        "ELEVENLABS_API_KEY": "test_elevenlabs_key",
        "FIREBASE_PROJECT_ID": "test_project_id",
        "FIREBASE_PRIVATE_KEY_ID": "test_key_id",
        "FIREBASE_PRIVATE_KEY": "-----BEGIN PRIVATE KEY-----\ntest_key\n-----END PRIVATE KEY-----",
        "FIREBASE_CLIENT_EMAIL": "test@test-project.iam.gserviceaccount.com",
        "FIREBASE_CLIENT_ID": "test_client_id",
        "JWT_SECRET_KEY": "test_jwt_secret_key_32_characters",
        "ENCRYPTION_KEY": "test_encryption_key_32_characters",
        "DEBUG": "true",
        "LOG_LEVEL": "debug"
    })

    yield

    # Cleanup
    test_keys = [
        "GOOGLE_SPEECH_API_KEY", "GEMINI_API_KEY", "ELEVENLABS_API_KEY",
        "FIREBASE_PROJECT_ID", "JWT_SECRET_KEY", "ENCRYPTION_KEY"
    ]
    for key in test_keys:
        os.environ.pop(key, None)

# Temporary file fixtures
@pytest.fixture
def temp_audio_file():
    """Create temporary audio file for testing"""
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        # Write minimal WAV header
        f.write(b"RIFF\x24\x08\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00\x40\x1f\x00\x00\x80\x3e\x00\x00\x02\x00\x10\x00data\x00\x08\x00\x00")
        # Write some audio data
        f.write(b"\x00" * 1000)
        temp_file_path = f.name

    yield temp_file_path

    # Cleanup
    os.unlink(temp_file_path)

@pytest.fixture
def temp_text_file():
    """Create temporary text file for testing"""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
        f.write("테스트 텍스트 파일입니다.")
        temp_file_path = f.name

    yield temp_file_path

    # Cleanup
    os.unlink(temp_file_path)

# Test JWT token fixture
@pytest.fixture
def test_jwt_token():
    """Create valid test JWT token"""
    auth_service = AuthService()
    return auth_service.create_access_token("test_user_id")

# Headers fixture for authenticated requests
@pytest.fixture
def auth_headers(test_jwt_token):
    """Headers for authenticated API requests"""
    return {
        "Authorization": f"Bearer {test_jwt_token}",
        "Content-Type": "application/json"
    }

# Mock external API responses
@pytest.fixture
def mock_google_speech_response():
    """Mock Google Speech API response"""
    return {
        "results": [{
            "alternatives": [{
                "transcript": "안녕하세요 오늘 날씨가 어떤가요",
                "confidence": 0.95
            }]
        }]
    }

@pytest.fixture
def mock_gemini_response():
    """Mock Gemini API response"""
    return {
        "candidates": [{
            "content": {
                "parts": [{
                    "text": "안녕하세요! 오늘 날씨는 맑고 따뜻한 날씨가 될 것 같습니다. 외출하시기 좋은 날씨네요!"
                }]
            }
        }]
    }

@pytest.fixture
def mock_elevenlabs_response():
    """Mock ElevenLabs API response"""
    return b"mock_audio_data"

# Performance testing fixtures
@pytest.fixture
def performance_thresholds():
    """Performance thresholds for testing"""
    return {
        "stt_max_time": 2.0,  # seconds
        "llm_max_time": 1.0,   # seconds
        "tts_max_time": 3.0,   # seconds
        "total_max_time": 5.0  # seconds
    }

# Error simulation fixtures
@pytest.fixture
def network_error():
    """Simulate network error"""
    from unittest.mock import Mock
    error = Mock()
    error.side_effect = Exception("Network error")
    return error

@pytest.fixture
def api_limit_error():
    """Simulate API rate limit error"""
    from unittest.mock import Mock
    error = Mock()
    error.side_effect = Exception("API rate limit exceeded")
    return error

# Cleanup fixture
@pytest.fixture(autouse=True)
def cleanup_after_tests():
    """Cleanup after each test"""
    yield

    # Clean up any temporary resources
    import gc
    gc.collect()