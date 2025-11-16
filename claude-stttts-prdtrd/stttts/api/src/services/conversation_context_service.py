"""
Conversation Context Management Service for Anycall Voice Processing System

Manages conversation context, memory, and continuity across sessions
with intelligent context preservation and senior-friendly features.
"""

import os
import uuid
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, Optional, List, Any, Union, Tuple
from dataclasses import dataclass, field
from enum import Enum
import asyncio
from collections import defaultdict

from src.models.conversation_session import (
    ConversationSession, ConversationMessage, MessageRole,
    EmotionalState, ConversationContext
)
from src.models.user import User
from src.services.firebase_service import firebase_service
from src.utils.logging import get_logger

logger = get_logger(__name__)


class ContextImportance(str, Enum):
    """Importance levels for context items"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class MemoryType(str, Enum):
    """Types of memory items"""
    PERSONAL_INFO = "personal_info"
    PREFERENCE = "preference"
    HEALTH_INFO = "health_info"
    RELATIONSHIP = "relationship"
    ROUTINE = "routine"
    EVENT = "event"
    EMOTIONAL_STATE = "emotional_state"


@dataclass
class MemoryItem:
    """Individual memory item with importance and decay"""
    item_id: str
    user_id: str
    memory_type: MemoryType
    content: str
    importance: ContextImportance
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_accessed: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    access_count: int = 0
    decay_rate: float = 0.1  # Memory decay rate per day
    associated_sessions: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def update_access(self):
        """Update access information"""
        self.last_accessed = datetime.now(timezone.utc)
        self.access_count += 1

    def get_strength(self) -> float:
        """Calculate current memory strength based on decay"""
        days_passed = (datetime.now(timezone.utc) - self.created_at).days
        base_strength = 1.0

        # Apply importance modifier
        importance_multiplier = {
            ContextImportance.LOW: 0.5,
            ContextImportance.MEDIUM: 0.75,
            ContextImportance.HIGH: 1.0,
            ContextImportance.CRITICAL: 1.5
        }

        strength = base_strength * importance_multiplier[self.importance]
        strength *= (1 - self.decay_rate) ** days_passed
        strength *= (1 + self.access_count * 0.1)  # Boost with access count

        return max(0.0, min(1.0, strength))

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "item_id": self.item_id,
            "user_id": self.user_id,
            "memory_type": self.memory_type.value,
            "content": self.content,
            "importance": self.importance.value,
            "created_at": self.created_at.isoformat(),
            "last_accessed": self.last_accessed.isoformat(),
            "access_count": self.access_count,
            "decay_rate": self.decay_rate,
            "associated_sessions": self.associated_sessions,
            "tags": self.tags,
            "metadata": self.metadata
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MemoryItem':
        """Create from dictionary"""
        data["memory_type"] = MemoryType(data["memory_type"])
        data["importance"] = ContextImportance(data["importance"])
        data["created_at"] = datetime.fromisoformat(data["created_at"].replace('Z', '+00:00'))
        data["last_accessed"] = datetime.fromisoformat(data["last_accessed"].replace('Z', '+00:00'))
        return cls(**data)


class ConversationContextService:
    """Service for managing conversation context and memory"""

    def __init__(self):
        self.memory_cache: Dict[str, List[MemoryItem]] = defaultdict(list)
        self.context_templates: Dict[str, Dict[str, Any]] = {
            "greeting": {
                "keywords": ["안녕", "반가워", "만나서"],
                "responses": ["안녕하세요! 오늘 어떻게 지내세요?", "반갑습니다! 무엇을 도와드릴까요?"],
                "context_importance": ContextImportance.LOW
            },
            "health": {
                "keywords": ["건강", "몸", "아파", "병원", "약"],
                "responses": ["건강이 가장 중요하죠. 무슨 문제가 있으신가요?", "건강에 대해 이야기해주세요"],
                "context_importance": ContextImportance.HIGH
            },
            "family": {
                "keywords": ["가족", "자녀", "손주", "부모"],
                "responses": ["가족분들은 잘 지내세요?", "가족에 대해 더 이야기해주세요"],
                "context_importance": ContextImportance.HIGH
            },
            "emergency": {
                "keywords": ["도와", "위급", "119", "병원", "긴급"],
                "responses": ["도움이 필요하신가요? 무슨 일이 있나요?", "지금 바로 도와드릴게요"],
                "context_importance": ContextImportance.CRITICAL
            }
        }

    async def initialize_session_context(self, session: ConversationSession) -> Dict[str, Any]:
        """Initialize context for a new session"""
        try:
            logger.info(f"Initializing context for session {session.session_id}")

            # Load user's memory items
            memory_items = await self.load_user_memory(session.user_id)
            self.memory_cache[session.user_id] = memory_items

            # Create initial context
            context_data = {
                "session_id": session.session_id,
                "user_id": session.user_id,
                "memory_items": [item.to_dict() for item in memory_items],
                "topic_history": [],
                "emotional_trend": [],
                "conversation_patterns": {},
                "key_topics": [],
                "personal_context": await self.extract_personal_context(session.user_id),
                "session_goals": [],
                "continuity_markers": [],
                "context_strength": 1.0
            }

            # Store context in session
            if not session.context:
                session.initialize_context()

            session.context.conversation_goals = self.infer_session_goals(memory_items, session)

            return context_data

        except Exception as e:
            logger.error(f"Failed to initialize session context: {e}")
            return {}

    async def update_context_from_message(
        self,
        session: ConversationSession,
        message: ConversationMessage
    ) -> Dict[str, Any]:
        """Update conversation context from new message"""
        try:
            if not session.context:
                await self.initialize_session_context(session)

            context_updates = {
                "new_memory_items": [],
                "topic_changes": [],
                "emotional_shifts": [],
                "pattern_updates": {},
                "context_strength": session.context.context_strength
            }

            # Extract information from message
            if message.role == MessageRole.USER:
                # Extract memory items
                new_memories = await self.extract_memory_items(session.user_id, message.content)
                for memory in new_memories:
                    memory.associated_sessions.append(session.session_id)
                    await self.save_memory_item(memory)
                    context_updates["new_memory_items"].append(memory.to_dict())

                # Update topic history
                topic = self.extract_topic_from_message(message.content)
                if topic:
                    context_updates["topic_changes"].append({
                        "topic": topic,
                        "timestamp": message.timestamp.isoformat(),
                        "message_id": message.message_id
                    })

                # Detect emotional shifts
                emotional_state = self.detect_emotional_state(message.content)
                if emotional_state:
                    context_updates["emotional_shifts"].append({
                        "state": emotional_state.value,
                        "timestamp": message.timestamp.isoformat(),
                        "confidence": 0.8
                    })

                # Update conversation patterns
                pattern_updates = self.analyze_conversation_pattern(message, session)
                context_updates["pattern_updates"].update(pattern_updates)

            # Update context strength
            context_updates["context_strength"] = self.calculate_context_strength(session)

            return context_updates

        except Exception as e:
            logger.error(f"Failed to update context from message: {e}")
            return {}

    async def extract_memory_items(self, user_id: str, text: str) -> List[MemoryItem]:
        """Extract memory items from text"""
        memory_items = []
        text_lower = text.lower()

        # Personal information patterns
        personal_patterns = [
            (r"제 이름은 (.+?)입니다", MemoryType.PERSONAL_INFO, ContextImportance.HIGH),
            (r"(.+?)라고 불러주세요", MemoryType.PERSONAL_INFO, ContextImportance.HIGH),
            (r"저는 (.+?)살입니다", MemoryType.PERSONAL_INFO, ContextImportance.MEDIUM),
            (r"사는 곳은 (.+?)입니다", MemoryType.PERSONAL_INFO, ContextImportance.HIGH)
        ]

        for pattern, memory_type, importance in personal_patterns:
            import re
            matches = re.findall(pattern, text_lower)
            for match in matches:
                memory_item = MemoryItem(
                    item_id=str(uuid.uuid4()),
                    user_id=user_id,
                    memory_type=memory_type,
                    content=match.strip(),
                    importance=importance,
                    tags=["extracted", "personal"]
                )
                memory_items.append(memory_item)

        # Health information patterns
        health_patterns = [
            (r"(.+?)약을 먹어요", MemoryType.HEALTH_INFO, ContextImportance.HIGH),
            (r"(.+?)에 병원에 가요", MemoryType.HEALTH_INFO, ContextImportance.HIGH),
            (r"(.+?)이 아파요", MemoryType.HEALTH_INFO, ContextImportance.HIGH),
            (r"혈압은 (.+?)이에요", MemoryType.HEALTH_INFO, ContextImportance.MEDIUM)
        ]

        for pattern, memory_type, importance in health_patterns:
            matches = re.findall(pattern, text_lower)
            for match in matches:
                memory_item = MemoryItem(
                    item_id=str(uuid.uuid4()),
                    user_id=user_id,
                    memory_type=memory_type,
                    content=match.strip(),
                    importance=importance,
                    tags=["extracted", "health"]
                )
                memory_items.append(memory_item)

        # Preference patterns
        preference_patterns = [
            (r"(.+?)을 좋아해요", MemoryType.PREFERENCE, ContextImportance.MEDIUM),
            (r"(.+?)을 싫어해요", MemoryType.PREFERENCE, ContextImportance.MEDIUM),
            (r"(.+?)에 가고 싶어요", MemoryType.PREFERENCE, ContextImportance.MEDIUM)
        ]

        for pattern, memory_type, importance in preference_patterns:
            matches = re.findall(pattern, text_lower)
            for match in matches:
                memory_item = MemoryItem(
                    item_id=str(uuid.uuid4()),
                    user_id=user_id,
                    memory_type=memory_type,
                    content=match.strip(),
                    importance=importance,
                    tags=["extracted", "preference"]
                )
                memory_items.append(memory_item)

        return memory_items

    async def extract_personal_context(self, user_id: str) -> Dict[str, Any]:
        """Extract personal context from user's memory"""
        try:
            memory_items = await self.load_user_memory(user_id)

            personal_context = {
                "name": None,
                "age_group": None,
                "family_info": [],
                "health_concerns": [],
                "preferences": [],
                "routine": [],
                "recent_events": []
            }

            for memory in memory_items:
                if memory.memory_type == MemoryType.PERSONAL_INFO:
                    if "이름" in memory.content:
                        personal_context["name"] = memory.content
                    elif "살" in memory.content:
                        personal_context["age_group"] = self.infer_age_group(memory.content)

                elif memory.memory_type == MemoryType.HEALTH_INFO:
                    personal_context["health_concerns"].append(memory.content)

                elif memory.memory_type == MemoryType.PREFERENCE:
                    personal_context["preferences"].append(memory.content)

                elif memory.memory_type == MemoryType.ROUTINE:
                    personal_context["routine"].append(memory.content)

            return personal_context

        except Exception as e:
            logger.error(f"Failed to extract personal context for user {user_id}: {e}")
            return {}

    def infer_age_group(self, age_text: str) -> str:
        """Infer age group from age text"""
        import re
        age_match = re.search(r'\d+', age_text)
        if age_match:
            age = int(age_match.group())
            if age >= 65:
                return "senior"
            elif age >= 50:
                return "adult_senior"
            elif age >= 30:
                return "adult"
            else:
                return "young_adult"
        return "unknown"

    def extract_topic_from_message(self, message: str) -> Optional[str]:
        """Extract main topic from message"""
        for topic_name, topic_data in self.context_templates.items():
            for keyword in topic_data["keywords"]:
                if keyword in message.lower():
                    return topic_name
        return "general"

    def detect_emotional_state(self, message: str) -> Optional[EmotionalState]:
        """Detect emotional state from message"""
        message_lower = message.lower()

        emotion_keywords = {
            EmotionalState.HAPPY: ["기쁘", "행복", "좋", "즐겁", "웃"],
            EmotionalState.SAD: ["슬프", "우울", "속상", "힘들", "힘들어"],
            EmotionalState.ANXIOUS: ["걱정", "불안", "조마", "두렵", "무서워"],
            EmotionalState.ANGRY: ["화나", "속상", "짜증", "분", "화"],
            EmotionalState.CALM: ["편안", "평온", "안정", "차분", "조용"],
            EmotionalState.EXCITED: ["신나", "설레", "기대", "흥분", "벅차"]
        }

        for emotion, keywords in emotion_keywords.items():
            if any(keyword in message_lower for keyword in keywords):
                return emotion

        return EmotionalState.NEUTRAL

    def analyze_conversation_pattern(
        self,
        message: ConversationMessage,
        session: ConversationSession
    ) -> Dict[str, Any]:
        """Analyze conversation patterns"""
        patterns = {}

        # Message length pattern
        message_length = len(message.content)
        if not hasattr(session.context, 'speaking_patterns'):
            session.context.speaking_patterns = {}

        session.context.speaking_patterns['avg_message_length'] = (
            session.context.speaking_patterns.get('avg_message_length', 0) * 0.8 + message_length * 0.2
        )

        # Response time pattern (for user messages, estimate from previous assistant message)
        if len(session.messages) > 1:
            prev_message = session.messages[-2]
            if prev_message.role == MessageRole.ASSISTANT:
                response_time = (message.timestamp - prev_message.timestamp).total_seconds()
                if 'response_times' not in session.context.speaking_patterns:
                    session.context.speaking_patterns['response_times'] = []
                session.context.speaking_patterns['response_times'].append(response_time)

                # Keep only last 10 response times
                if len(session.context.speaking_patterns['response_times']) > 10:
                    session.context.speaking_patterns['response_times'] = \
                        session.context.speaking_patterns['response_times'][-10:]

        patterns['speaking_patterns'] = session.context.speaking_patterns
        return patterns

    def calculate_context_strength(self, session: ConversationSession) -> float:
        """Calculate overall context strength"""
        if not session.context:
            return 1.0

        base_strength = session.context.context_strength

        # Recent activity boost
        recent_messages = session.get_recent_messages(5)
        activity_boost = min(len(recent_messages) * 0.05, 0.3)

        # Memory relevance boost
        memory_relevance = 0.0
        if session.user_id in self.memory_cache:
            recent_memories = [m for m in self.memory_cache[session.user_id]
                             if (datetime.now(timezone.utc) - m.last_accessed).days < 7]
            memory_relevance = min(len(recent_memories) * 0.02, 0.2)

        # Session continuity boost
        continuity_boost = 0.1 if session.context.session_count > 1 else 0.0

        total_strength = base_strength + activity_boost + memory_relevance + continuity_boost
        return max(0.0, min(1.0, total_strength))

    def infer_session_goals(self, memory_items: List[MemoryItem], session: ConversationSession) -> List[str]:
        """Infer conversation session goals from memory and context"""
        goals = []

        # Health-related goals
        health_memories = [m for m in memory_items if m.memory_type == MemoryType.HEALTH_INFO]
        if health_memories:
            goals.append("health_support")
            goals.append("medication_reminder")

        # Social connection goals
        family_memories = [m for m in memory_items if m.memory_type == MemoryType.RELATIONSHIP]
        if family_memories:
            goals.append("family_connection")
            goals.append("social_support")

        # Personal care goals
        if session.user_age_group == "senior":
            goals.append("daily_companionship")
            goals.append("safety_monitoring")

        # Information needs
        recent_messages = session.get_recent_messages(5)
        if any("질문" in msg.content or "물어봐" in msg.content for msg in recent_messages):
            goals.append("information_provision")

        return list(set(goals))  # Remove duplicates

    async def load_user_memory(self, user_id: str) -> List[MemoryItem]:
        """Load user's memory items from storage"""
        try:
            # Check cache first
            if user_id in self.memory_cache:
                # Update cache if it's older than 1 hour
                if hasattr(self, f'_cache_time_{user_id}'):
                    cache_age = datetime.now(timezone.utc) - getattr(self, f'_cache_time_{user_id}')
                    if cache_age.total_seconds() < 3600:  # 1 hour
                        return self.memory_cache[user_id]

            # Load from Firebase
            memory_data = await firebase_service.get_user_memory_items(user_id)
            memory_items = [MemoryItem.from_dict(data) for data in memory_data]

            # Update cache
            self.memory_cache[user_id] = memory_items
            setattr(self, f'_cache_time_{user_id}', datetime.now(timezone.utc))

            return memory_items

        except Exception as e:
            logger.error(f"Failed to load user memory for {user_id}: {e}")
            return []

    async def save_memory_item(self, memory_item: MemoryItem) -> bool:
        """Save memory item to storage"""
        try:
            # Update cache
            if memory_item.user_id not in self.memory_cache:
                self.memory_cache[memory_item.user_id] = []

            # Check if item already exists
            existing_items = [m for m in self.memory_cache[memory_item.user_id] if m.item_id == memory_item.item_id]
            if existing_items:
                # Update existing item
                existing_items[0] = memory_item
            else:
                # Add new item
                self.memory_cache[memory_item.user_id].append(memory_item)

            # Save to Firebase
            await firebase_service.save_memory_item(memory_item.to_dict())

            logger.debug(f"Saved memory item {memory_item.item_id} for user {memory_item.user_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to save memory item: {e}")
            return False

    async def get_relevant_context(
        self,
        user_id: str,
        current_message: str,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Get relevant context items for current message"""
        try:
            memory_items = await self.load_user_memory(user_id)

            # Calculate relevance scores
            scored_items = []
            for memory in memory_items:
                relevance_score = self.calculate_relevance_score(memory, current_message)
                scored_items.append((memory, relevance_score))

            # Sort by relevance and return top items
            scored_items.sort(key=lambda x: x[1], reverse=True)

            relevant_context = []
            for memory, score in scored_items[:limit]:
                memory.update_access()
                relevant_context.append({
                    "content": memory.content,
                    "type": memory.memory_type.value,
                    "importance": memory.importance.value,
                    "relevance_score": score,
                    "last_accessed": memory.last_accessed.isoformat()
                })

            return relevant_context

        except Exception as e:
            logger.error(f"Failed to get relevant context: {e}")
            return []

    def calculate_relevance_score(self, memory: MemoryItem, current_message: str) -> float:
        """Calculate relevance score of memory item to current message"""
        score = 0.0

        # Base strength
        score += memory.get_strength() * 0.3

        # Content similarity (simple keyword matching)
        memory_words = set(memory.content.lower().split())
        message_words = set(current_message.lower().split())
        overlap = len(memory_words & message_words)
        if overlap > 0:
            score += (overlap / max(len(memory_words), len(message_words))) * 0.4

        # Recency boost
        days_old = (datetime.now(timezone.utc) - memory.last_accessed).days
        recency_boost = max(0, 1 - days_old / 30) * 0.2
        score += recency_boost

        # Importance boost
        importance_multiplier = {
            ContextImportance.LOW: 0.5,
            ContextImportance.MEDIUM: 0.75,
            ContextImportance.HIGH: 1.0,
            ContextImportance.CRITICAL: 1.5
        }
        score *= importance_multiplier[memory.importance]

        return score

    async def cleanup_weak_memories(self, user_id: str, min_strength: float = 0.1) -> int:
        """Clean up weak memory items below threshold"""
        try:
            memory_items = await self.load_user_memory(user_id)
            weak_items = [m for m in memory_items if m.get_strength() < min_strength]

            # Remove weak items
            for item in weak_items:
                await firebase_service.delete_memory_item(item.item_id)
                if user_id in self.memory_cache:
                    self.memory_cache[user_id] = [m for m in self.memory_cache[user_id] if m.item_id != item.item_id]

            logger.info(f"Cleaned up {len(weak_items)} weak memory items for user {user_id}")
            return len(weak_items)

        except Exception as e:
            logger.error(f"Failed to cleanup weak memories: {e}")
            return 0

    async def generate_context_summary(self, user_id: str, days: int = 7) -> Dict[str, Any]:
        """Generate summary of user's context over recent period"""
        try:
            memory_items = await self.load_user_memory(user_id)
            cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)

            recent_memories = [m for m in memory_items if m.created_at > cutoff_date]

            summary = {
                "period_days": days,
                "total_memories": len(recent_memories),
                "memory_types": defaultdict(int),
                "important_topics": [],
                "emotional_trends": [],
                "key_insights": []
            }

            # Count by type
            for memory in recent_memories:
                summary["memory_types"][memory.memory_type.value] += 1

                # Collect important topics
                if memory.importance in [ContextImportance.HIGH, ContextImportance.CRITICAL]:
                    summary["important_topics"].append({
                        "content": memory.content,
                        "type": memory.memory_type.value,
                        "importance": memory.importance.value
                    })

            # Generate insights
            if summary["memory_types"]["health_info"] > 0:
                summary["key_insights"].append("User has health-related concerns")
            if summary["memory_types"]["family"] > 0:
                summary["key_insights"].append("Family connections are important to user")

            return summary

        except Exception as e:
            logger.error(f"Failed to generate context summary: {e}")
            return {}


# Global context service instance
context_service = ConversationContextService()