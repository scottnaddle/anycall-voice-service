"""
Text-to-Speech API endpoint for Anycall Voice Processing System

Handles voice synthesis with emotional intelligence, voice profile switching,
and Korean language support optimized for senior users.
"""

import os
import uuid
import logging
import io
import asyncio
from datetime import datetime, timezone
from typing import Dict, Optional, List, Any, Union
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field, validator
import base64

from src.services.tts_service import TTSService
from src.models.user import User
from src.models.voice_profile import VoiceProfile, EmotionalTone, VoiceProvider
from src.models.conversation_session import ConversationSession
from src.middleware.auth import get_current_user
from src.middleware.rate_limiting import rate_limiter
from src.utils.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/api/v1/tts", tags=["text-to-speech"])

# Initialize TTS service
tts_service = TTSService()


class SynthesisRequest(BaseModel):
    """Request model for text-to-speech synthesis"""
    text: str = Field(..., min_length=1, max_length=2000)
    voice_profile_id: Optional[str] = None
    user_id: str
    session_id: Optional[str] = None
    emotional_tone: str = Field(default="warm", pattern="^(warm|gentle|cheerful|calm|serious|friendly|empathetic|professional)$")
    speech_rate: float = Field(default=1.0, ge=0.25, le=4.0)
    pitch: float = Field(default=1.0, ge=0.5, le=2.0)
    volume: float = Field(default=0.8, ge=0.0, le=1.0)
    language: str = Field(default="ko", pattern="^(ko|en|ja|zh)$")
    audio_format: str = Field(default="mp3", pattern="^(mp3|wav|ogg|flac)$")
    sample_rate: int = Field(default=22050, ge=16000, le=48000)
    streaming: bool = False
    quality: str = Field(default="standard", pattern="^(low|standard|high|premium)$")

    # Senior-specific options
    add_pauses: bool = True
    emphasize_key_words: bool = True
    repeat_important_phrases: bool = False
    speaking_style: str = Field(default="conversational", pattern="^(conversational|formal|friendly|professional)$")

    class Config:
        schema_extra = {
            "example": {
                "text": "안녕하세요! 만나서 반갑습니다. 오늘 좋은 하루 보내시길 바랍니다.",
                "voice_profile_id": "profile_123",
                "user_id": "user_456",
                "emotional_tone": "warm",
                "speech_rate": 1.0,
                "language": "ko",
                "add_pauses": True,
                "speaking_style": "conversational"
            }
        }

    @validator('text')
    def validate_text(cls, v):
        """Validate text content"""
        if not v.strip():
            raise ValueError('Text cannot be empty')
        return v.strip()


class SynthesisResponse(BaseModel):
    """Response model for text-to-speech synthesis"""
    success: bool
    audio_data: Optional[str] = None  # Base64 encoded audio data
    audio_url: Optional[str] = None
    voice_profile_id: Optional[str] = None
    emotional_tone: str
    processing_time_ms: float
    audio_duration_ms: float
    file_size_bytes: int
    metadata: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "audio_url": "/api/v1/tts/audio/audio_123.mp3",
                "voice_profile_id": "profile_123",
                "emotional_tone": "warm",
                "processing_time_ms": 1500,
                "audio_duration_ms": 3000,
                "file_size_bytes": 24576
            }
        }


class VoiceProfileResponse(BaseModel):
    """Response model for voice profile information"""
    success: bool
    voice_profiles: List[Dict[str, Any]]
    default_profile_id: Optional[str] = None


class StreamingSynthesisRequest(BaseModel):
    """Request model for streaming text-to-speech"""
    text: str = Field(..., min_length=1, max_length=500)
    voice_profile_id: Optional[str] = None
    user_id: str
    session_id: str
    emotional_tone: str = Field(default="warm")
    chunk_size: int = Field(default=1024, ge=512, le=8192)
    buffer_size: int = Field(default=3, ge=1, le=10)


# Cache for generated audio files
audio_cache: Dict[str, Dict[str, Any]] = {}


