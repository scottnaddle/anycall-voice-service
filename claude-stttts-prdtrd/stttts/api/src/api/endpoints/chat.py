"""
Chat API endpoint for Anycall Voice Processing System

Handles AI conversation generation with context management, emotional intelligence,
and senior-friendly response characteristics.
"""

import os
import uuid
import logging
from datetime import datetime, timezone
from typing import Dict, Optional, List, Any, Union
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from pydantic import BaseModel, Field, validator
import asyncio

from src.services.llm_service import LLMService
from src.models.user import User
from src.models.voice_profile import VoiceProfile, EmotionalTone
from src.models.conversation_session import ConversationSession, ConversationMessage, MessageRole, EmotionalState
from src.middleware.auth import get_current_user
from src.middleware.rate_limiting import rate_limiter
from src.utils.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/api/v1/chat", tags=["chat"])

# Initialize LLM service
llm_service = LLMService()


class ChatRequest(BaseModel):
    """Request model for chat conversation"""
    message: str = Field(..., min_length=1, max_length=1000)
    session_id: Optional[str] = None
    user_id: str
    voice_profile_id: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    emotional_tone: str = Field(default="warm", pattern="^(warm|gentle|cheerful|calm|serious|friendly|empathetic|professional)$")
    response_length: str = Field(default="medium", pattern="^(short|medium|long)$")
    include_context: bool = True
    detect_emergency: bool = True
    language: str = Field(default="ko", pattern="^(ko|en|ja|zh)$")

    # Senior-specific options
    speak_slowly: bool = False
    use_simple_language: bool = True
    repeat_important_info: bool = True
    provide_examples: bool = False

    class Config:
        schema_extra = {
            "example": {
                "message": "안녕하세요 오늘 기분은 어떠세요?",
                "session_id": "session_123",
                "user_id": "user_456",
                "emotional_tone": "warm",
                "response_length": "medium",
                "speak_slowly": True,
                "use_simple_language": True
            }
        }

    @validator('message')
    def validate_message(cls, v):
        """Validate message content"""
        if not v.strip():
            raise ValueError('Message cannot be empty')
        return v.strip()


class ChatResponse(BaseModel):
    """Response model for chat conversation"""
    success: bool
    response: str
    session_id: str
    message_id: str
    emotional_tone: str
    confidence_score: float
    is_emergency: bool
    emergency_actions: List[str] = Field(default_factory=list)
    context_updated: bool
    processing_time_ms: float
    suggestions: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "response": "안녕하세요! 만나서 반갑습니다. 저는 AI 음성 비서입니다. 오늘 어떻게 도와드릴까요?",
                "session_id": "session_123",
                "message_id": "msg_789",
                "emotional_tone": "warm",
                "confidence_score": 0.92,
                "is_emergency": False,
                "context_updated": True,
                "processing_time_ms": 850,
                "suggestions": ["오늘 날씨 알려줘", "건강 관련 질문", "음악 추천해줘"]
            }
        }


class ContextRequest(BaseModel):
    """Request model for conversation context"""
    session_id: str
    user_id: str
    context_summary: Optional[str] = None
    important_topics: List[str] = Field(default_factory=list)
    user_preferences: Dict[str, Any] = Field(default_factory=dict)
    conversation_goals: List[str] = Field(default_factory=list)


class ContextResponse(BaseModel):
    """Response model for conversation context"""
    success: bool
    session_id: str
    context_summary: str
    topics_discussed: List[str]
    user_preferences: Dict[str, Any]
    conversation_goals: List[str]
    memory_items: List[str]
    context_strength: float


class SuggestionRequest(BaseModel):
    """Request model for conversation suggestions"""
    session_id: str
    user_id: str
    current_context: Optional[str] = None
    suggestion_type: str = Field(default="general", pattern="^(general|emergency|follow_up|topics|actions)$")
    count: int = Field(default=5, ge=1, le=10)


class SuggestionResponse(BaseModel):
    """Response model for conversation suggestions"""
    success: bool
    suggestions: List[Dict[str, Any]]
    session_id: str
    suggestion_type: str
    context_relevant: bool


