"""
Conversation Session model for Anycall Voice Processing System

Manages conversation context, message history, and session state
for AI voice conversations with memory and continuity features.
"""

import os
import uuid
import json
from datetime import datetime, timezone, timedelta
from typing import Dict, Optional, List, Any, Union
from pydantic import BaseModel, Field, validator
from enum import Enum
from src.services.firebase_service import firebase_service
from src.middleware.encryption import encrypt_sensitive_data, decrypt_sensitive_data


class ConversationStatus(str, Enum):
    """Conversation session status"""
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    TERMINATED = "terminated"
    ERROR = "error"


class MessageRole(str, Enum):
    """Message role in conversation"""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class EmotionalState(str, Enum):
    """Detected emotional state"""
    NEUTRAL = "neutral"
    HAPPY = "happy"
    SAD = "sad"
    ANXIOUS = "anxious"
    ANGRY = "angry"
    CONFUSED = "confused"
    EXCITED = "excited"
    CALM = "calm"


class ConversationMessage(BaseModel):
    """Individual message in conversation"""
    message_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    role: MessageRole
    content: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    audio_duration: Optional[float] = None  # seconds
    confidence_score: Optional[float] = Field(None, ge=0.0, le=1.0)
    emotional_tone: Optional[EmotionalState] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage"""
        return {
            "message_id": self.message_id,
            "role": self.role.value,
            "content": encrypt_sensitive_data(self.content),
            "timestamp": self.timestamp.isoformat(),
            "audio_duration": self.audio_duration,
            "confidence_score": self.confidence_score,
            "emotional_tone": self.emotional_tone.value if self.emotional_tone else None,
            "metadata": self.metadata
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ConversationMessage':
        """Create from dictionary"""
        decrypted_data = data.copy()
        if data.get("content"):
            decrypted_data["content"] = decrypt_sensitive_data(data["content"])

        if data.get("timestamp"):
            decrypted_data["timestamp"] = datetime.fromisoformat(data["timestamp"].replace('Z', '+00:00'))

        if data.get("emotional_tone"):
            decrypted_data["emotional_tone"] = EmotionalState(data["emotional_tone"])

        if data.get("role"):
            decrypted_data["role"] = MessageRole(data["role"])

        return cls(**decrypted_data)


class ConversationContext(BaseModel):
    """Conversation context and memory"""
    session_id: str
    user_id: str

    # Context information
    topic_summary: Optional[str] = None
    emotional_context: Optional[EmotionalState] = None
    user_preferences: Dict[str, Any] = Field(default_factory=dict)
    conversation_goals: List[str] = Field(default_factory=list)

    # Memory items
    important_information: List[str] = Field(default_factory=list)
    user_mentions: List[str] = Field(default_factory=list)
    questions_asked: List[str] = Field(default_factory=list)
    follow_up_needed: List[str] = Field(default_factory=list)

    # Behavioral patterns
    speaking_patterns: Dict[str, Any] = Field(default_factory=dict)
    response_preferences: Dict[str, Any] = Field(default_factory=dict)
    interaction_style: Dict[str, Any] = Field(default_factory=dict)

    # Context metadata
    last_updated: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    context_strength: float = Field(default=1.0, ge=0.0, le=1.0)
    session_count: int = 0

    def update_context(self, message: ConversationMessage):
        """Update context based on new message"""
        self.last_updated = datetime.now(timezone.utc)

        # Decay context strength over time
        self.context_strength *= 0.95

        # Extract important information
        if message.role == MessageRole.USER:
            content = message.content.lower()

            # Detect important information (names, dates, locations, etc.)
            if any(keyword in content for keyword in ["이름은", "사는 곳은", "생일은", "전화번호"]):
                self.important_information.append(message.content)

            # Track user mentions
            self.user_mentions.extend([word for word in message.content.split()
                                     if len(word) > 2 and word.isalpha()])

            # Track questions
            if any(ending in content for ending in ["?", "요?", "나요?", "까요?"]):
                self.questions_asked.append(message.content)

            # Detect need for follow-up
            if any(keyword in content for keyword in ["나중에", "다음에", "궁금해"]):
                self.follow_up_needed.append(message.content)

    def add_goal(self, goal: str):
        """Add conversation goal"""
        if goal not in self.conversation_goals:
            self.conversation_goals.append(goal)

    def remove_goal(self, goal: str):
        """Remove conversation goal"""
        if goal in self.conversation_goals:
            self.conversation_goals.remove(goal)

    def get_context_summary(self) -> str:
        """Get context summary for LLM"""
        summary_parts = []

        if self.topic_summary:
            summary_parts.append(f"주제: {self.topic_summary}")

        if self.emotional_context:
            summary_parts.append(f"감정 상태: {self.emotional_context.value}")

        if self.important_information:
            summary_parts.append(f"중요 정보: {', '.join(self.important_information[-3:])}")

        if self.conversation_goals:
            summary_parts.append(f"대화 목표: {', '.join(self.conversation_goals)}")

        return " | ".join(summary_parts) if summary_parts else "새로운 대화"


class ConversationSession(BaseModel):
    """Complete conversation session management"""

    # Session identification
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    voice_profile_id: Optional[str] = None
    device_id: Optional[str] = None

    # Session metadata
    status: ConversationStatus = ConversationStatus.ACTIVE
    start_time: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    end_time: Optional[datetime] = None
    last_activity: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    duration_seconds: float = 0.0

    # Conversation content
    messages: List[ConversationMessage] = Field(default_factory=list)
    context: Optional[ConversationContext] = None

    # Session settings
    language: str = "ko"
    emotional_tone: str = "warm"
    conversation_mode: str = "natural"  # natural, structured, emergency

    # Analytics
    total_user_messages: int = 0
    total_assistant_messages: int = 0
    total_audio_duration: float = 0.0
    average_response_time: float = 0.0
    satisfaction_score: Optional[int] = Field(None, ge=1, le=5)

    # Quality metrics
    transcription_accuracy: float = 0.0
    voice_quality_score: float = 0.0
    context_relevance_score: float = 0.0
    emergency_detected: bool = False
    emergency_alerts_sent: int = 0

    # Session metadata
    metadata: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }

    @validator('language')
    def validate_language(cls, v):
        """Validate language code"""
        valid_languages = ["ko", "en", "ja", "zh"]
        if v not in valid_languages:
            raise ValueError(f"Language must be one of {valid_languages}")
        return v

    @validator('conversation_mode')
    def validate_conversation_mode(cls, v):
        """Validate conversation mode"""
        valid_modes = ["natural", "structured", "emergency"]
        if v not in valid_modes:
            raise ValueError(f"Conversation mode must be one of {valid_modes}")
        return v

    def add_message(self, role: MessageRole, content: str, **kwargs) -> ConversationMessage:
        """Add message to conversation"""
        message = ConversationMessage(
            role=role,
            content=content,
            **kwargs
        )

        self.messages.append(message)
        self.last_activity = datetime.now(timezone.utc)

        # Update statistics
        if role == MessageRole.USER:
            self.total_user_messages += 1
        elif role == MessageRole.ASSISTANT:
            self.total_assistant_messages += 1

        # Update context
        if self.context:
            self.context.update_context(message)

        # Update duration
        self.update_duration()

        return message

    def get_recent_messages(self, count: int = 10) -> List[ConversationMessage]:
        """Get recent messages"""
        return self.messages[-count:] if self.messages else []

    def get_messages_by_role(self, role: MessageRole) -> List[ConversationMessage]:
        """Get messages by role"""
        return [msg for msg in self.messages if msg.role == role]

    def get_conversation_summary(self) -> str:
        """Get conversation summary"""
        if not self.messages:
            return "대화 시작 전"

        user_messages = self.get_messages_by_role(MessageRole.USER)
        if user_messages:
            last_user_msg = user_messages[-1].content
            return last_user_msg[:100] + "..." if len(last_user_msg) > 100 else last_user_msg

        return "진행 중인 대화"

    def update_duration(self):
        """Update session duration"""
        end_time = self.end_time or datetime.now(timezone.utc)
        self.duration_seconds = (end_time - self.start_time).total_seconds()

    def pause_session(self):
        """Pause the conversation session"""
        self.status = ConversationStatus.PAUSED
        self.last_activity = datetime.now(timezone.utc)

    def resume_session(self):
        """Resume the conversation session"""
        if self.status == ConversationStatus.PAUSED:
            self.status = ConversationStatus.ACTIVE
            self.last_activity = datetime.now(timezone.utc)

    def complete_session(self, satisfaction_score: Optional[int] = None):
        """Complete the conversation session"""
        self.status = ConversationStatus.COMPLETED
        self.end_time = datetime.now(timezone.utc)
        self.last_activity = self.end_time
        self.update_duration()

        if satisfaction_score:
            self.satisfaction_score = satisfaction_score

    def terminate_session(self, reason: str = "User initiated"):
        """Terminate the conversation session"""
        self.status = ConversationStatus.TERMINATED
        self.end_time = datetime.now(timezone.utc)
        self.last_activity = self.end_time
        self.update_duration()
        self.metadata["termination_reason"] = reason

    def set_emergency_detected(self, detected: bool = True):
        """Set emergency detection status"""
        self.emergency_detected = detected
        self.metadata["emergency_detected_at"] = datetime.now(timezone.utc).isoformat()

    def increment_emergency_alerts(self):
        """Increment emergency alerts counter"""
        self.emergency_alerts_sent += 1

    def update_quality_metrics(self, **kwargs):
        """Update quality metrics"""
        for metric, value in kwargs.items():
            if hasattr(self, metric):
                setattr(self, metric, value)

    def calculate_engagement_score(self) -> float:
        """Calculate user engagement score"""
        if not self.messages or self.duration_seconds == 0:
            return 0.0

        # Factors: message frequency, session length, response variety
        message_frequency = len(self.messages) / max(self.duration_seconds / 60, 1)  # messages per minute
        length_score = min(self.duration_seconds / 300, 1.0)  # favor longer conversations (5 min ideal)

        # Calculate engagement score
        engagement = (message_frequency * 0.4 + length_score * 0.6)
        return min(engagement, 1.0)

    def is_session_timeout(self, timeout_minutes: int = 30) -> bool:
        """Check if session has timed out"""
        timeout_threshold = datetime.now(timezone.utc) - timedelta(minutes=timeout_minutes)
        return self.last_activity < timeout_threshold and self.status == ConversationStatus.ACTIVE

    def initialize_context(self):
        """Initialize conversation context"""
        if not self.context:
            self.context = ConversationContext(
                session_id=self.session_id,
                user_id=self.user_id,
                session_count=1
            )
        else:
            self.context.session_count += 1

    def to_firebase_dict(self) -> Dict[str, Any]:
        """Convert to Firebase-compatible dictionary"""
        return {
            "session_id": self.session_id,
            "user_id": self.user_id,
            "voice_profile_id": self.voice_profile_id,
            "device_id": self.device_id,
            "status": self.status.value,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "last_activity": self.last_activity.isoformat(),
            "duration_seconds": self.duration_seconds,
            "messages": [msg.to_dict() for msg in self.messages],
            "context": self.context.dict() if self.context else None,
            "language": self.language,
            "emotional_tone": self.emotional_tone,
            "conversation_mode": self.conversation_mode,
            "total_user_messages": self.total_user_messages,
            "total_assistant_messages": self.total_assistant_messages,
            "total_audio_duration": self.total_audio_duration,
            "average_response_time": self.average_response_time,
            "satisfaction_score": self.satisfaction_score,
            "transcription_accuracy": self.transcription_accuracy,
            "voice_quality_score": self.voice_quality_score,
            "context_relevance_score": self.context_relevance_score,
            "emergency_detected": self.emergency_detected,
            "emergency_alerts_sent": self.emergency_alerts_sent,
            "metadata": self.metadata
        }

    @classmethod
    def from_firebase_dict(cls, data: Dict[str, Any]) -> 'ConversationSession':
        """Create ConversationSession from Firebase dictionary"""
        decrypted_data = data.copy()

        # Convert messages
        if "messages" in data:
            decrypted_data["messages"] = [
                ConversationMessage.from_dict(msg_data) for msg_data in data["messages"]
            ]

        # Convert context
        if "context" in data and data["context"]:
            decrypted_data["context"] = ConversationContext(**data["context"])

        # Convert enum values
        if "status" in data:
            decrypted_data["status"] = ConversationStatus(data["status"])

        # Convert datetime strings
        for field in ["start_time", "end_time", "last_activity"]:
            if data.get(field):
                decrypted_data[field] = datetime.fromisoformat(data[field].replace('Z', '+00:00'))

        return cls(**decrypted_data)

    async def save_to_firebase(self) -> bool:
        """Save conversation session to Firebase"""
        try:
            await firebase_service.create_conversation_session(self.to_firebase_dict())
            return True
        except Exception as e:
            print(f"Error saving conversation session to Firebase: {e}")
            return False

    @classmethod
    async def get_by_id(cls, session_id: str) -> Optional['ConversationSession']:
        """Get conversation session by ID"""
        try:
            session_data = await firebase_service.get_conversation_session(session_id)
            if session_data:
                return cls.from_firebase_dict(session_data)
            return None
        except Exception as e:
            print(f"Error getting conversation session: {e}")
            return None

    @classmethod
    async def get_user_sessions(cls, user_id: str, limit: int = 50) -> List['ConversationSession']:
        """Get user's conversation sessions"""
        try:
            sessions_data = await firebase_service.get_user_conversation_sessions(user_id, limit)
            return [cls.from_firebase_dict(data) for data in sessions_data]
        except Exception as e:
            print(f"Error getting user conversation sessions: {e}")
            return []

    @classmethod
    async def get_active_sessions(cls, user_id: str) -> List['ConversationSession']:
        """Get user's active conversation sessions"""
        try:
            sessions_data = await firebase_service.get_active_conversation_sessions(user_id)
            return [cls.from_firebase_dict(data) for data in sessions_data]
        except Exception as e:
            print(f"Error getting active conversation sessions: {e}")
            return []

    async def update_in_firebase(self) -> bool:
        """Update conversation session in Firebase"""
        try:
            await firebase_service.update_conversation_session(self.session_id, self.to_firebase_dict())
            return True
        except Exception as e:
            print(f"Error updating conversation session: {e}")
            return False

    async def delete_from_firebase(self) -> bool:
        """Delete conversation session from Firebase"""
        try:
            await firebase_service.delete_conversation_session(self.session_id)
            return True
        except Exception as e:
            print(f"Error deleting conversation session: {e}")
            return False

    def __str__(self) -> str:
        """String representation"""
        return f"ConversationSession(id='{self.session_id[:8]}...', status='{self.status.value}', duration={self.duration_seconds:.1f}s)"

    def __repr__(self) -> str:
        """Detailed string representation"""
        return f"ConversationSession(id='{self.session_id}', user_id='{self.user_id}', status='{self.status.value}', messages={len(self.messages)})"