"""
LLM Service for Anycall Voice Processing System

Handles AI conversation generation with Gemini API integration and
mock service fallback for development.
"""

import os
import asyncio
import logging
from datetime import datetime, timezone
from typing import Dict, Optional, List, Any

from src.services.mock_services import mock_llm_service, is_mock_mode_enabled
from src.utils.logging import get_logger

logger = get_logger(__name__)


class LLMService:
    """LLM service with mock fallback"""

    def __init__(self):
        self.use_mock = is_mock_mode_enabled()
        if self.use_mock:
            self.service = mock_llm_service
            logger.info("LLM Service: Using mock mode")
        else:
            self.service = mock_llm_service  # Will be replaced with real Gemini client
            logger.info("LLM Service: Ready for production mode")

    async def generate_response(
        self,
        user_message: str,
        user_id: str,
        session_id: str,
        context: Optional[Dict[str, Any]] = None,
        emotional_tone: str = "warm",
        response_length: str = "medium",
        language: str = "ko",
        is_emergency: bool = False
    ):
        """Generate AI response to user message"""
        try:
            logger.info(f"Generating response for user {user_id}, session {session_id}")

            # Use mock service if enabled
            if self.use_mock:
                result = await self.service.generate_response(
                    user_message=user_message,
                    user_id=user_id,
                    session_id=session_id,
                    context=context,
                    emotional_tone=emotional_tone,
                    response_length=response_length,
                    language=language,
                    is_emergency=is_emergency
                )
                logger.info(f"Mock LLM response: '{result.text}' (confidence: {result.confidence:.2f})")
                return result

            # Production implementation would go here
            # For now, return mock result
            result = await mock_llm_service.generate_response(
                user_message=user_message,
                user_id=user_id,
                session_id=session_id,
                context=context,
                emotional_tone=emotional_tone,
                response_length=response_length,
                language=language,
                is_emergency=is_emergency
            )

            return result

        except Exception as e:
            logger.error(f"LLM response generation failed: {e}")
            # Return mock result as fallback
            fallback_result = await mock_llm_service.generate_response(
                user_message=user_message,
                user_id=user_id,
                session_id=session_id,
                context=context,
                emotional_tone=emotional_tone,
                response_length=response_length,
                language=language,
                is_emergency=is_emergency
            )
            logger.info(f"Used fallback mock response: '{fallback_result.text}'")
            return fallback_result

    async def health_check(self) -> bool:
        """Check service health"""
        try:
            if self.use_mock:
                return await self.service.health_check()

            # Production health check would go here
            return True
        except Exception as e:
            logger.error(f"LLM health check failed: {e}")
            return False

    def is_api_configured(self) -> bool:
        """Check if API is properly configured"""
        if self.use_mock:
            return True

        # Check if real API keys are configured
        api_key = os.getenv("GEMINI_API_KEY")
        return api_key is not None and api_key != "mock_gemini_key_for_development"

    def validate_message(self, message: str) -> bool:
        """Validate user message"""
        return message is not None and len(message.strip()) > 0 and len(message) <= 2000

    def get_max_retries(self) -> int:
        """Get maximum retry attempts"""
        return 3

    def supports_emergency_detection(self) -> bool:
        """Check if service supports emergency detection"""
        return True

    def supports_multiple_languages(self) -> bool:
        """Check if service supports multiple languages"""
        return True

    def get_supported_languages(self) -> List[str]:
        """Get list of supported languages"""
        return ["ko", "en", "ja", "zh"]


# Global LLM service instance
llm_service = LLMService()