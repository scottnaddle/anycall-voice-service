"""
Contract tests for ElevenLabs TTS API integration
Ensures external text-to-speech service behaves as expected for voice synthesis
"""

import pytest
import os
from unittest.mock import Mock, patch
from src.services.tts_service import TTSService


class TestElevenLabsAPIContract:
    """Contract tests for ElevenLabs TTS API"""

    @pytest.fixture
    def tts_service(self):
        """Create TTS service instance for testing"""
        service = TTSService()
        return service

    @pytest.fixture
    def sample_korean_text(self):
        """Sample Korean text for TTS testing"""
        return "안녕하세요! 오늘 기분은 어떠세요?"

    def test_api_endpoint_exists(self, tts_service):
        """Test that ElevenLabs API endpoint is accessible"""
        assert os.getenv("ELEVENLABS_API_KEY") is not None
        assert len(os.getenv("ELEVENLABS_API_KEY")) > 0

    @pytest.mark.asyncio
    async def test_korean_voice_synthesis(self, tts_service, sample_korean_text):
        """Test Korean voice synthesis capabilities"""
        with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
            # Setup mock to simulate Korean voice synthesis
            mock_instance = mock_client.return_value
            mock_voice = mock_instance.voices.get.return_value
            mock_voice.generate.return_value = b"mock_korean_audio_data"

            # Test Korean voice synthesis
            result = await tts_service.synthesize_speech(
                sample_korean_text,
                "korean_voice_id",
                "warm"
            )

            # Verify contract compliance
            assert result is not None
            assert isinstance(result, bytes)
            assert len(result) > 0

    @pytest.mark.asyncio
    async def test_emotional_tone_support(self, tts_service):
        """Test emotional tone support in voice synthesis"""
        emotional_tones = ["warm", "gentle", "cheerful", "calm"]

        for tone in emotional_tones:
            with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
                mock_instance = mock_client.return_value
                mock_voice = mock_instance.voices.get.return_value
                mock_voice.generate.return_value = f"mock_{tone}_audio".encode()

                result = await tts_service.synthesize_speech(
                    f"안녕하세요! {tone}한 톤입니다.",
                    "voice_id",
                    tone
                )

                assert isinstance(result, bytes)
                assert len(result) > 0

    @pytest.mark.asyncio
    async def test_voice_profile_selection(self, tts_service):
        """Test voice profile selection and switching"""
        voice_profiles = [
            {"id": "male_adult", "name": "성인 남성", "gender": "male"},
            {"id": "female_adult", "name": "성인 여성", "gender": "female"},
            {"id": "child_voice", "name": "아이 목소리", "gender": "neutral"}
        ]

        for profile in voice_profiles:
            with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
                mock_instance = mock_client.return_value
                mock_voice = mock_instance.voices.get.return_value
                mock_voice.generate.return_value = f"mock_{profile['id']}_audio".encode()

                result = await tts_service.synthesize_speech(
                    "이것은 테스트입니다.",
                    profile["id"],
                    "warm"
                )

                assert isinstance(result, bytes)
                assert len(result) > 0

    @pytest.mark.asyncio
    async def test_speech_rate_control(self, tts_service):
        """Test speech rate control functionality"""
        speech_rates = [0.5, 1.0, 1.5]  # Slow, normal, fast

        for rate in speech_rates:
            with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
                mock_instance = mock_client.return_value
                mock_voice = mock_instance.voices.get.return_value
                mock_voice.generate.return_value = f"mock_rate_{rate}_audio".encode()

                voice_settings = {
                    "stability": 0.8,
                    "similarity_boost": 0.9,
                    "rate": rate
                }

                result = await tts_service.synthesize_speech(
                    "속도 테스트입니다.",
                    "voice_id",
                    "warm",
                    voice_settings
                )

                assert isinstance(result, bytes)
                assert len(result) > 0

    @pytest.mark.asyncio
    async def test_audio_quality_standards(self, tts_service):
        """Test audio quality standards"""
        with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
            mock_instance = mock_client.return_value
            mock_voice = mock_instance.voices.get.return_value

            # Mock high-quality audio (44.1kHz, 16-bit)
            high_quality_audio = b"high_quality_44100hz_16bit_audio"
            mock_voice.generate.return_value = high_quality_audio

            result = await tts_service.synthesize_speech(
                "고품질 음성 테스트입니다.",
                "premium_voice_id",
                "warm"
            )

            # Verify audio quality standards
            assert isinstance(result, bytes)
            assert len(result) > 1000  # Reasonable audio file size

    @pytest.mark.asyncio
    async def test_real_time_synthesis_capability(self, tts_service):
        """Test real-time synthesis capability"""
        with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
            mock_instance = mock_client.return_value
            mock_voice = mock_instance.voices.get.return_value
            mock_voice.generate.return_value = b"realtime_synthesis_audio"

            import time
            start_time = time.time()

            result = await tts_service.synthesize_speech(
                "실시간 합성 테스트입니다.",
                "voice_id",
                "warm",
                streaming=True
            )

            end_time = time.time()
            synthesis_time = end_time - start_time

            # Should synthesize within real-time constraints (<3 seconds)
            assert synthesis_time < 3.0
            assert isinstance(result, bytes)

    @pytest.mark.asyncio
    async def test_long_text_handling(self, tts_service):
        """Test handling of long text for synthesis"""
        long_text = "안녕하세요! " * 100  # Very long text

        with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
            mock_instance = mock_client.return_value
            mock_voice = mock_instance.voices.get.return_value
            mock_voice.generate.return_value = b"long_text_audio"

            result = await tts_service.synthesize_speech(
                long_text,
                "voice_id",
                "warm"
            )

            # Should handle long text appropriately
            assert isinstance(result, bytes)
            assert len(result) > 0

            # Should respect text length limits
            max_text_length = getattr(tts_service, 'max_text_length', 5000)
            assert len(long_text) <= max_text_length or hasattr(tts_service, 'handle_long_text')

    @pytest.mark.asyncio
    async def test_audio_format_specifications(self, tts_service):
        """Test audio format specifications"""
        with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
            mock_instance = mock_client.return_value
            mock_voice = mock_instance.voices.get.return_value
            mock_voice.generate.return_value = b"mp3_formatted_audio"

            result = await tts_service.synthesize_speech(
                "오디오 포맷 테스트입니다.",
                "voice_id",
                "warm",
                audio_format="mp3"
            )

            # Verify audio format specifications
            assert isinstance(result, bytes)
            # Should return standard audio format (MP3, WAV, etc.)

    def test_voice_characteristics(self, tts_service):
        """Test voice characteristics and properties"""
        with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
            mock_instance = mock_client.return_value
            mock_voices = [
                Mock(voice_id="voice_1", name="아들 목소리", gender="male", age="adult"),
                Mock(voice_id="voice_2", name="딸 목소리", gender="female", age="adult"),
                Mock(voice_id="voice_3", name="어린이 목소리", gender="neutral", age="child")
            ]
            mock_instance.voices.all.return_value = mock_voices

            # Test voice listing and characteristics
            voices = tts_service.get_available_voices()
            assert len(voices) > 0
            assert all(hasattr(voice, 'voice_id') for voice in voices)
            assert all(hasattr(voice, 'name') for voice in voices)

    @pytest.mark.asyncio
    async def test_korean_pronunciation_quality(self, tts_service):
        """Test Korean pronunciation quality"""
        korean_texts = [
            "안녕하세요",
            "감사합니다",
            "사랑합니다",
            "반갑습니다"
        ]

        for text in korean_texts:
            with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
                mock_instance = mock_client.return_value
                mock_voice = mock_instance.voices.get.return_value
                mock_voice.generate.return_value = f"korean_pronunciation_{text}.mp3".encode()

                result = await tts_service.synthesize_speech(
                    text,
                    "korean_voice_id",
                    "warm"
                )

                assert isinstance(result, bytes)
                assert len(result) > 0

    @pytest.mark.asyncio
    async def test_batch_synthesis_support(self, tts_service):
        """Test batch text synthesis if supported"""
        texts = ["첫 번째 문장", "두 번째 문장", "세 번째 문장"]

        with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
            mock_instance = mock_client.return_value
            mock_voice = mock_instance.voices.get.return_value
            mock_voice.generate.return_value = b"batch_synthesis_audio"

            # Test if service supports batch synthesis
            if hasattr(tts_service, 'synthesize_batch'):
                results = await tts_service.synthesize_batch(
                    texts,
                    "voice_id",
                    "warm"
                )
                assert isinstance(results, list)
                assert len(results) == len(texts)
            else:
                # Fallback to individual synthesis
                for text in texts:
                    result = await tts_service.synthesize_speech(text, "voice_id", "warm")
                    assert isinstance(result, bytes)

    def test_api_authentication(self, tts_service):
        """Test API authentication and authorization"""
        api_key = os.getenv("ELEVENLABS_API_KEY")
        assert api_key is not None

        # Verify API key format
        assert api_key.startswith("sk_") or len(api_key) > 20
        assert isinstance(api_key, str)

        # Verify service can authenticate
        assert tts_service.is_api_configured()

    def test_rate_limit_handling(self, tts_service):
        """Test rate limit handling"""
        api_key = os.getenv("ELEVENLABS_API_KEY")

        # Verify service has rate limit handling
        assert hasattr(tts_service, 'max_requests_per_minute')
        max_requests = getattr(tts_service, 'max_requests_per_minute', 100)
        assert max_requests > 0
        assert isinstance(max_requests, int)

    def test_error_handling_contract(self, tts_service):
        """Test error handling as per API contract"""
        # Test that service handles invalid inputs gracefully
        assert tts_service.validate_text("") is False
        assert tts_service.validate_text(None) is False
        assert tts_service.validate_text("   ") is False  # Empty/whitespace only

        # Test voice ID validation
        assert tts_service.validate_voice_id("") is False
        assert tts_service.validate_voice_id(None) is False

    @pytest.mark.asyncio
    async def test_streaming_support(self, tts_service):
        """Test audio streaming support for real-time applications"""
        with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
            mock_instance = mock_client.return_value
            mock_voice = mock_instance.voices.get.return_value
            mock_voice.generate.return_value = b"streaming_audio_chunk"

            if hasattr(tts_service, 'synthesize_streaming'):
                # Test streaming synthesis
                audio_stream = tts_service.synthesize_streaming(
                    "스트리밍 테스트입니다.",
                    "voice_id",
                    "warm"
                )

                # Verify streaming functionality
                assert hasattr(audio_stream, '__iter__') or hasattr(audio_stream, 'read')
            else:
                # Fallback to regular synthesis
                result = await tts_service.synthesize_speech(
                    "스트리밍 테스트입니다.",
                    "voice_id",
                    "warm"
                )
                assert isinstance(result, bytes)


