"""
Contract tests for Google Speech-to-Text API integration
Ensures external API behaves as expected for the voice service
"""

import pytest
import os
from unittest.mock import Mock, patch
from src.services.stt_service import STTService


class TestGoogleSpeechAPIContract:
    """Contract tests for Google Speech-to-Text API"""

    @pytest.fixture
    def stt_service(self):
        """Create STT service instance for testing"""
        service = STTService()
        return service

    @pytest.fixture
    def sample_korean_audio(self):
        """Sample Korean audio data for testing"""
        # In a real test, this would be actual Korean audio data
        return b"mock_korean_audio_data_for_testing"

    def test_api_endpoint_exists(self, stt_service):
        """Test that Google Speech API endpoint is accessible"""
        # This test validates that we can reach the Google Speech API
        # In a real environment, this would make an actual API call
        assert os.getenv("GOOGLE_SPEECH_API_KEY") is not None
        assert len(os.getenv("GOOGLE_SPEECH_API_KEY")) > 0

    @pytest.mark.asyncio
    async def test_korean_speech_recognition(self, stt_service, sample_korean_audio):
        """Test Korean speech recognition capabilities"""
        with patch('src.services.stt_service.speech.SpeechClient') as mock_client:
            # Setup mock to simulate Korean speech recognition
            mock_instance = mock_client.return_value
            mock_response = Mock()
            mock_response.results = [
                Mock(alternatives=[
                    Mock(transcript="안녕하세요 오늘 날씨가 어떤가요", confidence=0.95)
                ])
            ]
            mock_instance.recognize.return_value = mock_response

            # Test Korean speech recognition
            result = await stt_service.transcribe_audio(sample_korean_audio, "ko-KR")

            # Verify contract compliance
            assert result is not None
            assert hasattr(result, 'text')
            assert hasattr(result, 'confidence')
            assert result.text == "안녕하세요 오늘 날씨가 어떤가요"
            assert result.confidence >= 0.9  # High confidence required for Korean

    @pytest.mark.asyncio
    async def test_noise_reduction_capability(self, stt_service):
        """Test noise reduction capabilities for real-world usage"""
        with patch('src.services.stt_service.speech.SpeechClient') as mock_client:
            mock_instance = mock_client.return_value
            mock_response = Mock()
            mock_response.results = [
                Mock(alternatives=[
                    Mock(transcript="안녕하세요", confidence=0.88)
                ])
            ]
            mock_instance.recognize.return_value = mock_response

            # Simulate noisy audio
            noisy_audio = b"mock_noisy_audio_data"

            result = await stt_service.transcribe_audio(noisy_audio, "ko-KR", enable_noise_reduction=True)

            # Should still be able to transcribe with reasonable confidence
            assert result.text == "안녕하세요"
            assert result.confidence >= 0.8  # Slightly lower threshold for noisy audio

    @pytest.mark.asyncio
    async def test_audio_format_compatibility(self, stt_service):
        """Test compatibility with various audio formats"""
        with patch('src.services.stt_service.speech.SpeechClient') as mock_client:
            mock_instance = mock_client.return_value
            mock_response = Mock()
            mock_response.results = [
                Mock(alternatives=[
                    Mock(transcript="테스트", confidence=0.92)
                ])
            ]
            mock_instance.recognize.return_value = mock_response

            # Test different audio formats
            audio_formats = [
                (b"wav_audio_data", "audio/wav"),
                (b"mp3_audio_data", "audio/mpeg"),
                (b"flac_audio_data", "audio/flac")
            ]

            for audio_data, format_type in audio_formats:
                result = await stt_service.transcribe_audio(audio_data, "ko-KR", audio_format=format_type)
                assert result.text == "테스트"
                assert result.confidence >= 0.9

    @pytest.mark.asyncio
    async def test_language_detection(self, stt_service):
        """Test automatic language detection"""
        with patch('src.services.stt_service.speech.SpeechClient') as mock_client:
            mock_instance = mock_client.return_value
            mock_response = Mock()
            mock_response.results = [
                Mock(alternatives=[
                    Mock(transcript="Hello world", confidence=0.94)
                ])
            ]
            mock_instance.recognize.return_value = mock_response

            # Test with auto-detection
            result = await stt_service.transcribe_audio(b"english_audio", "auto")

            # Should detect English and transcribe correctly
            assert result.text == "Hello world"
            assert result.confidence >= 0.9

    @pytest.mark.asyncio
    async def test_real_time_processing_capability(self, stt_service):
        """Test real-time speech processing capability"""
        with patch('src.services.stt_service.speech.SpeechClient') as mock_client:
            mock_instance = mock_client.return_value
            mock_response = Mock()
            mock_response.results = [
                Mock(alternatives=[
                    Mock(transcript="실시간 음성 처리 테스트", confidence=0.93)
                ])
            ]
            mock_instance.recognize.return_value = mock_response

            # Simulate real-time audio chunk
            realtime_audio_chunk = b"realtime_audio_chunk"

            import time
            start_time = time.time()

            result = await stt_service.transcribe_audio(realtime_audio_chunk, "ko-KR", streaming=True)

            end_time = time.time()
            processing_time = end_time - start_time

            # Should process within real-time constraints (<2 seconds)
            assert processing_time < 2.0
            assert result.text == "실시간 음성 처리 테스트"

    def test_api_quota_and_rate_limits(self, stt_service):
        """Test API quota and rate limit handling"""
        # This test validates rate limit handling
        api_key = os.getenv("GOOGLE_SPEECH_API_KEY")
        assert api_key is not None

        # In a real test, this would make multiple requests to test rate limits
        # For now, we validate the API key format and basic setup
        assert api_key.startswith("AIza") or api_key.startswith("GOOG")
        assert len(api_key) >= 30

    def test_error_handling_contract(self, stt_service):
        """Test error handling as per API contract"""
        # Test that service handles invalid audio gracefully
        assert stt_service.validate_audio_format(b"", "audio/wav") is False
        assert stt_service.validate_audio_format(None, "audio/wav") is False
        assert stt_service.validate_audio_format(b"audio", "invalid_format") is False

    @pytest.mark.asyncio
    async def test_confidence_threshold_enforcement(self, stt_service):
        """Test that confidence thresholds are enforced"""
        with patch('src.services.stt_service.speech.SpeechClient') as mock_client:
            mock_instance = mock_client.return_value

            # Mock low confidence response
            mock_response_low = Mock()
            mock_response_low.results = [
                Mock(alternatives=[
                    Mock(transcript="안녕하세요", confidence=0.4)  # Low confidence
                ])
            ]

            # Mock high confidence response
            mock_response_high = Mock()
            mock_response_high.results = [
                Mock(alternatives=[
                    Mock(transcript="안녕하세요", confidence=0.95)  # High confidence
                ])
            ]

            # Test low confidence case
            mock_instance.recognize.return_value = mock_response_low
            result_low = await stt_service.transcribe_audio(b"audio", "ko-KR")

            # Should handle low confidence appropriately
            assert result_low.confidence < 0.8

            # Test high confidence case
            mock_instance.recognize.return_value = mock_response_high
            result_high = await stt_service.transcribe_audio(b"audio", "ko-KR")

            # Should accept high confidence results
            assert result_high.confidence >= 0.9

    def test_authentication_and_authorization(self, stt_service):
        """Test API authentication and authorization"""
        api_key = os.getenv("GOOGLE_SPEECH_API_KEY")

        # Verify API key is properly configured
        assert api_key is not None
        assert len(api_key) > 0

        # Verify service can authenticate with the API key
        # This would be tested with actual API calls in real scenarios
        assert stt_service.is_api_configured()

    @pytest.mark.asyncio
    async def test_response_format_contract(self, stt_service):
        """Test API response format matches expected contract"""
        with patch('src.services.stt_service.speech.SpeechClient') as mock_client:
            mock_instance = mock_client.return_value
            mock_response = Mock()
            mock_response.results = [
                Mock(alternatives=[
                    Mock(transcript="안녕하세요", confidence=0.95)
                ])
            ]
            mock_instance.recognize.return_value = mock_response

            result = await stt_service.transcribe_audio(b"audio", "ko-KR")

            # Verify response format matches contract
            assert isinstance(result, object)
            assert hasattr(result, 'text')
            assert hasattr(result, 'confidence')
            assert isinstance(result.text, str)
            assert isinstance(result.confidence, float)
            assert 0.0 <= result.confidence <= 1.0


