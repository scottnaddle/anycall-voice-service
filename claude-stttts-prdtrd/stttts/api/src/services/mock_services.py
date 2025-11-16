"""
Mock Services for Development and Testing

Provides mock implementations of external AI services to enable
testing without requiring actual API keys or internet connectivity.
"""

import os
import uuid
import asyncio
import logging
import random
import io
import wave
import numpy as np
from datetime import datetime, timezone
from typing import Dict, Optional, List, Any
from dataclasses import dataclass

from src.config import config
from src.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class MockSTTResult:
    """Mock Speech-to-Text result"""
    text: str
    confidence: float
    language_code: str = "ko-KR"
    alternatives: List[Dict[str, Any]] = None
    words: List[Dict[str, Any]] = None

    def __post_init__(self):
        if self.alternatives is None:
            self.alternatives = []
        if self.words is None:
            self.words = []


@dataclass
class MockLLMResult:
    """Mock LLM result"""
    text: str
    confidence: float = 0.9
    model: str = "mock-gemini-pro"
    response_time_ms: float = 500.0


@dataclass
class MockTTSResult:
    """Mock Text-to-Speech result"""
    audio_data: bytes
    format: str = "mp3"
    sample_rate: int = 22050
    duration_ms: float = 0.0


class MockSTTService:
    """Mock Speech-to-Text service for development"""

    def __init__(self):
        self.sample_responses_ko = [
            "안녕하세요 오늘 기분은 어떠세요",
            "오늘 날씨가 정말 좋네요",
            "건강은 어떠신가요",
            "도와드릴까요 무엇을 도와드릴까요",
            "가족분들은 잘 지내세요",
            "약은 챙겨 드시고 있어요",
            "병원에 가야 할 때가 되었나요",
            "무엇이든 물어보세요",
            "저는 AI 음성 비서입니다",
            "편안하게 이야기해주세요"
        ]

        self.sample_responses_en = [
            "Hello how are you today",
            "The weather is really nice today",
            "How is your health",
            "Can I help you with something",
            "How is your family doing",
            "Are you taking your medication",
            "Is it time to go to the hospital",
            "Feel free to ask me anything",
            "I am an AI voice assistant",
            "Please speak comfortably"
        ]

    async def transcribe_audio(
        self,
        audio_data: bytes,
        language_code: str = "ko-KR",
        **kwargs
    ) -> MockSTTResult:
        """Mock audio transcription"""
        # Simulate processing time
        await asyncio.sleep(random.uniform(0.5, 2.0))

        # Select appropriate response based on language
        if language_code.startswith("ko"):
            text = random.choice(self.sample_responses_ko)
        else:
            text = random.choice(self.sample_responses_en)

        # Calculate confidence (higher for Korean)
        confidence = random.uniform(0.85, 0.98) if language_code.startswith("ko") else random.uniform(0.75, 0.95)

        # Generate mock alternatives
        alternatives = []
        for i in range(random.randint(1, 3)):
            alt_text = text + f" (대안 {i+1})"
            alternatives.append({
                "transcript": alt_text,
                "confidence": confidence - (i * 0.1)
            })

        # Generate mock word timing
        words = []
        word_list = text.split()
        for i, word in enumerate(word_list):
            words.append({
                "word": word,
                "start_time": i * 0.5,
                "end_time": (i + 1) * 0.5,
                "confidence": random.uniform(0.8, 1.0)
            })

        logger.info(f"Mock STT transcription: '{text}' (confidence: {confidence:.2f})")

        return MockSTTResult(
            text=text,
            confidence=confidence,
            language_code=language_code,
            alternatives=alternatives,
            words=words
        )

    async def health_check(self) -> bool:
        """Mock health check"""
        return True


