"""
Integration tests for the complete voice processing pipeline
"""

import pytest
import asyncio
import time
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient
from src.main import app
from src.services.firebase_service import FirebaseService
from src.services.stt_service import STTService
from src.services.llm_service import LLMService
from src.services.tts_service import TTSService


class TestVoicePipelineIntegration:
    """Integration tests for the complete voice processing pipeline"""

    @pytest.mark.asyncio
    async def test_complete_voice_pipeline_success(self, client, mock_firebase_service, mock_stt_service, mock_llm_service, mock_tts_service):
        """Test complete voice pipeline from speech to response"""

        # Mock the service responses
        mock_firebase_service.create_conversation_session.return_value = "test_session_123"
        mock_stt_service.transcribe_audio.return_value = Mock(
            text="안녕하세요 오늘 날씨가 어떤가요?",
            confidence=0.95
        )
        mock_llm_service.generate_response.return_value = "안녕하세요! 오늘은 맑고 따뜻한 날씨가 될 것 같습니다. 외출하시기 좋은 날이네요!"
        mock_tts_service.synthesize_speech.return_value = b"mock_audio_response"

        # Mock service instances in the app
        with patch('src.main.firebase_service', mock_firebase_service), \
             patch('src.main.stt_service', mock_stt_service), \
             patch('src.main.llm_service', mock_llm_service), \
             patch('src.main.tts_service', mock_tts_service):

            # Step 1: Start conversation session
            session_response = client.post("/api/profile", json={
                "user_id": "test_user_123",
                "accessibility_settings": {
                    "text_size": "large",
                    "high_contrast": True
                }
            })
            assert session_response.status_code == 200

            # Step 2: Process speech to text
            with open("tests/fixtures/test_audio.wav", "rb") as audio_file:
                stt_response = client.post(
                    "/api/stt",
                    files={"audio": ("test_audio.wav", audio_file, "audio/wav")},
                    data={"language": "ko-KR", "user_id": "test_user_123"}
                )

            assert stt_response.status_code == 200
            stt_data = stt_response.json()
            assert stt_data["text"] == "안녕하세요 오늘 날씨가 어떤가요?"
            assert stt_data["confidence"] == 0.95

            # Step 3: Generate AI response
            chat_response = client.post("/api/chat", json={
                "user_id": "test_user_123",
                "session_id": "test_session_123",
                "message": "안녕하세요 오늘 날씨가 어떤가요?",
                "context": {
                    "emotional_state": "positive"
                }
            })

            assert chat_response.status_code == 200
            chat_data = chat_response.json()
            assert "날씨" in chat_data["response"]
            assert chat_data["emotional_tone"] == "warm"

            # Step 4: Convert response to speech
            tts_response = client.post("/api/tts", json={
                "text": chat_data["response"],
                "user_id": "test_user_123",
                "voice_profile_id": "voice_profile_456",
                "emotional_tone": chat_data["emotional_tone"],
                "speech_rate": 1.0
            })

            assert tts_response.status_code == 200
            assert tts_response.headers["content-type"] == "audio/mpeg"

    @pytest.mark.asyncio
    async def test_voice_pipeline_with_emergency_detection(self, client, mock_firebase_service, mock_stt_service, mock_llm_service):
        """Test voice pipeline with emergency detection"""

        # Mock services
        mock_firebase_service.create_conversation_session.return_value = "emergency_session_123"
        mock_stt_service.transcribe_audio.return_value = Mock(
            text="도와주세요 숨이 쉬지 않아요 가슬이 아파요",
            confidence=0.92
        )
        mock_llm_service.generate_response.return_value = Mock(
            response="긴급상황이 감지되었습니다. 즉시 119에 연락하겠습니다.",
            emotional_tone="urgent",
            needs_emergency_attention=True
        )

        with patch('src.main.firebase_service', mock_firebase_service), \
             patch('src.main.stt_service', mock_stt_service), \
             patch('src.main.llm_service', mock_llm_service):

            # Process emergency message
            stt_response = client.post(
                "/api/stt",
                files={"audio": ("emergency_audio.wav", b"emergency_audio_data", "audio/wav")},
                data={"language": "ko-KR", "user_id": "test_user_123"}
            )

            assert stt_response.status_code == 200
            stt_data = stt_response.json()
            assert "숨이" in stt_data["text"]

            # Generate emergency response
            chat_response = client.post("/api/chat", json={
                "user_id": "test_user_123",
                "session_id": "emergency_session_123",
                "message": stt_data["text"],
                "context": {
                    "emotional_state": "distressed"
                }
            })

            assert chat_response.status_code == 200
            chat_data = chat_response.json()
            assert chat_data["needs_emergency_attention"] is True

            # Trigger emergency protocol
            emergency_response = client.post("/api/emergency", json={
                "user_id": "test_user_123",
                "session_id": "emergency_session_123",
                "trigger_type": "voice_distress",
                "severity_level": "critical",
                "context": {
                    "detected_emotion": "distressed",
                    "trigger_keywords": ["숨이", "가슬아프다"]
                }
            })

            assert emergency_response.status_code == 200
            emergency_data = emergency_response.json()
            assert emergency_data["action_taken"] in ["call_119", "family_notification"]
            assert emergency_data["status"] == "initiated"

    @pytest.mark.asyncio
    async def test_voice_pipeline_error_handling(self, client, mock_stt_service):
        """Test error handling in voice pipeline"""

        # Mock STT service to raise an error
        mock_stt_service.transcribe_audio.side_effect = Exception("Speech recognition failed")

        with patch('src.main.stt_service', mock_stt_service):

            # Test STT error handling
            with open("tests/fixtures/test_audio.wav", "rb") as audio_file:
                stt_response = client.post(
                    "/api/stt",
                    files={"audio": ("test_audio.wav", audio_file, "audio/wav")},
                    data={"language": "ko-KR", "user_id": "test_user_123"}
                )

            assert stt_response.status_code == 500
            error_data = stt_response.json()
            assert "error" in error_data

    @pytest.mark.asyncio
    async def test_conversation_context_persistence(self, client, mock_firebase_service, mock_llm_service):
        """Test conversation context persistence across multiple turns"""

        # Mock services
        mock_firebase_service.create_conversation_session.return_value = "context_session_123"
        mock_firebase_service.update_conversation_session.return_value = True
        mock_llm_service.generate_response.side_effect = [
            "안녕하세요! 저는 AI 목소리입니다.",
            "네, 이전에 건강에 대해 말씀하셨죠. 어떻게 도와드릴까요?"
            "병원 예약 방법을 알려드릴게요."
        ]

        with patch('src.main.firebase_service', mock_firebase_service), \
             patch('src.main.llm_service', mock_llm_service):

            session_id = "context_session_123"

            # First message
            chat_response1 = client.post("/api/chat", json={
                "user_id": "test_user_123",
                "session_id": session_id,
                "message": "안녕하세요",
                "context": {}
            })
            assert chat_response1.status_code == 200

            # Second message with context
            chat_response2 = client.post("/api/chat", json={
                "user_id": "test_user_123",
                "session_id": session_id,
                "message": "건강이 좀 안 좋아요",
                "context": {
                    "previous_messages": [
                        {"role": "user", "content": "안녕하세요"},
                        {"role": "assistant", "content": "안녕하세요! 저는 AI 목소리입니다."}
                    ],
                    "emotional_state": "concerned"
                }
            })
            assert chat_response2.status_code == 200
            chat_data2 = chat_response2.json()
            assert "건강" in chat_data2["response"]

            # Third message
            chat_response3 = client.post("/api/chat", json={
                "user_id": "test_user_123",
                "session_id": session_id,
                "message": "병원 예약은 어떻게 해요?",
                "context": {
                    "previous_messages": [
                        {"role": "user", "content": "안녕하세요"},
                        {"role": "assistant", "content": "안녕하세요! 저는 AI 목소리입니다."},
                        {"role": "user", "content": "건강이 좀 안 좋아요"},
                        {"role": "assistant", "content": "네, 이전에 건강에 대해 말씀하셨죠. 어떻게 도와드릴까요?"}
                    ],
                    "emotional_state": "neutral"
                }
            })
            assert chat_response3.status_code == 200
            chat_data3 = chat_response3.json()
            assert "병원" in chat_data3["response"]

            # Verify context was updated
            mock_firebase_service.update_conversation_session.assert_called()


