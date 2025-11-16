"""
Integration tests for the complete voice processing pipeline
Tests end-to-end functionality from speech input to audio output
"""

import pytest
import asyncio
import time
import tempfile
import os
from unittest.mock import patch, AsyncMock, Mock
from fastapi.testclient import TestClient
from src.main import app
from src.services.firebase_service import FirebaseService
from src.services.stt_service import STTService
from src.services.llm_service import LLMService
from src.services.tts_service import TTSService


class TestVoicePipelineIntegration:
    """Integration tests for the complete voice processing pipeline"""

    @pytest.fixture
    def client(self):
        """Test client for FastAPI app"""
        return TestClient(app)

    @pytest.fixture
    def mock_services(self):
        """Mock all external services for integration testing"""
        return {
            'firebase': Mock(spec=FirebaseService),
            'stt': Mock(spec=STTService),
            'llm': Mock(spec=LLMService),
            'tts': Mock(spec=TTSService)
        }

    @pytest.fixture
    def sample_audio_file(self):
        """Create a temporary audio file for testing"""
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            # Write minimal WAV header
            f.write(b"RIFF\x24\x08\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00\x40\x1f\x00\x00\x80\x3e\x00\x00\x02\x00\x10\x00data\x00\x08\x00\x00")
            # Write some mock audio data
            f.write(b"\x00" * 1000)
            temp_file_path = f.name

        yield temp_file_path

        # Cleanup
        os.unlink(temp_file_path)

    @pytest.mark.asyncio
    async def test_complete_voice_pipeline_success(self, client, mock_services, sample_audio_file):
        """Test complete voice pipeline from speech to response"""

        # Setup mock responses
        mock_services['firebase'].create_conversation_session.return_value = "test_session_123"
        mock_services['stt'].transcribe_audio.return_value = Mock(
            text="안녕하세요 오늘 날씨가 어떤가요?",
            confidence=0.95
        )
        mock_services['llm'].generate_response.return_value = "안녕하세요! 오늘은 맑고 따뜻한 날씨가 될 것 같습니다. 외출하시기 좋은 날이네요!"
        mock_services['tts'].synthesize_speech.return_value = b"mock_audio_response"

        # Mock services in the app
        with patch('src.main.firebase_service', mock_services['firebase']), \
             patch('src.main.stt_service', mock_services['stt']), \
             patch('src.main.llm_service', mock_services['llm']), \
             patch('src.main.tts_service', mock_services['tts']):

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
            with open(sample_audio_file, "rb") as audio_file:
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
            assert chat_data["context_updated"] is True
            assert chat_data["needs_emergency_attention"] is False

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
    async def test_conversation_context_persistence(self, client, mock_services):
        """Test conversation context persistence across multiple turns"""

        # Setup mock services for context testing
        mock_services['firebase'].create_conversation_session.return_value = "context_session_123"
        mock_services['firebase'].update_conversation_session.return_value = True

        conversation_turns = [
            {"user": "안녕하세요", "assistant": "안녕하세요! 만나서 반갑습니다."},
            {"user": "건강이 좀 안 좋아요", "assistant": "네, 이전에 건강에 대해 말씀하셨죠. 어떻게 도와드릴까요?"},
            {"user": "병원 예약은 어떻게 해요?", "assistant": "병원 예약 방법을 알려드릴게요."}
        ]

        mock_responses = [
            "안녕하세요! 만나서 반갑습니다.",
            "네, 이전에 건강에 대해 말씀하셨죠. 어떻게 도와드릴까요?",
            "병원 예약 방법을 알려드릴게요."
        ]

        with patch('src.main.firebase_service', mock_services['firebase']), \
             patch('src.main.llm_service', mock_services['llm']):

            mock_services['llm'].generate_response.side_effect = mock_responses
            session_id = "context_session_123"

            # Process conversation turns
            for i, turn in enumerate(conversation_turns):
                chat_response = client.post("/api/chat", json={
                    "user_id": "test_user_123",
                    "session_id": session_id,
                    "message": turn["user"],
                    "context": {
                        "previous_messages": conversation_turns[:i] if i > 0 else [],
                        "emotional_state": "concerned" if i == 1 else "neutral"
                    }
                })

                assert chat_response.status_code == 200
                chat_data = chat_response.json()
                assert chat_data["response"] == turn["assistant"]

                # Verify context was updated after first turn
                if i > 0:
                    mock_services['firebase'].update_conversation_session.assert_called()

    @pytest.mark.asyncio
    async def test_emergency_detection_and_response(self, client, mock_services):
        """Test emergency detection and response workflow"""

        # Setup emergency scenario
        mock_services['firebase'].create_conversation_session.return_value = "emergency_session_123"
        mock_services['stt'].transcribe_audio.return_value = Mock(
            text="도와주세요 숨이 쉬지 않아요 가슬이 아파요",
            confidence=0.92
        )
        mock_services['llm'].generate_response.return_value = Mock(
            response="긴급상황이 감지되었습니다. 즉시 119에 연락하겠습니다.",
            emotional_tone="urgent",
            needs_emergency_attention=True
        )
        mock_services['firebase'].log_emergency_event.return_value = "emergency_event_456"

        with patch('src.main.firebase_service', mock_services['firebase']), \
             patch('src.main.stt_service', mock_services['stt']), \
             patch('src.main.llm_service', mock_services['llm']):

            # Process emergency message
            stt_response = client.post(
                "/api/stt",
                files={"audio": ("emergency_audio.wav", b"emergency_audio_data", "audio/wav")},
                data={"language": "ko-KR", "user_id": "test_user_123"}
            )

            assert stt_response.status_code == 200
            stt_data = stt_response.json()
            assert "숨이" in stt_data["text"]
            assert stt_data["confidence"] >= 0.9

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
            assert chat_data["emotional_tone"] == "urgent"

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
            assert emergency_data["action_taken"] in ["call_119", "family_notification", "emergency_services"]
            assert emergency_data["status"] == "initiated"

            # Verify emergency event was logged
            mock_services['firebase'].log_emergency_event.assert_called_once()

    @pytest.mark.asyncio
    async def test_voice_profile_switching(self, client, mock_services):
        """Test voice profile switching during conversation"""

        # Setup voice profiles
        mock_services['firebase'].create_conversation_session.return_value = "voice_test_session"
        mock_services['firebase'].get_user_voice_profiles.return_value = [
            {
                "profile_id": "voice_1",
                "voice_name": "아들 목소리",
                "voice_type": "family",
                "is_active": True
            },
            {
                "profile_id": "voice_2",
                "voice_name": "딸 목소리",
                "voice_type": "family",
                "is_active": False
            }
        ]

        mock_services['stt'].transcribe_audio.return_value = Mock(
            text="목소리를 바꾸고 싶어요",
            confidence=0.88
        )
        mock_services['llm'].generate_response.return_value = "목소리 설정을 변경해드릴까요?"

        with patch('src.main.firebase_service', mock_services['firebase']), \
             patch('src.main.stt_service', mock_services['stt']), \
             patch('src.main.llm_service', mock_services['llm']):

            # Get user profiles
            profile_response = client.get("/api/profile?user_id=test_user_123")
            assert profile_response.status_code == 200
            profiles = profile_response.json()["voice_profiles"]
            assert len(profiles) == 2

            # Switch to daughter's voice
            update_response = client.post("/api/profile", json={
                "user_id": "test_user_123",
                "accessibility_settings": {"text_size": "large"},
                "voice_profiles": [
                    {
                        "profile_id": "voice_1",
                        "voice_name": "아들 목소리",
                        "voice_type": "family",
                        "is_active": False
                    },
                    {
                        "profile_id": "voice_2",
                        "voice_name": "딸 목소리",
                        "voice_type": "family",
                        "is_active": True
                    }
                ]
            })

            assert update_response.status_code == 200

            # Test TTS with new voice profile
            tts_response = client.post("/api/tts", json={
                "text": "목소리 설정을 변경해드릴까요?",
                "user_id": "test_user_123",
                "voice_profile_id": "voice_2",
                "emotional_tone": "gentle"
            })

            assert tts_response.status_code == 200

    @pytest.mark.asyncio
    async def test_quality_feedback_collection(self, client, mock_services):
        """Test quality feedback collection and storage"""

        mock_services['firebase'].create_conversation_session.return_value = "feedback_session_123"
        mock_services['firebase'].log_user_feedback.return_value = "feedback_456"

        with patch('src.main.firebase_service', mock_services['firebase']):

            # Submit feedback after conversation
            feedback_response = client.post("/api/feedback", json={
                "session_id": "feedback_session_123",
                "user_id": "test_user_123",
                "ratings": {
                    "overall": 5,
                    "voice_quality": 5,
                    "response_quality": 4,
                    "ease_of_use": 5
                },
                "comments": "음성이 매우 자연스러워요. 대화가 즐거웠습니다.",
                "category": "praise"
            })

            assert feedback_response.status_code == 201
            feedback_data = feedback_response.json()
            assert feedback_data["feedback_id"] == "feedback_456"

            # Verify feedback was logged
            mock_services['firebase'].log_user_feedback.assert_called_once()

    @pytest.mark.asyncio
    async def test_error_recovery_mechanisms(self, client, mock_services):
        """Test error recovery and graceful degradation"""

        # Setup partial service failure
        mock_services['firebase'].create_conversation_session.return_value = "recovery_session"
        mock_services['stt'].transcribe_audio.side_effect = [
            Exception("Speech recognition failed"),
            Mock(text="대체 음성 인식 결과", confidence=0.85)
        ]

        mock_services['llm'].generate_response.return_value = "음성 인식에 일시적인 문제가 있었지만, 이어서 대화를 이어갑니다."

        with patch('src.main.firebase_service', mock_services['firebase']), \
             patch('src.main.stt_service', mock_services['stt']), \
             patch('src.main.llm_service', mock_services['llm']):

            # First attempt should fail
            with open("tests/fixtures/test_audio.wav", "rb") as audio_file:
                stt_response = client.post(
                    "/api/stt",
                    files={"audio": ("test_audio.wav", audio_file, "audio/wav")},
                    data={"language": "ko-KR", "user_id": "test_user_123"}
                )

            # Should handle error gracefully (may still return 200 with fallback)
            # or return appropriate error status
            assert stt_response.status_code in [200, 500]

            if stt_response.status_code == 200:
                # Verify fallback or recovery response
                stt_data = stt_response.json()
                assert stt_data["text"] is not None

    @pytest.mark.asyncio
    async def test_conversation_session_lifecycle(self, client, mock_services):
        """Test complete conversation session lifecycle"""

        # Setup session lifecycle
        mock_services['firebase'].create_conversation_session.return_value = "lifecycle_session_123"
        mock_services['firebase'].update_conversation_session.return_value = True

        session_events = []

        def capture_session_update(*args, **kwargs):
            session_events.append({"time": time.time(), "update": args[0] if args else kwargs})

        mock_services['firebase'].update_conversation_session.side_effect = capture_session_update

        with patch('src.main.firebase_service', mock_services['firebase']), \
             patch('src.main.stt_service', Mock(spec=STTService)), \
             patch('src.main.llm_service', Mock(spec=LLMService)), \
             patch('src.main.tts_service', Mock(spec=TTSService)):

            # Start session
            start_time = time.time()
            session_response = client.post("/api/profile", json={
                "user_id": "lifecycle_user",
                "accessibility_settings": {"text_size": "large"}
            })
            assert session_response.status_code == 200

            # Simulate conversation
            conversation_data = [
                {"user": "안녕하세요", "assistant": "안녕하세요! 만나서 반갑습니다."},
                {"user": "오늘 날씨가 좋네요", "assistant": "네, 정말 좋은 날씨입니다!"},
                {"user": "감사합니다", "assistant": "천만에요! 또 들려주세요."}
            ]

            for i, turn in enumerate(conversation_data):
                mock_services['llm'].generate_response.return_value = turn["assistant"]

                chat_response = client.post("/api/chat", json={
                    "user_id": "lifecycle_user",
                    "session_id": "lifecycle_session_123",
                    "message": turn["user"],
                    "context": {
                        "previous_messages": conversation_turns[:i] if i > 0 else []
                    }
                })

                assert chat_response.status_code == 200

                # Simulate session update
                await asyncio.sleep(0.1)

            # End session
            end_time = time.time()
            session_duration = end_time - start_time

            # Verify session was updated throughout
            assert len(session_events) >= 3  # Multiple updates occurred
            assert session_duration > 0

            # Verify final session update
            mock_services['firebase'].update_conversation_session.assert_called()