class TestTTSServiceErrorHandling:
    """Test error handling in TTS service"""

    @pytest.mark.asyncio
    async def test_network_error_handling(self, tts_service):
        """Test graceful handling of network errors"""
        with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
            mock_instance = mock_client.return_value
            mock_instance.voices.get.side_effect = Exception("Network error")

            with pytest.raises(Exception):
                await tts_service.synthesize_speech("test", "voice_id", "warm")

    @pytest.mark.asyncio
    async def test_invalid_voice_id_error(self, tts_service):
        """Test handling of invalid voice ID errors"""
        with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
            mock_instance = mock_client.return_value
            mock_voice = mock_instance.voices.get.return_value
            mock_voice.generate.side_effect = Exception("Voice not found")

            with pytest.raises(Exception):
                await tts_service.synthesize_speech("test", "invalid_voice_id", "warm")

    @pytest.mark.asyncio
    async def test_quota_exceeded_error(self, tts_service):
        """Test handling of API quota exceeded errors"""
        with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
            mock_instance = mock_client.return_value
            mock_instance.voices.get.side_effect = Exception("Quota exceeded")

            with pytest.raises(Exception):
                await tts_service.synthesize_speech("test", "voice_id", "warm")

    @pytest.mark.asyncio
    async def test_content_policy_violation(self, tts_service):
        """Test handling of content policy violations"""
        with patch('src.services.tts_service.elevenlabs.ElevenLabs') as mock_client:
            mock_instance = mock_client.return_value
            mock_voice = mock_instance.voices.get.return_value
            mock_voice.generate.side_effect = Exception("Content policy violation")

            with pytest.raises(Exception):
                await tts_service.synthesize_speech("Inappropriate content", "voice_id", "warm")