# Emergency detection patterns
EMERGENCY_PATTERNS = [
    "도와주세요", "위급해요", "긴급상황", "119", "112", "병원", "구급차",
    "숨이 안 쉬어져", "가슴이 아파", "머리가 아파", "쓰러졌어",
    "다쳤어요", "다쳤어", "넘어졌어요", "넘어졌어", "의식이 없어",
    "응급실", "구조 요청", "생명 위협", "위험해요"
]

# Senior-friendly response templates
SENIOR_RESPONSE_TEMPLATES = {
    "greeting": [
        "안녕하세요! 만나서 반갑습니다.",
        "반갑습니다! 무엇을 도와드릴까요?",
        "안녕하세요! 좋은 하루 보내고 계신가요?"
    ],
    "empathy": [
        "그러시군요. 충분히 그럴 수 있어요.",
        "그렇게 느끼시는군요. 마음이 편안해지길 바랍니다.",
        "그렇게 생각하시는군요. 천천히 이야기해주세요."
    ],
    "clarification": [
        "죄송하지만, 다시 한번 말씀해주시겠어요?",
        "잘 못 들었어요. 조금 더 천천히 말씀해주시겠어요?",
        "네, 알겠습니다. 다시 한번 설명해주시겠어요?"
    ],
    "reassurance": [
        "괜찮으세요. 제가 도와드릴게요.",
        "걱정하지 마세요. 함께 해결해봐요.",
        "문제없어요. 천천히 해결해봐시다."
    ]
}


def detect_emergency_indicators(message: str) -> tuple[bool, List[str]]:
    """Detect emergency indicators in user message"""
    message_lower = message.lower()
    detected_patterns = []

    for pattern in EMERGENCY_PATTERNS:
        if pattern in message_lower:
            detected_patterns.append(pattern)

    is_emergency = len(detected_patterns) > 0
    return is_emergency, detected_patterns


def generate_senior_friendly_response(
    base_response: str,
    user_preferences: Dict[str, Any],
    speak_slowly: bool = False,
    use_simple_language: bool = True,
    repeat_important_info: bool = True
) -> str:
    """Generate senior-friendly response based on preferences"""
    response = base_response

    # Apply senior-friendly modifications
    if use_simple_language:
        # Simplify complex vocabulary and sentence structure
        response = simplify_language_for_seniors(response)

    if speak_slowly:
        # Add natural pauses and slower speech indicators
        response = add_speech_pauses(response)

    if repeat_important_info:
        # Repeat important information for better retention
        response = repeat_key_information(response)

    # Add politeness and warmth
    response = add_politeness_markers(response)

    return response


def simplify_language_for_seniors(text: str) -> str:
    """Simplify language for senior users"""
    # Replace complex words with simpler alternatives
    replacements = {
        "확인하다": "알아보다",
        "수행하다": "하다",
        "처리하다": "해결하다",
        "제공하다": "주다",
        "요청하다": "부탁하다",
        "필요하다": "필요해요",
        "가능하다": "할 수 있어요"
    }

    simplified = text
    for complex_word, simple_word in replacements.items():
        simplified = simplified.replace(complex_word, simple_word)

    return simplified


def add_speech_pauses(text: str) -> str:
    """Add natural speech pauses for slower delivery"""
    # Add pause indicators at natural break points
    pause_indicators = [
        ". 그리고 ",
        ". 그래서 ",
        ". 그런데 ",
        ". 하지만 ",
        ". 또한 "
    ]

    for indicator in pause_indicators:
        if indicator in text:
            text = text.replace(indicator, f". 잠시 쉬고,{indicator[1:]}")

    return text


def repeat_key_information(text: str) -> str:
    """Repeat important information for better retention"""
    # Identify and repeat key information (numbers, names, times)
    import re

    # Find important information patterns
    patterns = [
        r'\d{1,2}시',  # Time
        r'\d{1,2}일',  # Date
        r'\d{2,3}-\d{3,4}-\d{4}',  # Phone number
        r'[가-힣]{2,4}(?:씨|님|선생님)'  # Names
    ]

    important_info = []
    for pattern in patterns:
        matches = re.findall(pattern, text)
        important_info.extend(matches)

    # Add repetition if important info found
    if important_info:
        text += f"\n\n중요한 정보를 다시 말씀드릴게요: {', '.join(important_info)}"

    return text