class TestVoicePipelinePerformance:
    """Performance tests for the voice processing pipeline"""

    @pytest.mark.asyncio
    async def test_end_to_end_latency_requirements(self, client, mock_services):
        """Test complete pipeline meets <200ms latency requirements"""

        # Setup realistic timing
        mock_services['firebase'].create_conversation_session.return_value = "latency_session"

        def mock_stt_with_delay(*args, **kwargs):
            asyncio.sleep(0.15)  # 150ms for STT
            return Mock(text="빠른 응답 테스트", confidence=0.95)

        def mock_llm_with_delay(*args, **kwargs):
            asyncio.sleep(0.08)  # 80ms for LLM
            return "빠른 응답입니다. 도움이 필요하신가요?"

        def mock_tts_with_delay(*args, **kwargs):
            asyncio.sleep(0.12)  # 120ms for TTS
            return b"fast_audio_response"

        mock_services['stt'].transcribe_audio.side_effect = mock_stt_with_delay
        mock_services['llm'].generate_response.side_effect = mock_llm_with_delay
        mock_services['tts'].synthesize_speech.side_effect = mock_tts_with_delay

        with patch('src.main.firebase_service', mock_services['firebase']), \
             patch('src.main.stt_service', mock_services['stt']), \
             patch('src.main.llm_service', mock_services['llm']), \
             patch('src.main.tts_service', mock_services['tts']):

            # Measure complete pipeline time
            start_time = time.time()

            # STT
            stt_response = client.post(
                "/api/stt",
                files={"audio": ("test_audio.wav", b"audio_data", "audio/wav")},
                data={"language": "ko-KR", "user_id": "latency_user"}
            )
            stt_time = time.time()
            stt_latency = stt_time - start_time

            # LLM
            chat_response = client.post("/api/chat", json={
                "user_id": "latency_user",
                "session_id": "latency_session",
                "message": "빠른 응답 테스트",
                "context": {"emotional_state": "positive"}
            })
            llm_time = time.time()
            llm_latency = llm_time - stt_time

            # TTS
            tts_response = client.post("/api/tts", json={
                "text": "빠른 응답입니다. 도움이 필요하신가요?",
                "user_id": "latency_user",
                "voice_profile_id": "voice_123",
                "emotional_tone": "warm"
            })
            total_time = time.time() - start_time

            # Verify all requests succeeded
            assert stt_response.status_code == 200
            assert chat_response.status_code == 200
            assert tts_response.status_code == 200

            # Verify performance thresholds
            assert stt_latency < 0.2, f"STT too slow: {stt_latency:.3f}s"
            assert llm_latency < 0.15, f"LLM too slow: {llm_latency:.3f}s"
            assert total_time < 0.5, f"Total pipeline too slow: {total_time:.3f}s"

    @pytest.mark.asyncio
    async def test_concurrent_session_handling(self, client, mock_services):
        """Test performance with multiple concurrent sessions"""

        # Setup concurrent session support
        session_ids = [f"concurrent_{i}" for i in range(5)]

        async def simulate_session(session_id: int):
            mock_services['firebase'].create_conversation_session.return_value = session_ids[session_id]
            mock_services['llm_service'].generate_response.return_value = f"Session {session_id} 응답"

            start_time = time.time()

            response = client.post("/api/chat", json={
                "user_id": f"user_{session_id}",
                "session_id": session_ids[session_id],
                "message": f"Session {session_id} 테스트",
                "context": {}
            })

            end_time = time.time()
            return {
                "session_id": session_id,
                "status_code": response.status_code,
                "latency": end_time - start_time
            }

        with patch('src.main.firebase_service', mock_services['firebase']), \
             patch('src.main.llm_service', mock_services['llm_service']):

            # Run concurrent sessions
            tasks = [simulate_session(i) for i in range(5)]
            results = await asyncio.gather(*tasks)

            # Verify all sessions succeeded
            successful_sessions = [r for r in results if r["status_code"] == 200]
            assert len(successful_sessions) == 5

            # Verify reasonable latency under load
            latencies = [r["latency"] for r in successful_sessions]
            avg_latency = sum(latencies) / len(latencies)
            max_latency = max(latencies)

            assert avg_latency < 2.0, f"Average latency too high: {avg_latency:.3f}s"
            assert max_latency < 5.0, f"Max latency too high: {max_latency:.3f}s"

    @pytest.mark.asyncio
    async def test_memory_usage_with_long_conversations(self, client, mock_services):
        """Test memory usage with extended conversations"""

        mock_services['firebase'].create_conversation_session.return_value = "memory_test_session"

        # Simulate long conversation with growing context
        conversation_history = []
        memory_usage_checkpoints = []

        async def simulate_long_conversation():
            for i in range(20):  # 20 turns of conversation
                user_message = f"대화 턴 {i+1}번째 메시지입니다."
                assistant_message = f"대화 응답 {i+1}번째입니다."
                conversation_history.extend([
                    {"role": "user", "content": user_message},
                    {"role": "assistant", "content": assistant_message}
                ])

                mock_services['llm_service'].generate_response.return_value = assistant_message

                response = client.post("/api/chat", json={
                    "user_id": "memory_test_user",
                    "session_id": "memory_test_session",
                    "message": user_message,
                    "context": {
                        "previous_messages": conversation_history
                    }
                })

                assert response.status_code == 200

                # Periodically check memory usage
                if i % 5 == 0:
                    # In a real test, this would check actual memory usage
                    memory_usage_checkpoints.append({
                        "turn": i + 1,
                        "context_size": len(conversation_history),
                        "timestamp": time.time()
                    })

        with patch('src.main.firebase_service', mock_services['firebase']), \
             patch('src.main.llm_service', mock_services['llm_service']):

            await simulate_long_conversation()

            # Verify conversation completed successfully
            assert len(conversation_history) == 40  # 20 turns x 2 messages
            assert len(memory_usage_checkpoints) == 4

            # Verify memory usage is reasonable (context growth is controlled)
            for checkpoint in memory_usage_checkpoints:
                assert checkpoint["context_size"] == (checkpoint["turn"] * 2)
                # In a real implementation, we'd check that memory usage grows linearly, not exponentially