class MockLLMService:
    """Mock LLM service for development"""

    def __init__(self):
        self.responses_ko = {
            "greeting": [
                "안녕하세요! 만나서 반갑습니다. 오늘 좋은 하루 보내고 계신가요?",
                "반갑습니다! 무엇을 도와드릴까요?",
                "안녕하세요! 편안하게 이야기해주세요."
            ],
            "health": [
                "건강이 가장 중요하죠. 무슨 걱정이 있으신가요?",
                "편안하게 계세요. 제가 함께 있어드릴게요.",
                "건강에 대해 이야기해주세요. 들어드릴게요."
            ],
            "family": [
                "가족분들은 소중하죠. 자주 연락드리는 것이 좋아요.",
                "가족에 대해 더 이야기해주세요. 좋은 이야기가 되었으면 좋겠네요.",
                "가족과의 시간이 행복을 가져다주죠."
            ],
            "emergency": [
                "도움이 필요하신가요? 지금 바로 도와드릴게요.",
                "괜찮으세요? 무슨 일이 있나요?",
                "안전한 곳에 계시고 제가 도와드릴게요."
            ],
            "general": [
                "계속 이야기해주세요. 잘 듣고 있어요.",
                "그렇군요. 더 자세히 설명해주시겠어요?",
                "알겠습니다. 편안하게 이야기해주세요."
            ]
        }

        self.responses_en = {
            "greeting": [
                "Hello! Nice to meet you. Are you having a good day?",
                "Nice to meet you! How can I help you?",
                "Hello! Please speak comfortably."
            ],
            "health": [
                "Health is most important. What worries do you have?",
                "Please be comfortable. I'm here with you.",
                "Tell me about your health. I'll listen."
            ],
            "family": [
                "Family is precious. It's good to contact them often.",
                "Tell me more about your family. I hope it becomes a good story.",
                "Time with family brings happiness."
            ],
            "emergency": [
                "Do you need help? I'll help you right now.",
                "Are you okay? What happened?",
                "Stay in a safe place and I'll help you."
            ],
            "general": [
                "Please continue talking. I'm listening carefully.",
                "I see. Could you explain in more detail?",
                "I understand. Please speak comfortably."
            ]
        }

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
    ) -> MockLLMResult:
        """Mock LLM response generation"""
        # Simulate processing time
        await asyncio.sleep(random.uniform(0.3, 1.5))

        # Determine response category based on message content
        message_lower = user_message.lower()

        if is_emergency or any(keyword in message_lower for keyword in ["도와", "위급", "119", "help", "emergency"]):
            category = "emergency"
        elif any(keyword in message_lower for keyword in ["안녕", "hello", "hi"]):
            category = "greeting"
        elif any(keyword in message_lower for keyword in ["건강", "health", "병원", "hospital"]):
            category = "health"
        elif any(keyword in message_lower for keyword in ["가족", "family", "자녀", "children"]):
            category = "family"
        else:
            category = "general"

        # Select appropriate response set
        if language.startswith("ko"):
            responses = self.responses_ko[category]
        else:
            responses = self.responses_en[category]

        # Choose response
        base_response = random.choice(responses)

        # Adjust response length
        if response_length == "short":
            response = base_response.split('.')[0] + '.'
        elif response_length == "long":
            response = base_response + " 더 필요한 것이 있으신가요?"
        else:
            response = base_response

        # Apply emotional tone
        if emotional_tone == "warm":
            prefix = "다정한 목소리로: "
        elif emotional_tone == "gentle":
            prefix = "부드러운 목소리로: "
        elif emotional_tone == "cheerful":
            prefix = "밝은 목소리로: "
        else:
            prefix = ""

        final_response = prefix + response

        # Calculate confidence
        confidence = random.uniform(0.85, 0.98)

        logger.info(f"Mock LLM response: '{final_response}' (tone: {emotional_tone}, confidence: {confidence:.2f})")

        return MockLLMResult(
            text=final_response,
            confidence=confidence,
            model="mock-gemini-pro",
            response_time_ms=random.uniform(400.0, 800.0)
        )

    async def health_check(self) -> bool:
        """Mock health check"""
        return True


class MockTTSService:
    """Mock Text-to-Speech service for development"""

    def __init__(self):
        self.sample_audio_data = self._generate_mock_audio()

    def _generate_mock_audio(self) -> bytes:
        """Generate mock audio data"""
        # Create a simple sine wave audio file
        sample_rate = 22050
        duration = 2.0  # 2 seconds
        frequency = 440  # A4 note

        # Generate sine wave
        t = np.linspace(0, duration, int(sample_rate * duration), False)
        wave_data = np.sin(frequency * 2 * np.pi * t)

        # Convert to 16-bit PCM
        wave_data = (wave_data * 32767).astype(np.int16)

        # Create WAV file in memory
        buffer = io.BytesIO()
        with wave.open(buffer, 'wb') as wav_file:
            wav_file.setnchannels(1)  # Mono
            wav_file.setsampwidth(2)  # 16-bit
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(wave_data.tobytes())

        buffer.seek(0)
        return buffer.read()

    async def synthesize_speech(
        self,
        text: str,
        voice_id: str = "default",
        emotional_tone: str = "warm",
        voice_settings: Optional[Dict[str, Any]] = None,
        audio_format: str = "mp3"
    ) -> MockTTSResult:
        """Mock speech synthesis"""
        # Simulate processing time
        await asyncio.sleep(random.uniform(0.8, 2.5))

        # Calculate duration based on text length
        word_count = len(text.split())
        duration_ms = (word_count * 0.6) * 1000  # 600ms per word

        # Get audio format
        if audio_format == "wav":
            audio_data = self.sample_audio_data
        else:
            # For other formats, just return the WAV data (in real implementation would convert)
            audio_data = self.sample_audio_data

        logger.info(f"Mock TTS synthesis: '{text[:30]}...' (duration: {duration_ms:.0f}ms, format: {audio_format})")

        return MockTTSResult(
            audio_data=audio_data,
            format=audio_format,
            sample_rate=22050,
            duration_ms=duration_ms
        )

    async def health_check(self) -> bool:
        """Mock health check"""
        return True