def add_politeness_markers(text: str) -> str:
    """Add politeness and warmth markers"""
    polite_endings = ["~입니다", "~입니다요", "~해요", "~되세요", "~바랍니다"]

    # Ensure polite ending
    if not any(text.strip().endswith(ending) for ending in polite_endings):
        if text.strip().endswith("."):
            text = text[:-1] + "입니다."
        else:
            text += "입니다."

    return text


def generate_contextual_suggestions(
    session: Optional[ConversationSession],
    context: Optional[Dict[str, Any]],
    user_preferences: Dict[str, Any],
    suggestion_type: str = "general"
) -> List[Dict[str, Any]]:
    """Generate contextual conversation suggestions"""
    suggestions = []

    if suggestion_type == "general":
        base_suggestions = [
            {"text": "오늘 날씨 알려줘", "category": "information"},
            {"text": "건강 관련해서 물어볼게", "category": "health"},
            {"text": "음악 추천해줘", "category": "entertainment"},
            {"text": "시간 알려줘", "category": "utility"},
            {"text": "가족과 연결해줘", "category": "social"}
        ]
        suggestions.extend(base_suggestions)

    elif suggestion_type == "emergency":
        emergency_suggestions = [
            {"text": "119에 전화해줘", "category": "emergency", "priority": "high"},
            {"text": "가족에게 알려줘", "category": "emergency", "priority": "high"},
            {"text": "병원 예약해줘", "category": "emergency", "priority": "medium"},
            {"text": "약국 위치 알려줘", "category": "emergency", "priority": "medium"}
        ]
        suggestions.extend(emergency_suggestions)

    elif suggestion_type == "follow_up" and session:
        # Generate follow-up suggestions based on conversation history
        recent_messages = session.get_recent_messages(5)
        user_messages = [msg for msg in recent_messages if msg.role == MessageRole.USER]

        for msg in user_messages[-3:]:
            if "병원" in msg.content:
                suggestions.append({
                    "text": "병원 위치나 진료시간 알려드릴까요?",
                    "category": "follow_up",
                    "context": msg.content
                })
            elif "약" in msg.content:
                suggestions.append({
                    "text": "약 복용 시간을 알려드릴까요?",
                    "category": "follow_up",
                    "context": msg.content
                })
            elif "가족" in msg.content:
                suggestions.append({
                    "text": "가족분께 연락드릴까요?",
                    "category": "follow_up",
                    "context": msg.content
                })

    # Personalize based on user preferences
    if user_preferences.get("health_concerns"):
        suggestions.append({
            "text": "건강 상태에 대해 이야기해볼까요?",
            "category": "personalized"
        })

    if user_preferences.get("family_connections"):
        suggestions.append({
            "text": "가족분들과 이야기 나눠볼까요?",
            "category": "personalized"
        })

    return suggestions[:5]  # Return top 5 suggestions


