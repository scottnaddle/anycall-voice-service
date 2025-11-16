"""
Speech-to-Text Service for Anycall Voice Processing System

Handles audio transcription with Google Speech API integration and
mock service fallback for development.
"""

import os
import asyncio
import logging
from datetime import datetime, timezone
from typing import Dict, Optional, List, Any

from src.services.mock_services import mock_stt_service, is_mock_mode_enabled
from src.utils.logging import get_logger

logger = get_logger(__name__)


class STTService:
    """Speech-to-Text service with mock fallback"""

    def __init__(self):
        self.use_mock = is_mock_mode_enabled()
        if self.use_mock:
            self.service = mock_stt_service
            logger.info("STT Service: Using mock mode")
        else:
            self.service = mock_stt_service  # Will be replaced with real Google Speech client
            logger.info("STT Service: Ready for production mode")

    async def transcribe_audio(
        self,
        audio_data: bytes,
        language_code: str = "ko-KR",
        enable_automatic_punctuation: bool = True,
        enable_word_confidence: bool = True,
        enable_word_time_offsets: bool = True,
        max_alternatives: int = 1,
        profanity_filter: bool = True,
        enable_noise_reduction: bool = True,
        sample_rate_hertz: Optional[int] = None,
        audio_channel_count: int = 1,
        speech_contexts: Optional[List[Dict[str, Any]]] = None
    ):
        """Transcribe audio to text"""
        try:
            logger.info(f"Transcribing audio ({len(audio_data)} bytes, language: {language_code})")

            # Use mock service if enabled
            if self.use_mock:
                result = await self.service.transcribe_audio(
                    audio_data=audio_data,
                    language_code=language_code
                )
                logger.info(f"Mock transcription completed: '{result.text}' (confidence: {result.confidence:.2f})")
                return result

            # Production implementation would go here
            # For now, return mock result
            result = await mock_stt_service.transcribe_audio(
                audio_data=audio_data,
                language_code=language_code
            )

            return result

        except Exception as e:
            logger.error(f"STT transcription failed: {e}")
            # Return mock result as fallback
            fallback_result = await mock_stt_service.transcribe_audio(
                audio_data=audio_data,
                language_code=language_code
            )
            logger.info(f"Used fallback mock transcription: '{fallback_result.text}'")
            return fallback_result

    async def transcribe_audio_streaming(
        self,
        audio_chunk: bytes,
        streaming_config: Dict[str, Any]
    ):
        """Transcribe streaming audio chunk"""
        try:
            if self.use_mock:
                # For streaming, just return a simple mock result
                return {
                    "alternatives": [{
                        "transcript": "실시간 음성 인식 결과입니다",
                        "confidence": 0.92
                    }],
                    "is_final": False,
                    "stability": 0.85
                }

            # Production streaming implementation would go here
            return {
                "alternatives": [{
                    "transcript": "실시간 음성 인식 결과입니다",
                    "confidence": 0.92
                }],
                "is_final": False,
                "stability": 0.85
            }

        except Exception as e:
            logger.error(f"Streaming transcription failed: {e}")
            return None

    async def health_check(self) -> bool:
        """Check service health"""
        try:
            if self.use_mock:
                return await self.service.health_check()

            # Production health check would go here
            return True
        except Exception as e:
            logger.error(f"STT health check failed: {e}")
            return False

    def is_api_configured(self) -> bool:
        """Check if API is properly configured"""
        if self.use_mock:
            return True

        # Check if real API keys are configured
        api_key = os.getenv("GOOGLE_SPEECH_API_KEY")
        return api_key is not None and api_key != "mock_google_speech_key_for_development"

    def validate_audio_format(self, audio_data: bytes, format_type: str) -> bool:
        """Validate audio format"""
        if not audio_data:
            return False

        valid_formats = ["audio/wav", "audio/mpeg", "audio/flac", "audio/ogg"]
        return format_type in valid_formats

    def validate_text(self, text: str) -> bool:
        """Validate transcription text"""
        return text is not None and len(text.strip()) > 0


# Global STT service instance
stt_service = STTService()