class MockFirebaseService:
    """Mock Firebase service for development"""

    def __init__(self):
        self.users = {}
        self.sessions = {}
        self.voice_profiles = {}
        self.memory_items = {}

    async def create_user(self, user_data: Dict[str, Any]) -> str:
        """Mock user creation"""
        user_id = user_data.get("user_id", str(uuid.uuid4()))
        self.users[user_id] = user_data
        logger.info(f"Mock Firebase: Created user {user_id}")
        return user_id

    async def get_user(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Mock user retrieval"""
        return self.users.get(user_id)

    async def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Mock user retrieval by email"""
        for user_data in self.users.values():
            if user_data.get("email") == email:
                return user_data
        return None

    async def update_user(self, user_id: str, user_data: Dict[str, Any]) -> bool:
        """Mock user update"""
        if user_id in self.users:
            self.users[user_id].update(user_data)
            logger.info(f"Mock Firebase: Updated user {user_id}")
            return True
        return False

    async def delete_user(self, user_id: str) -> bool:
        """Mock user deletion"""
        if user_id in self.users:
            del self.users[user_id]
            logger.info(f"Mock Firebase: Deleted user {user_id}")
            return True
        return False

    async def create_conversation_session(self, session_data: Dict[str, Any]) -> str:
        """Mock session creation"""
        session_id = session_data.get("session_id", str(uuid.uuid4()))
        self.sessions[session_id] = session_data
        logger.info(f"Mock Firebase: Created session {session_id}")
        return session_id

    async def get_conversation_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Mock session retrieval"""
        return self.sessions.get(session_id)

    async def update_conversation_session(self, session_id: str, session_data: Dict[str, Any]) -> bool:
        """Mock session update"""
        if session_id in self.sessions:
            self.sessions[session_id].update(session_data)
            logger.info(f"Mock Firebase: Updated session {session_id}")
            return True
        return False

    async def delete_conversation_session(self, session_id: str) -> bool:
        """Mock session deletion"""
        if session_id in self.sessions:
            del self.sessions[session_id]
            logger.info(f"Mock Firebase: Deleted session {session_id}")
            return True
        return False

    async def create_voice_profile(self, profile_data: Dict[str, Any]) -> str:
        """Mock voice profile creation"""
        profile_id = profile_data.get("profile_id", str(uuid.uuid4()))
        self.voice_profiles[profile_id] = profile_data
        logger.info(f"Mock Firebase: Created voice profile {profile_id}")
        return profile_id

    async def get_voice_profile(self, profile_id: str) -> Optional[Dict[str, Any]]:
        """Mock voice profile retrieval"""
        return self.voice_profiles.get(profile_id)

    async def health_check(self) -> bool:
        """Mock health check"""
        return True


# Mock service instances
mock_stt_service = MockSTTService()
mock_llm_service = MockLLMService()
mock_tts_service = MockTTSService()
mock_firebase_service = MockFirebaseService()


def get_mock_service(service_name: str):
    """Get mock service instance"""
    services = {
        "stt": mock_stt_service,
        "llm": mock_llm_service,
        "tts": mock_tts_service,
        "firebase": mock_firebase_service
    }
    return services.get(service_name)


def is_mock_mode_enabled() -> bool:
    """Check if mock mode is enabled"""
    logger.info(f"Mock mode check: USE_MOCK_SERVICES={config.USE_MOCK_SERVICES}")
    return config.USE_MOCK_SERVICES