@router.post("/message", response_model=ChatResponse)
async def send_message(
    request: ChatRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user)
):
    """
    Send message and get AI response with context management

    - Processes user message with LLM
    - Maintains conversation context
    - Detects emergency situations
    - Provides senior-friendly responses
    """
    start_time = datetime.now(timezone.utc)
    message_id = str(uuid.uuid4())

    try:
        # Get or create conversation session
        session = None
        if request.session_id:
            session = await ConversationSession.get_by_id(request.session_id)
            if not session or session.user_id != request.user_id:
                session = None

        if not session:
            # Create new session
            session = ConversationSession(
                user_id=request.user_id,
                voice_profile_id=request.voice_profile_id,
                language=request.language,
                emotional_tone=request.emotional_tone
            )
            await session.save_to_firebase()

        # Detect emergency indicators
        is_emergency, emergency_patterns = detect_emergency_indicators(request.message)

        # Get user preferences for personalization
        user_preferences = current_user.accessibility_settings

        # Prepare conversation context
        conversation_context = {
            "previous_messages": [
                {
                    "role": msg.role.value,
                    "content": msg.content,
                    "timestamp": msg.timestamp.isoformat()
                }
                for msg in session.get_recent_messages(10)
            ],
            "emotional_state": session.context.emotional_context.value if session.context and session.context.emotional_context else "neutral",
            "topic_summary": session.context.topic_summary if session.context else None,
            "user_age_group": current_user.age_group,
            "user_preferences": user_preferences,
            "session_duration": session.duration_seconds,
            "message_count": len(session.messages)
        }

        # Add provided context
        if request.context:
            conversation_context.update(request.context)

        # Generate AI response
        logger.info(f"Generating LLM response for user {current_user.user_id}, session {session.session_id}")

        llm_response = await llm_service.generate_response(
            user_message=request.message,
            user_id=current_user.user_id,
            session_id=session.session_id,
            context=conversation_context,
            emotional_tone=request.emotional_tone,
            response_length=request.response_length,
            language=request.language,
            is_emergency=is_emergency
        )

        # Process response for senior users
        processed_response = generate_senior_friendly_response(
            base_response=llm_response.text,
            user_preferences=user_preferences,
            speak_slowly=request.speak_slowly,
            use_simple_language=request.use_simple_language,
            repeat_important_info=request.repeat_important_info
        )

        # Calculate processing time
        processing_time = (datetime.now(timezone.utc) - start_time).total_seconds() * 1000

        # Generate contextual suggestions
        suggestions = generate_contextual_suggestions(
            session=session,
            context=conversation_context,
            user_preferences=user_preferences,
            suggestion_type="emergency" if is_emergency else "general"
        )

        # Add user message to session
        session.add_message(
            role=MessageRole.USER,
            content=request.message,
            metadata={
                "source": "chat_api",
                "message_id": message_id,
                "emotional_tone": request.emotional_tone
            }
        )

        # Add AI response to session
        session.add_message(
            role=MessageRole.ASSISTANT,
            content=processed_response,
            metadata={
                "source": "llm_service",
                "confidence_score": getattr(llm_response, 'confidence', 0.9),
                "processing_time_ms": processing_time,
                "is_emergency_response": is_emergency
            }
        )

        # Update session context
        session.initialize_context()
        if session.context:
            session.context.update_context(ConversationMessage(
                role=MessageRole.USER,
                content=request.message
            ))

        # Handle emergency detection
        emergency_actions = []
        if is_emergency:
            session.set_emergency_detected(True)
            emergency_actions = await handle_emergency_detection(
                current_user=current_user,
                session=session,
                emergency_patterns=emergency_patterns
            )

        # Update session in background
        background_tasks.add_task(session.update_in_firebase)

        logger.info(f"Generated response for user {current_user.user_id}: '{processed_response[:50]}...' (emergency: {is_emergency})")

        return ChatResponse(
            success=True,
            response=processed_response,
            session_id=session.session_id,
            message_id=message_id,
            emotional_tone=request.emotional_tone,
            confidence_score=getattr(llm_response, 'confidence', 0.9),
            is_emergency=is_emergency,
            emergency_actions=emergency_actions,
            context_updated=True,
            processing_time_ms=processing_time,
            suggestions=[s["text"] for s in suggestions[:3]],
            metadata={
                "llm_model": getattr(llm_response, 'model', 'default'),
                "language": request.language,
                "response_length": request.response_length,
                "emergency_patterns": emergency_patterns,
                "context_strength": session.context.context_strength if session.context else 1.0
            }
        )

    except Exception as e:
        logger.error(f"Chat message processing failed for user {current_user.user_id}: {e}")
        processing_time = (datetime.now(timezone.utc) - start_time).total_seconds() * 1000

        return ChatResponse(
            success=False,
            response="죄송합니다. 응답을 생성하는 데 문제가 발생했어요. 잠시 후 다시 시도해주세요.",
            session_id=request.session_id or "unknown",
            message_id=message_id,
            emotional_tone=request.emotional_tone,
            confidence_score=0.0,
            is_emergency=False,
            emergency_actions=[],
            context_updated=False,
            processing_time_ms=processing_time,
            metadata={"error": str(e)}
        )