class TestPerformanceIntegration:
    """Performance integration tests for voice pipeline"""

    @pytest.mark.asyncio
    async def test_voice_pipeline_latency(self, client, mock_firebase_service, mock_stt_service, mock_llm_service, mock_tts_service, performance_thresholds):
        """Test voice pipeline meets latency requirements"""

        # Mock realistic timing
        mock_firebase_service.create_conversation_session.return_value = "perf_session_123"

        # Simulate realistic service response times
        async def mock_stt_with_delay(*args, **kwargs):
            await asyncio.sleep(0.15)  # 150ms for STT
            return Mock(text="오늘 날씨가 좋네요", confidence=0.95)

        async def mock_llm_with_delay(*args, **kwargs):
            await asyncio.sleep(0.08)  # 80ms for LLM
            return "네, 오늘은 정말 좋은 날씨입니다!"

        async def mock_tts_with_delay(*args, **kwargs):
            await asyncio.sleep(0.25)  # 250ms for TTS
            return b"audio_response"

        mock_stt_service.transcribe_audio.side_effect = mock_stt_with_delay
        mock_llm_service.generate_response.side_effect = mock_llm_with_delay
        mock_tts_service.synthesize_speech.side_effect = mock_tts_with_delay

        with patch('src.main.firebase_service', mock_firebase_service), \
             patch('src.main.stt_service', mock_stt_service), \
             patch('src.main.llm_service', mock_llm_service), \
             patch('src.main.tts_service', mock_tts_service):

            start_time = time.time()

            # STT
            with open("tests/fixtures/test_audio.wav", "rb") as audio_file:
                stt_response = client.post(
                    "/api/stt",
                    files={"audio": ("test_audio.wav", audio_file, "audio/wav")},
                    data={"language": "ko-KR", "user_id": "test_user_123"}
                )
            stt_time = time.time()
            stt_latency = stt_time - start_time

            # LLM
            chat_response = client.post("/api/chat", json={
                "user_id": "test_user_123",
                "session_id": "perf_session_123",
                "message": "오늘 날씨가 좋네요",
                "context": {"emotional_state": "positive"}
            })
            llm_time = time.time()
            llm_latency = llm_time - stt_time

            # TTS
            tts_response = client.post("/api/tts", json={
                "text": "네, 오늘은 정말 좋은 날씨입니다!",
                "user_id": "test_user_123",
                "voice_profile_id": "voice_profile_456",
                "emotional_tone": "cheerful"
            })
            total_time = time.time() - start_time

            # Verify all requests succeeded
            assert stt_response.status_code == 200
            assert chat_response.status_code == 200
            assert tts_response.status_code == 200

            # Verify performance thresholds
            assert stt_latency < performance_thresholds["stt_max_time"], f"STT too slow: {stt_latency}s"
            assert llm_latency < performance_thresholds["llm_max_time"], f"LLM too slow: {llm_latency}s"
            assert total_time < performance_thresholds["total_max_time"], f"Total pipeline too slow: {total_time}s"

    @pytest.mark.asyncio
    async def test_concurrent_sessions_performance(self, client, mock_firebase_service, mock_llm_service):
        """Test performance with multiple concurrent sessions"""

        # Mock services
        mock_firebase_service.create_conversation_session.return_value = "concurrent_session_"
        mock_llm_service.generate_response.return_value = "테스트 응답입니다."

        with patch('src.main.firebase_service', mock_firebase_service), \
             patch('src.main.llm_service', mock_llm_service):

            # Create multiple concurrent requests
            async def make_request(session_id: int):
                start_time = time.time()

                response = client.post("/api/chat", json={
                    "user_id": f"user_{session_id}",
                    "session_id": f"session_{session_id}",
                    "message": f"테스트 메시지 {session_id}",
                    "context": {}
                })

                end_time = time.time()
                return {
                    "session_id": session_id,
                    "status_code": response.status_code,
                    "latency": end_time - start_time
                }

            # Run 10 concurrent requests
            tasks = [make_request(i) for i in range(10)]
            results = await asyncio.gather(*tasks)

            # Verify all requests succeeded
            successful_requests = [r for r in results if r["status_code"] == 200]
            assert len(successful_requests) == 10

            # Verify reasonable latency (should not degrade significantly with load)
            avg_latency = sum(r["latency"] for r in successful_requests) / len(successful_requests)
            assert avg_latency < 2.0, f"Average latency too high with load: {avg_latency}s"

            max_latency = max(r["latency"] for r in successful_requests)
            assert max_latency < 5.0, f"Max latency too high with load: {max_latency}s"


# Mock class for testing
class Mock:
    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)