def preprocess_text_for_seniors(
    text: str,
    add_pauses: bool = True,
    emphasize_key_words: bool = True,
    repeat_important_phrases: bool = False,
    speaking_style: str = "conversational"
) -> str:
    """Preprocess text for better senior user comprehension"""
    processed_text = text

    # Add natural pauses at sentence boundaries
    if add_pauses:
        pause_indicators = [". ", "! ", "? ", "니다. ", "요. "]
        for indicator in pause_indicators:
            processed_text = processed_text.replace(indicator, f"<break time='500ms'/> {indicator.strip()} ")

    # Emphasize key words (numbers, names, important terms)
    if emphasize_key_words:
        import re
        # Emphasize numbers
        processed_text = re.sub(r'(\d+)', r'<emphasis level="strong">\1</emphasis>', processed_text)
        # Emphasize common senior-relevant terms
        key_terms = ["약", "병원", "의사", "가족", "건강", "시간", "약속", "위험"]
        for term in key_terms:
            processed_text = processed_text.replace(term, f'<emphasis level="moderate">{term}</emphasis>')

    # Add speaking style markers
    if speaking_style == "formal":
        processed_text = f"<speak><prosody rate='0.9'>{processed_text}</prosody></speak>"
    elif speaking_style == "friendly":
        processed_text = f"<speak><prosody pitch='+10%' rate='1.0'>{processed_text}</prosody></speak>"
    elif speaking_style == "professional":
        processed_text = f"<speak><prosody rate='0.95' pitch='0%'>{processed_text}</prosody></speak>"
    else:  # conversational
        processed_text = f"<speak><prosody rate='1.0' pitch='+5%'>{processed_text}</prosody></speak>"

    # Repeat important phrases if requested
    if repeat_important_phrases:
        # Find and repeat key informational phrases
        important_patterns = [
            r"\d{1,2}시",  # Time references
            r"\d{1,2}일",  # Date references
            r"약속",  # Appointments
            r"약"      # Medication
        ]
        repeated_phrases = []
        for pattern in important_patterns:
            matches = re.findall(pattern, processed_text)
            repeated_phrases.extend(matches)

        if repeated_phrases:
            processed_text += f"<break time='1000ms'/> 다시 한번 말씀드릴게요: {', '.join(repeated_phrases[:3])}"

    return processed_text


def optimize_voice_settings_for_seniors(
    base_settings: Dict[str, Any],
    user_preferences: Dict[str, Any],
    age_group: Optional[str] = None
) -> Dict[str, Any]:
    """Optimize voice settings for senior users"""
    optimized_settings = base_settings.copy()

    # Adjust for age group
    if age_group == "senior":
        # Slower speech rate for better comprehension
        optimized_settings["speech_rate"] = max(0.8, base_settings.get("speech_rate", 1.0) * 0.9)
        # Slightly higher pitch for clarity
        optimized_settings["pitch"] = min(1.3, base_settings.get("pitch", 1.0) * 1.1)
        # Clear volume
        optimized_settings["volume"] = max(0.8, base_settings.get("volume", 0.8))

    # Apply user accessibility preferences
    if user_preferences.get("voice_prompts"):
        # Ensure voice is clear and at comfortable pace
        optimized_settings["speech_rate"] *= 0.95

    if user_preferences.get("high_contrast"):  # Analogous to audio clarity
        # Enhanced clarity settings
        optimized_settings["volume"] = min(1.0, optimized_settings.get("volume", 0.8) * 1.1)

    return optimized_settings