@router.post("/context", response_model=ContextResponse)
async def update_context(
    request: ContextRequest,
    current_user: User = Depends(get_current_user)
):
    """Update conversation context"""
    try:
        # Get conversation session
        session = await ConversationSession.get_by_id(request.session_id)
        if not session or session.user_id != request.user_id:
            raise HTTPException(status_code=404, detail="Session not found")

        # Initialize context if needed
        session.initialize_context()

        # Update context
        if session.context:
            if request.context_summary:
                session.context.topic_summary = request.context_summary
            if request.important_topics:
                session.context.conversation_goals.extend(request.important_topics)
            if request.user_preferences:
                session.context.user_preferences.update(request.user_preferences)
            if request.conversation_goals:
                session.context.conversation_goals.extend(request.conversation_goals)

            # Update session in database
            await session.update_in_firebase()

        return ContextResponse(
            success=True,
            session_id=request.session_id,
            context_summary=session.context.topic_summary if session.context else "",
            topics_discussed=session.context.conversation_goals if session.context else [],
            user_preferences=session.context.user_preferences if session.context else {},
            conversation_goals=session.context.conversation_goals if session.context else [],
            memory_items=session.context.important_information if session.context else [],
            context_strength=session.context.context_strength if session.context else 1.0
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Context update failed for session {request.session_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to update context")


@router.post("/suggestions", response_model=SuggestionResponse)
async def get_suggestions(
    request: SuggestionRequest,
    current_user: User = Depends(get_current_user)
):
    """Get contextual conversation suggestions"""
    try:
        # Get conversation session
        session = await ConversationSession.get_by_id(request.session_id)
        if not session or session.user_id != request.user_id:
            raise HTTPException(status_code=404, detail="Session not found")

        # Get user preferences
        user_preferences = current_user.accessibility_settings

        # Generate suggestions
        suggestions = generate_contextual_suggestions(
            session=session,
            context={"current_context": request.current_context},
            user_preferences=user_preferences,
            suggestion_type=request.suggestion_type
        )

        return SuggestionResponse(
            success=True,
            suggestions=suggestions[:request.count],
            session_id=request.session_id,
            suggestion_type=request.suggestion_type,
            context_relevant=True
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Suggestion generation failed for session {request.session_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate suggestions")


@router.get("/sessions/active")
async def get_active_sessions(current_user: User = Depends(get_current_user)):
    """Get user's active conversation sessions"""
    try:
        active_sessions = await ConversationSession.get_active_sessions(current_user.user_id)
        return {
            "success": True,
            "active_sessions": [
                {
                    "session_id": session.session_id,
                    "start_time": session.start_time.isoformat(),
                    "duration_seconds": session.duration_seconds,
                    "message_count": len(session.messages),
                    "last_activity": session.last_activity.isoformat(),
                    "status": session.status.value,
                    "summary": session.get_conversation_summary()
                }
                for session in active_sessions
            ]
        }
    except Exception as e:
        logger.error(f"Failed to get active sessions for user {current_user.user_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to get active sessions")


@router.get("/health")
async def health_check():
    """Health check for chat endpoint"""
    try:
        # Test LLM service availability
        is_healthy = await llm_service.health_check()

        return {
            "status": "healthy" if is_healthy else "unhealthy",
            "service": "chat-llm",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    except Exception as e:
        logger.error(f"Chat health check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "chat-llm",
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }


async def handle_emergency_detection(
    current_user: User,
    session: ConversationSession,
    emergency_patterns: List[str]
) -> List[str]:
    """Handle emergency detection and response"""
    actions = []

    try:
        # Log emergency detection
        session.increment_emergency_alerts()
        logger.warning(f"Emergency detected for user {current_user.user_id}: {emergency_patterns}")

        # Get primary emergency contact
        emergency_contact = current_user.get_primary_emergency_contact()
        if emergency_contact:
            actions.append(f"긴급 연락처 {emergency_contact['name']}님에게 알림 발송")
            # In production, this would trigger actual notifications

        # Add standard emergency actions
        actions.extend([
            "119 응급 서비스 안내",
            "위치 정보 공유 준비",
            "의료 기록 접근 허용 확인"
        ])

        # Set emergency flag in metadata
        session.metadata["emergency_detected"] = True
        session.metadata["emergency_patterns"] = emergency_patterns
        session.metadata["emergency_response_actions"] = actions

    except Exception as e:
        logger.error(f"Emergency handling failed: {e}")
        actions.append("응급 상황 처리 중 오류 발생")

    return actions