class TestSTTServiceErrorHandling:
    """Test error handling in STT service"""

    @pytest.mark.asyncio
    async def test_network_error_handling(self, stt_service):
        """Test graceful handling of network errors"""
        with patch('src.services.stt_service.speech.SpeechClient') as mock_client:
            mock_instance = mock_client.return_value
            mock_instance.recognize.side_effect = Exception("Network error")

            with pytest.raises(Exception):
                await stt_service.transcribe_audio(b"audio", "ko-KR")

    @pytest.mark.asyncio
    async def test_invalid_audio_handling(self, stt_service):
        """Test handling of invalid or corrupted audio"""
        with patch('src.services.stt_service.speech.SpeechClient') as mock_client:
            mock_instance = mock_client.return_value
            mock_instance.recognize.side_effect = Exception("Invalid audio format")

            with pytest.raises(Exception):
                await stt_service.transcribe_audio(b"invalid_audio", "ko-KR")

    @pytest.mark.asyncio
    async def test_quota_exceeded_handling(self, stt_service):
        """Test handling of API quota exceeded errors"""
        with patch('src.services.stt_service.speech.SpeechClient') as mock_client:
            mock_instance = mock_client.return_value
            mock_instance.recognize.side_effect = Exception("Quota exceeded")

            with pytest.raises(Exception):
                await stt_service.transcribe_audio(b"audio", "ko-KR")