@router.post("/synthesize", response_model=SynthesisResponse)
async def synthesize_speech(
    request: SynthesisRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user)
):
    """
    Synthesize text to speech with voice profile support

    - Supports multiple audio formats (MP3, WAV, OGG, FLAC)
    - Emotional tone adjustment
    - Senior-friendly speech optimization
    - Voice profile personalization
    """
    start_time = datetime.now(timezone.utc)
    synthesis_id = str(uuid.uuid4())

    try:
        # Get voice profile
        voice_profile = None
        if request.voice_profile_id:
            voice_profile = await VoiceProfile.get_by_id(request.voice_profile_id)
            if not voice_profile or voice_profile.user_id != request.user_id:
                voice_profile = None

        # Use default profile if none specified
        if not voice_profile:
            voice_profile = await VoiceProfile.get_user_default_profile(request.user_id)

        # Prepare voice settings
        voice_settings = {
            "speech_rate": request.speech_rate,
            "pitch": request.pitch,
            "volume": request.volume,
            "emotional_tone": request.emotional_tone,
            "language": request.language,
            "audio_format": request.audio_format,
            "sample_rate": request.sample_rate,
            "quality": request.quality
        }

        # Override with voice profile settings if available
        if voice_profile:
            profile_config = voice_profile.get_provider_config()
            voice_settings.update({
                "voice_id": voice_profile.voice_id,
                "provider": voice_profile.provider.value,
                "speech_rate": voice_profile.speech_rate,
                "pitch": voice_profile.pitch,
                "volume": voice_profile.volume,
                "pronunciation_rules": voice_profile.pronunciation_rules,
                "custom_intonations": voice_profile.custom_intonations
            })

        # Optimize settings for senior users
        optimized_settings = optimize_voice_settings_for_seniors(
            voice_settings,
            current_user.accessibility_settings,
            current_user.age_group
        )

        # Preprocess text for senior users
        processed_text = preprocess_text_for_seniors(
            request.text,
            add_pauses=request.add_pauses,
            emphasize_key_words=request.emphasize_key_words,
            repeat_important_phrases=request.repeat_important_phrases,
            speaking_style=request.speaking_style
        )

        logger.info(f"Starting TTS synthesis for user {current_user.user_id}, text length: {len(processed_text)}")

        # Perform synthesis
        audio_data = await tts_service.synthesize_speech(
            text=processed_text,
            voice_id=optimized_settings.get("voice_id", "default"),
            emotional_tone=request.emotional_tone,
            voice_settings=optimized_settings,
            audio_format=request.audio_format
        )

        processing_time = (datetime.now(timezone.utc) - start_time).total_seconds() * 1000

        # Estimate audio duration (rough calculation)
        words_per_minute = 150 * optimized_settings.get("speech_rate", 1.0)
        word_count = len(request.text.split())
        audio_duration_ms = (word_count / words_per_minute) * 60 * 1000

        # Store audio data temporarily
        audio_filename = f"audio_{synthesis_id}.{request.audio_format}"
        audio_cache[synthesis_id] = {
            "data": audio_data,
            "filename": audio_filename,
            "created_at": datetime.now(timezone.utc),
            "user_id": current_user.user_id
        }

        # Update voice profile usage statistics
        if voice_profile:
            background_tasks.add_task(
                update_voice_profile_usage,
                voice_profile.profile_id,
                audio_duration_ms / 1000 / 60  # Convert to minutes
            )

        # Log synthesis to conversation session if provided
        if request.session_id:
            background_tasks.add_task(
                log_synthesis_to_session,
                request.session_id,
                current_user.user_id,
                request.text,
                request.emotional_tone,
                voice_profile.profile_id if voice_profile else None
            )

        logger.info(f"TTS synthesis completed for user {current_user.user_id}: {len(audio_data)} bytes, {processing_time:.1f}ms")

        return SynthesisResponse(
            success=True,
            audio_url=f"/api/v1/tts/audio/{synthesis_id}",
            voice_profile_id=voice_profile.profile_id if voice_profile else None,
            emotional_tone=request.emotional_tone,
            processing_time_ms=processing_time,
            audio_duration_ms=audio_duration_ms,
            file_size_bytes=len(audio_data),
            metadata={
                "synthesis_id": synthesis_id,
                "voice_provider": optimized_settings.get("provider"),
                "language": request.language,
                "text_length": len(request.text),
                "optimized_for_seniors": current_user.age_group == "senior",
                "cache_key": synthesis_id
            }
        )

    except Exception as e:
        logger.error(f"TTS synthesis failed for user {current_user.user_id}: {e}")
        processing_time = (datetime.now(timezone.utc) - start_time).total_seconds() * 1000

        return SynthesisResponse(
            success=False,
            processing_time_ms=processing_time,
            audio_duration_ms=0.0,
            file_size_bytes=0,
            metadata={"error": str(e)}
        )


