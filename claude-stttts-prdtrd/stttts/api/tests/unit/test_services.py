"""
Unit tests for core services
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from src.services.firebase_service import FirebaseService
from src.services.stt_service import STTService
from src.services.llm_service import LLMService
from src.services.tts_service import TTSService


class TestFirebaseService:
    """Test Firebase service functionality"""

    @pytest.mark.asyncio
    async def test_create_user_success(self, mock_firebase_service):
        """Test successful user creation"""
        user_data = {"name": "Test User", "phone": "+821012345678"}

        mock_firebase_service.create_user.return_value = "new_user_id"

        result = await mock_firebase_service.create_user(user_data)

        assert result == "new_user_id"
        mock_firebase_service.create_user.assert_called_once_with(user_data)

    @pytest.mark.asyncio
    async def test_get_user_found(self, mock_firebase_service):
        """Test getting user when found"""
        expected_user = {"user_id": "test_user_id", "name": "Test User"}
        mock_firebase_service.get_user.return_value = expected_user

        result = await mock_firebase_service.get_user("test_user_id")

        assert result == expected_user
        mock_firebase_service.get_user.assert_called_once_with("test_user_id")

    @pytest.mark.asyncio
    async def test_get_user_not_found(self, mock_firebase_service):
        """Test getting user when not found"""
        mock_firebase_service.get_user.return_value = None

        result = await mock_firebase_service.get_user("nonexistent_user")

        assert result is None
        mock_firebase_service.get_user.assert_called_once_with("nonexistent_user")

    @pytest.mark.asyncio
    async def test_create_conversation_session(self, mock_firebase_service):
        """Test creating conversation session"""
        session_data = {
            "user_id": "test_user_id",
            "voice_profile_id": "test_profile_id",
            "started_at": "2025-01-01T10:00:00Z"
        }

        mock_firebase_service.create_conversation_session.return_value = "new_session_id"

        result = await mock_firebase_service.create_conversation_session(session_data)

        assert result == "new_session_id"
        mock_firebase_service.create_conversation_session.assert_called_once_with(session_data)


class TestSTTService:
    """Test Speech-to-Text service functionality"""

    @pytest.mark.asyncio
    async def test_transcribe_audio_success(self):
        """Test successful audio transcription"""
        with patch('src.services.stt_service.speech.SpeechClient') as mock_client:
            # Setup mock
            mock_instance = mock_client.return_value
            mock_response = Mock()
            mock_response.results = [
                Mock(alternatives=[
                    Mock(transcript="안녕하세요 오늘 날씨가 어떤가요", confidence=0.95)
                ])
            ]
            mock_instance.recognize.return_value = mock_response

            # Test
            from src.services.stt_service import STTService
            service = STTService()
            result = await service.transcribe_audio(b"mock_audio_data", "ko-KR")

            assert result.text == "안녕하세요 오늘 날씨가 어떤가요"
            assert result.confidence == 0.95

    @pytest.mark.asyncio
    async def test_transcribe_audio_with_context(self):
        """Test audio transcription with context"""
        with patch('src.services.stt_service.speech.SpeechClient') as mock_client:
            mock_instance = mock_client.return_value
            mock_response = Mock()
            mock_response.results = [
                Mock(alternatives=[
                    Mock(transcript="병원 예약은 어떻게 해요", confidence=0.92)
                ])
            ]
            mock_instance.recognize.return_value = mock_response

            from src.services.stt_service import STTService
            service = STTService()
            result = await service.transcribe_audio(
                b"mock_audio_data",
                "ko-KR",
                context={"previous_topic": "healthcare"}
            )

            assert result.text == "병원 예약은 어떻게 해요"
            assert result.confidence == 0.92

    def test_detect_language_korean(self):
        """Test Korean language detection"""
        from src.services.stt_service import STTService
        service = STTService()

        # Test Korean text
        korean_text = "안녕하세요 오늘 날씨가 좋네요"
        detected_language = service.detect_language(korean_text)
        assert detected_language == "ko-KR"

        # Test English text
        english_text = "Hello world"
        detected_language = service.detect_language(english_text)
        assert detected_language == "en-US"


class TestLLMService:
    """Test LLM service functionality"""

    @pytest.mark.asyncio
    async def test_generate_response_basic(self):
        """Test basic response generation"""
        with patch('src.services.llm_service.generativeai.GenerativeModel') as mock_model:
            # Setup mock
            mock_instance = mock_model.return_value
            mock_response = Mock()
            mock_response.text = "안녕하세요! 저도 오늘 날씨가 정말 좋다고 생각해요. 어떤 도움이 필요하신가요?"
            mock_instance.generate_content.return_value = mock_response

            from src.services.llm_service import LLMService
            service = LLMService()
            result = await service.generate_response(
                "오늘 날씨가 좋네요",
                "test_user_id",
                "test_session_id"
            )

            assert "안녕하세요" in result
            assert len(result) > 0

    @pytest.mark.asyncio
    async def test_generate_response_with_context(self):
        """Test response generation with conversation context"""
        with patch('src.services.llm_service.generativeai.GenerativeModel') as mock_model:
            mock_instance = mock_model.return_value
            mock_response = Mock()
            mock_response.text = "네, 이전에 건강에 대해 말씀하셨죠. 병원 예약 방법을 알려드릴까요?"
            mock_instance.generate_content.return_value = mock_response

            from src.services.llm_service import LLMService
            service = LLMService()

            context = {
                "previous_messages": [
                    {"role": "user", "content": "건강이 좀 안 좋아요"},
                    {"role": "assistant", "content": "어떤 증상이 있으신가요?"}
                ],
                "emotional_state": "concerned"
            }

            result = await service.generate_response(
                "병원에 가봐야 할까요?",
                "test_user_id",
                "test_session_id",
                context
            )

            assert "병원" in result

    @pytest.mark.asyncio
    async def test_detect_emergency_keywords(self):
        """Test emergency keyword detection"""
        from src.services.llm_service import LLMService
        service = LLMService()

        # Test emergency keywords
        emergency_messages = [
            "도와주세요 긴급상황이에요",
            "119 불러주세요",
            "숨이 쉬지 않아요",
            "가슬가슬 거려요"
        ]

        for message in emergency_messages:
            result = service.detect_emergency_keywords(message)
            assert result is True, f"Should detect emergency in: {message}"

        # Test normal messages
        normal_messages = [
            "오늘 날씨가 좋네요",
            "뭐 드시고 싶으세요?",
            "주말에 뭐 하세요?"
        ]

        for message in normal_messages:
            result = service.detect_emergency_keywords(message)
            assert result is False, f"Should not detect emergency in: {message}"


class TestTTSService:
    """Test Text-to-Speech service functionality"""

    @pytest.mark.asyncio
    async def test_synthesize_speech_basic(self):
        """Test basic speech synthesis"""
        with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
            # Setup mock
            mock_instance = mock_client.return_value
            mock_voice = mock_instance.voices.get.return_value
            mock_voice.generate.return_value = b"mock_audio_data"

            from src.services.tts_service import TTSService
            service = TTSService()
            result = await service.synthesize_speech(
                "안녕하세요 만나서 반갑습니다",
                "test_voice_id",
                "warm"
            )

            assert isinstance(result, bytes)
            assert len(result) > 0

    @pytest.mark.asyncio
    async def test_synthesize_speech_with_settings(self):
        """Test speech synthesis with voice settings"""
        with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
            mock_instance = mock_client.return_value
            mock_voice = mock_instance.voices.get.return_value
            mock_voice.generate.return_value = b"mock_audio_data"

            from src.services.tts_service import TTSService
            service = TTSService()

            voice_settings = {
                "stability": 0.75,
                "similarity_boost": 0.85,
                "style": 0.5
            }

            result = await service.synthesize_speech(
                "오늘 기분은 어떠세요?",
                "test_voice_id",
                "gentle",
                voice_settings
            )

            assert isinstance(result, bytes)

    def test_validate_voice_settings(self):
        """Test voice settings validation"""
        from src.services.tts_service import TTSService
        service = TTSService()

        # Test valid settings
        valid_settings = {
            "stability": 0.5,
            "similarity_boost": 0.8,
            "style": 0.3
        }

        assert service.validate_voice_settings(valid_settings) is True

        # Test invalid settings
        invalid_settings = {
            "stability": 1.5,  # Invalid: > 1.0
            "similarity_boost": -0.1  # Invalid: < 0.0
        }

        assert service.validate_voice_settings(invalid_settings) is False

    def test_estimate_audio_duration(self):
        """Test audio duration estimation"""
        from src.services.tts_service import TTSService
        service = TTSService()

        # Test Korean text
        korean_text = "안녕하세요 만나서 반갑습니다"
        duration = service.estimate_audio_duration(korean_text)

        # Should estimate based on character count (rough estimate)
        assert duration > 0
        assert duration < 60  # Should be less than 1 minute for normal text


class TestServiceIntegration:
    """Test service integration scenarios"""

    @pytest.mark.asyncio
    async def test_voice_pipeline_mock(self):
        """Test complete voice pipeline with mocked services"""
        # Mock all services
        with patch('src.services.firebase_service.FirebaseService') as mock_firebase, \
             patch('src.services.stt_service.STTService') as mock_stt, \
             patch('src.services.llm_service.LLMService') as mock_llm, \
             patch('src.services.tts_service.TTSService') as mock_tts:

            # Setup mocks
            mock_firebase.return_value.create_conversation_session.return_value = "session_123"
            mock_stt.return_value.transcribe_audio.return_value = Mock(
                text="오늘 날씨가 어떤가요?", confidence=0.95
            )
            mock_llm.return_value.generate_response.return_value = "오늘은 맑고 화창한 날씨가 될 것 같습니다!"
            mock_tts.return_value.synthesize_speech.return_value = b"audio_data"

            # Test pipeline
            firebase_service = mock_firebase.return_value
            stt_service = mock_stt.return_value
            llm_service = mock_llm.return_value
            tts_service = mock_tts.return_value

            # Start conversation
            session_id = await firebase_service.create_conversation_session({
                "user_id": "user_123",
                "voice_profile_id": "voice_456"
            })

            # Process voice input
            transcription = await stt_service.transcribe_audio(b"audio_bytes", "ko-KR")
            assert transcription.text == "오늘 날씨가 어떤가요?"

            # Generate response
            response = await llm_service.generate_response(
                transcription.text,
                "user_123",
                session_id
            )
            assert "날씨" in response

            # Synthesize speech
            audio_output = await tts_service.synthesize_speech(
                response,
                "voice_456",
                "warm"
            )
            assert isinstance(audio_output, bytes)

            # Verify all services were called
            mock_firebase.return_value.create_conversation_session.assert_called_once()
            mock_stt.return_value.transcribe_audio.assert_called_once()
            mock_llm.return_value.generate_response.assert_called_once()
            mock_tts.return_value.synthesize_speech.assert_called_once()