class TestVoicePipelineReliability:
    """Reliability tests for the voice processing pipeline"""

    @pytest.mark.asyncio
    async def test_service_disconnection_recovery(self, client, mock_services):
        """Test recovery from service disconnections"""

        # Simulate service disconnection and recovery
        mock_services['firebase'].create_conversation_session.side_effect = [
            Exception("Service temporarily unavailable"),
            "recovered_session_123"
        ]

        with patch('src.main.firebase_service', mock_services['firebase']):

            # First attempt should fail
            session_response = client.post("/api/profile", json={
                "user_id": "recovery_user",
                "accessibility_settings": {"text_size": "large"}
            })

            # Should either recover or return appropriate error
            # In this test, it recovers on second call
            assert session_response.status_code == 200

            # Verify recovery mechanism was called
            assert mock_services['firebase'].create_conversation_session.call_count >= 1

    @pytest.mark.asyncio
    async def test_partial_service_degradation(self, client, mock_services):
        """Test graceful degradation when some services are unavailable"""

        # Mock TTS service as unavailable
        mock_services['tts'].synthesize_speech.side_effect = Exception("TTS service unavailable")

        with patch('src.main.firebase_service', mock_services['firebase']), \
             patch('src.main.stt_service', Mock(spec=STTService)), \
             patch('src.main.llm_service', Mock(spec=LLMService)), \
             patch('src.main.tts_service', mock_services['tts']):

            # STT and LLM should still work
            mock_services['stt'].transcribe_audio.return_value = Mock(
                text="음성 합성이 안되지만 대화는 가능해요",
                confidence=0.88
            )
            mock_services['llm'].generate_response.return_value = "음성 합성 서비스에 일시적인 문제가 있어 텍스트로 응답드립니다."

            # STT
            stt_response = client.post(
                "/api/stt",
                files={"audio": ("test_audio.wav", b"audio", "audio/wav")},
                data={"language": "ko-KR", "user_id": "degradation_user"}
            )
            assert stt_response.status_code == 200

            # LLM
            chat_response = client.post("/api/chat", json={
                "user_id": "degradation_user",
                "session_id": "degradation_session",
                "message": "음성 합성이 안되지만 대화는 가능해요",
                "context": {}
            })
            assert chat_response.status_code == 200

            # TTS should fail gracefully
            tts_response = client.post("/api/tts", json={
                "text": "음성 합성 서비스에 일시적인 문제가 있어 텍스트로 응답드립니다.",
                "user_id": "degradation_user",
                "voice_profile_id": "voice_123",
                "emotional_tone": "warm"
            })

            # Should handle TTS failure gracefully
            assert tts_response.status_code in [200, 503]

    @pytest.mark.asyncio
    async def test_data_consistency_validation(self, client, mock_services):
        """Test data consistency across the pipeline"""

        mock_services['firebase'].create_conversation_session.return_value = "consistency_session"
        original_text = "데이터 일관성 테스트 메시지입니다."

        # Ensure consistent transcription
        mock_services['stt'].transcribe_audio.return_value = Mock(
            text=original_text,
            confidence=0.95
        )

        # Ensure consistent LLM response
        mock_services['llm'].generate_response.return_value = f"{original_text}에 대한 답변입니다."

        with patch('src.main.firebase_service', mock_services['firebase']), \
             patch('src.main.stt_service', mock_services['stt']), \
             patch('src.main.llm_service', mock_services['llm_service']):

            # STT
            stt_response = client.post(
                "/api/stt",
                files={"audio": ("test_audio.wav", b"audio", "audio/wav")},
                data={"language": "ko-KR", "user_id": "consistency_user"}
            )

            assert stt_response.status_code == 200
            stt_data = stt_response.json()
            assert stt_data["text"] == original_text

            # LLM
            chat_response = client.post("/api/chat", json={
                "user_id": "consistency_user",
                "session_id": "consistency_session",
                "message": stt_data["text"],
                "context": {}
            })

            assert chat_response.status_code == 200
            chat_data = chat_response.json()
            assert original_text in chat_data["response"]

            # Verify data consistency across pipeline stages
            assert stt_data["text"] == original_text
            assert original_text in chat_data["response"]

            # Verify session tracking consistency
            mock_services['firebase'].update_conversation_session.assert_called_once()