@router.get("/audio/{synthesis_id}")
async def get_audio_file(
    synthesis_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve synthesized audio file

    - Returns audio data in appropriate format
    - Includes proper cache headers
    - Validates user permissions
    """
    try:
        # Check cache
        if synthesis_id not in audio_cache:
            raise HTTPException(status_code=404, detail="Audio file not found")

        cache_entry = audio_cache[synthesis_id]
        if cache_entry["user_id"] != current_user.user_id:
            raise HTTPException(status_code=403, detail="Access denied")

        # Check if cache entry is too old (24 hours)
        age = datetime.now(timezone.utc) - cache_entry["created_at"]
        if age.total_seconds() > 86400:  # 24 hours
            del audio_cache[synthesis_id]
            raise HTTPException(status_code=404, detail="Audio file expired")

        audio_data = cache_entry["data"]
        filename = cache_entry["filename"]

        # Determine content type
        content_type_map = {
            "mp3": "audio/mpeg",
            "wav": "audio/wav",
            "ogg": "audio/ogg",
            "flac": "audio/flac"
        }
        content_type = content_type_map.get(filename.split(".")[-1], "application/octet-stream")

        return Response(
            content=audio_data,
            media_type=content_type,
            headers={
                "Content-Disposition": f"attachment; filename={filename}",
                "Cache-Control": "public, max-age=86400",  # Cache for 24 hours
                "Content-Length": str(len(audio_data))
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving audio file {synthesis_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve audio file")


@router.get("/profiles", response_model=VoiceProfileResponse)
async def get_voice_profiles(current_user: User = Depends(get_current_user)):
    """
    Get user's available voice profiles

    - Returns all voice profiles for the user
    - Includes default profile indication
    - Shows profile characteristics
    """
    try:
        voice_profiles = await VoiceProfile.get_user_profiles(current_user.user_id)
        default_profile = await VoiceProfile.get_user_default_profile(current_user.user_id)

        profile_data = []
        for profile in voice_profiles:
            profile_data.append({
                "profile_id": profile.profile_id,
                "name": profile.name,
                "description": profile.description,
                "provider": profile.provider.value,
                "gender": profile.gender.value,
                "age": profile.age.value,
                "language": profile.language,
                "emotional_tones": [tone.value for tone in profile.supported_tones],
                "is_default": profile.is_default,
                "is_active": profile.is_active,
                "usage_count": profile.usage_count,
                "user_rating": profile.user_rating,
                "preview_available": True  # In production, check if preview audio exists
            })

        return VoiceProfileResponse(
            success=True,
            voice_profiles=profile_data,
            default_profile_id=default_profile.profile_id if default_profile else None
        )

    except Exception as e:
        logger.error(f"Failed to get voice profiles for user {current_user.user_id}: {e}")
        return VoiceProfileResponse(
            success=False,
            voice_profiles=[],
            default_profile_id=None
        )


@router.post("/preview/{profile_id}")
async def preview_voice_profile(
    profile_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Generate preview audio for voice profile

    - Creates short sample audio with selected voice
    - Demonstrates different emotional tones
    - Helps users choose appropriate voice
    """
    try:
        voice_profile = await VoiceProfile.get_by_id(profile_id)
        if not voice_profile or voice_profile.user_id != current_user.user_id:
            raise HTTPException(status_code=404, detail="Voice profile not found")

        # Sample text for preview
        sample_text = "안녕하세요! 만나서 반갑습니다. 이 목소리가 마음에 드시나요?"

        # Generate preview with different emotional tones
        preview_tasks = []
        for tone in [EmotionalTone.WARM, EmotionalTone.CHEERFUL, EmotionalTone.CALM]:
            if tone in voice_profile.supported_tones:
                task = tts_service.synthesize_speech(
                    text=sample_text,
                    voice_id=voice_profile.voice_id,
                    emotional_tone=tone.value,
                    voice_settings=voice_profile.get_provider_config(),
                    audio_format="mp3"
                )
                preview_tasks.append((tone.value, task))

        previews = {}
        for tone_name, task in preview_tasks:
            try:
                audio_data = await task
                preview_id = str(uuid.uuid4())
                audio_cache[preview_id] = {
                    "data": audio_data,
                    "filename": f"preview_{tone_name}_{preview_id}.mp3",
                    "created_at": datetime.now(timezone.utc),
                    "user_id": current_user.user_id
                }
                previews[tone_name] = {
                    "audio_url": f"/api/v1/tts/audio/{preview_id}",
                    "text": sample_text,
                    "tone": tone_name
                }
            except Exception as e:
                logger.error(f"Failed to generate preview for tone {tone_name}: {e}")

        return {
            "success": True,
            "profile_id": profile_id,
            "profile_name": voice_profile.name,
            "previews": previews
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Voice preview failed for profile {profile_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate voice preview")


@router.delete("/audio/cleanup")
async def cleanup_expired_audio():
    """Clean up expired audio files from cache"""
    try:
        current_time = datetime.now(timezone.utc)
        expired_keys = []

        for key, cache_entry in audio_cache.items():
            age = current_time - cache_entry["created_at"]
            if age.total_seconds() > 86400:  # 24 hours
                expired_keys.append(key)

        for key in expired_keys:
            del audio_cache[key]

        logger.info(f"Cleaned up {len(expired_keys)} expired audio files")

        return {
            "success": True,
            "cleaned_files": len(expired_keys),
            "remaining_files": len(audio_cache)
        }

    except Exception as e:
        logger.error(f"Audio cleanup failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to cleanup audio files")


@router.get("/health")
async def health_check():
    """Health check for TTS endpoint"""
    try:
        # Test TTS service availability
        is_healthy = await tts_service.health_check()

        return {
            "status": "healthy" if is_healthy else "unhealthy",
            "service": "text-to-speech",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "cached_audio_files": len(audio_cache)
        }
    except Exception as e:
        logger.error(f"TTS health check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "text-to-speech",
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }


async def update_voice_profile_usage(profile_id: str, minutes_used: float):
    """Update voice profile usage statistics"""
    try:
        voice_profile = await VoiceProfile.get_by_id(profile_id)
        if voice_profile:
            voice_profile.update_usage(minutes_used)
            await voice_profile.update_in_firebase()
            logger.debug(f"Updated voice profile usage: {profile_id}, +{minutes_used:.2f} minutes")
    except Exception as e:
        logger.error(f"Failed to update voice profile usage {profile_id}: {e}")


async def log_synthesis_to_session(
    session_id: str,
    user_id: str,
    text: str,
    emotional_tone: str,
    voice_profile_id: Optional[str]
):
    """Log TTS synthesis to conversation session"""
    try:
        session = await ConversationSession.get_by_id(session_id)
        if session and session.user_id == user_id:
            # Add assistant message metadata
            if session.messages:
                last_message = session.messages[-1]
                if last_message.role == MessageRole.ASSISTANT:
                    last_message.metadata.update({
                        "tts_synthesized": True,
                        "emotional_tone": emotional_tone,
                        "voice_profile_id": voice_profile_id
                    })
                    await session.update_in_firebase()
                    logger.debug(f"Logged TTS synthesis to session {session_id}")
    except Exception as e:
        logger.error(f"Failed to log TTS synthesis to session {session_id}: {e}")


# Background task to clean up expired audio files
async def periodic_audio_cleanup():
    """Periodic cleanup of expired audio files"""
    while True:
        try:
            current_time = datetime.now(timezone.utc)
            expired_keys = []

            for key, cache_entry in audio_cache.items():
                age = current_time - cache_entry["created_at"]
                if age.total_seconds() > 86400:  # 24 hours
                    expired_keys.append(key)

            for key in expired_keys:
                del audio_cache[key]

            if expired_keys:
                logger.info(f"Periodic cleanup: removed {len(expired_keys)} expired audio files")

        except Exception as e:
            logger.error(f"Error in periodic audio cleanup: {e}")

        # Run every 6 hours
        await asyncio.sleep(21600)


# Start background cleanup task
asyncio.create_task(periodic_audio_cleanup())