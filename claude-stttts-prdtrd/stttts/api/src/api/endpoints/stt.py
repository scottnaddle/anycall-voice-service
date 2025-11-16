"""
Speech-to-Text API endpoint for Anycall Voice Processing System

Handles audio transcription with Korean language support, noise reduction,
and real-time processing capabilities optimized for senior users.
"""

import os
import io
import uuid
import logging
from datetime import datetime, timezone
from typing import Dict, Optional, List, Any, Union
from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Depends, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import asyncio
import wave
import numpy as np
from google.cloud import speech
from google.oauth2 import service_account

from src.services.stt_service import STTService
from src.middleware.auth import get_current_user
from src.models.user import User
from src.models.conversation_session import ConversationSession, ConversationMessage, MessageRole
from src.middleware.rate_limiting import rate_limiter
from src.utils.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/api/v1/stt", tags=["speech-to-text"])

# Initialize STT service
stt_service = STTService()


class TranscriptionRequest(BaseModel):
    """Request model for audio transcription"""
    audio_format: str = Field(default="wav", pattern="^(wav|mp3|flac|ogg)$")
    language_code: str = Field(default="ko-KR", pattern="^[a-z]{2}-[A-Z]{2}$")
    enable_automatic_punctuation: bool = True
    enable_word_confidence: bool = True
    enable_word_time_offsets: bool = True
    max_alternatives: int = Field(default=1, ge=1, le=10)
    profanity_filter: bool = True
    enable_noise_reduction: bool = True
    sample_rate_hertz: Optional[int] = Field(None, ge=8000, le=48000)
    audio_channel_count: int = Field(default=1, ge=1, le=2)
    enable_separate_recognition_per_channel: bool = False
    speech_contexts: Optional[List[Dict[str, Any]]] = None

    class Config:
        schema_extra = {
            "example": {
                "audio_format": "wav",
                "language_code": "ko-KR",
                "enable_automatic_punctuation": True,
                "enable_word_confidence": True,
                "enable_noise_reduction": True,
                "sample_rate_hertz": 16000
            }
        }


class StreamingTranscriptionRequest(BaseModel):
    """Request model for streaming audio transcription"""
    session_id: str
    language_code: str = Field(default="ko-KR", pattern="^[a-z]{2}-[A-Z]{2}$")
    enable_automatic_punctuation: bool = True
    enable_interim_results: bool = True
    max_alternatives: int = Field(default=1, ge=1, le=3)
    enable_voice_activity_detection: bool = True
    voice_activity_timeout: int = Field(default=3000, ge=1000, le=10000)  # milliseconds

    class Config:
        schema_extra = {
            "example": {
                "session_id": "session_123",
                "language_code": "ko-KR",
                "enable_interim_results": True,
                "enable_voice_activity_detection": True
            }
        }


class TranscriptionResponse(BaseModel):
    """Response model for audio transcription"""
    success: bool
    transcription: str
    confidence: float
    language_detected: Optional[str] = None
    alternatives: List[Dict[str, Any]] = Field(default_factory=list)
    words: List[Dict[str, Any]] = Field(default_factory=list)
    processing_time_ms: float
    audio_duration_ms: float
    metadata: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "transcription": "안녕하세요 오늘 날씨가 어떤가요",
                "confidence": 0.95,
                "language_detected": "ko-KR",
                "processing_time_ms": 1200,
                "audio_duration_ms": 3000
            }
        }


class StreamingTranscriptionResponse(BaseModel):
    """Response model for streaming transcription"""
    session_id: str
    results: List[Dict[str, Any]]
    is_final: bool
    stability: float
    result_end_time: float
    speech_final: bool = False

    class Config:
        schema_extra = {
            "example": {
                "session_id": "session_123",
                "results": [{
                    "alternatives": [{
                        "transcript": "안녕하세요",
                        "confidence": 0.92,
                        "words": []
                    }],
                    "is_final": False,
                    "stability": 0.89
                }],
                "is_final": False,
                "stability": 0.89,
                "result_end_time": 2.5
            }
        }


# Store active streaming sessions
streaming_sessions: Dict[str, Dict[str, Any]] = {}


def validate_audio_file(file: UploadFile) -> bool:
    """Validate uploaded audio file"""
    # Check file size (max 25MB)
    if hasattr(file, 'size') and file.size > 25 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Audio file too large (max 25MB)")

    # Check file extension
    allowed_extensions = ['.wav', '.mp3', '.flac', '.ogg', '.m4a', '.webm']
    file_ext = os.path.splitext(file.filename)[1].lower()
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format. Allowed: {', '.join(allowed_extensions)}"
        )

    return True


def preprocess_audio(audio_data: bytes, target_sample_rate: int = 16000) -> bytes:
    """Preprocess audio data for STT"""
    try:
        # For WAV files, we can process directly
        if audio_data.startswith(b'RIFF'):
            # Read WAV file info
            with io.BytesIO(audio_data) as wav_io:
                with wave.open(wav_io, 'rb') as wav_file:
                    frames = wav_file.readframes(-1)
                    sample_width = wav_file.getsampwidth()
                    channels = wav_file.getnchannels()
                    framerate = wav_file.getframerate()

                # Convert to numpy array
                if sample_width == 1:
                    dtype = np.uint8
                elif sample_width == 2:
                    dtype = np.int16
                else:
                    dtype = np.int32

                audio_array = np.frombuffer(frames, dtype=dtype)

                # Convert to mono if stereo
                if channels > 1:
                    audio_array = audio_array.reshape(-1, channels).mean(axis=1).astype(dtype)

                # Resample if necessary
                if framerate != target_sample_rate:
                    # Simple resampling (for production, use librosa or similar)
                    resampling_factor = target_sample_rate / framerate
                    audio_length = int(len(audio_array) * resampling_factor)
                    audio_array = np.interp(
                        np.linspace(0, len(audio_array) - 1, audio_length),
                        np.arange(len(audio_array)),
                        audio_array
                    ).astype(dtype)

                # Convert back to bytes
                processed_frames = audio_array.tobytes()

                # Create new WAV file
                with io.BytesIO() as output_io:
                    with wave.open(output_io, 'wb') as output_wav:
                        output_wav.setnchannels(1)  # Mono
                        output_wav.setsampwidth(sample_width)
                        output_wav.setframerate(target_sample_rate)
                        output_wav.writeframes(processed_frames)

                    return output_io.getvalue()
        else:
            # For other formats, return as-is (they'll be processed by the STT service)
            return audio_data

    except Exception as e:
        logger.error(f"Audio preprocessing failed: {e}")
        # Return original data if preprocessing fails
        return audio_data


@router.post("/transcribe", response_model=TranscriptionResponse)
async def transcribe_audio(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    request: TranscriptionRequest = Form(),
    current_user: User = Depends(get_current_user),
    session_id: Optional[str] = Form(None)
):
    """
    Transcribe audio file to text with Korean language support

    - Supports WAV, MP3, FLAC, OGG formats
    - Optimized for Korean speech recognition
    - Includes noise reduction and confidence scoring
    - Maximum file size: 25MB
    """
    start_time = datetime.now(timezone.utc)

    try:
        # Validate audio file
        validate_audio_file(file)

        # Read audio data
        audio_data = await file.read()
        if not audio_data:
            raise HTTPException(status_code=400, detail="Empty audio file")

        # Preprocess audio
        processed_audio = preprocess_audio(audio_data, request.sample_rate_hertz or 16000)

        # Perform transcription
        logger.info(f"Starting transcription for user {current_user.user_id}, file: {file.filename}")

        transcription_result = await stt_service.transcribe_audio(
            audio_data=processed_audio,
            language_code=request.language_code,
            enable_automatic_punctuation=request.enable_automatic_punctuation,
            enable_word_confidence=request.enable_word_confidence,
            enable_word_time_offsets=request.enable_word_time_offsets,
            max_alternatives=request.max_alternatives,
            profanity_filter=request.profanity_filter,
            enable_noise_reduction=request.enable_noise_reduction,
            sample_rate_hertz=request.sample_rate_hertz,
            audio_channel_count=request.audio_channel_count,
            speech_contexts=request.speech_contexts
        )

        processing_time = (datetime.now(timezone.utc) - start_time).total_seconds() * 1000

        # Calculate audio duration (estimate from file size and sample rate)
        audio_duration_ms = len(processed_audio) / (request.sample_rate_hertz or 16000) * 1000 / 2  # Rough estimate

        # Create response
        response = TranscriptionResponse(
            success=True,
            transcription=transcription_result.text,
            confidence=transcription_result.confidence,
            language_detected=getattr(transcription_result, 'language_code', request.language_code),
            alternatives=getattr(transcription_result, 'alternatives', []),
            words=getattr(transcription_result, 'words', []),
            processing_time_ms=processing_time,
            audio_duration_ms=audio_duration_ms,
            metadata={
                "file_name": file.filename,
                "file_size": len(audio_data),
                "audio_format": request.audio_format,
                "user_id": current_user.user_id,
                "session_id": session_id,
                "timestamp": start_time.isoformat()
            }
        )

        # Log transcription to conversation session if provided
        if session_id and transcription_result.text:
            background_tasks.add_task(
                log_transcription_to_session,
                session_id,
                current_user.user_id,
                transcription_result.text,
                transcription_result.confidence
            )

        logger.info(f"Transcription completed for user {current_user.user_id}: '{transcription_result.text}' (confidence: {transcription_result.confidence:.2f})")

        return response

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Transcription failed for user {current_user.user_id}: {e}")
        return TranscriptionResponse(
            success=False,
            transcription="",
            confidence=0.0,
            processing_time_ms=(datetime.now(timezone.utc) - start_time).total_seconds() * 1000,
            audio_duration_ms=0.0,
            metadata={"error": str(e)}
        )


@router.post("/transcribe/streaming", response_model=StreamingTranscriptionResponse)
async def start_streaming_transcription(
    request: StreamingTranscriptionRequest,
    current_user: User = Depends(get_current_user)
):
    """
    Start streaming audio transcription session

    - Supports real-time transcription
    - Provides interim and final results
    - Optimized for conversational Korean
    """
    try:
        # Validate session ID
        if not request.session_id:
            raise HTTPException(status_code=400, detail="Session ID is required")

        # Check if session already exists
        if request.session_id in streaming_sessions:
            logger.warning(f"Streaming session {request.session_id} already exists for user {current_user.user_id}")
            # Clean up existing session
            await cleanup_streaming_session(request.session_id)

        # Create streaming configuration
        streaming_config = {
            "config": {
                "encoding": speech.RecognitionConfig.AudioEncoding.LINEAR16,
                "sample_rate_hertz": 16000,
                "language_code": request.language_code,
                "enable_automatic_punctuation": request.enable_automatic_punctuation,
                "enable_word_confidence": True,
                "enable_word_time_offsets": True,
                "max_alternatives": request.max_alternatives,
                "profanity_filter": True,
                "speech_contexts": [
                    {
                        "phrases": [
                            "안녕하세요", "감사합니다", "사랑합니다", "도와주세요",
                            "병원", "약국", "경찰서", "소방서", "119", "112"
                        ],
                        "boost": 10.0
                    }
                ]
            },
            "interim_results": request.enable_interim_results,
            "voice_activity_timeout": {
                "speech_start_timeout": 3000,
                "speech_end_timeout": request.voice_activity_timeout
            }
        }

        # Initialize streaming session
        streaming_sessions[request.session_id] = {
            "user_id": current_user.user_id,
            "config": streaming_config,
            "created_at": datetime.now(timezone.utc),
            "last_activity": datetime.now(timezone.utc),
            "client": None,
            "responses": []
        }

        logger.info(f"Started streaming transcription session {request.session_id} for user {current_user.user_id}")

        return StreamingTranscriptionResponse(
            session_id=request.session_id,
            results=[],
            is_final=False,
            stability=1.0,
            result_end_time=0.0,
            speech_final=False
        )

    except Exception as e:
        logger.error(f"Failed to start streaming session for user {current_user.user_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to start streaming session: {str(e)}")


@router.post("/transcribe/streaming/{session_id}/audio")
async def stream_audio_chunk(
    session_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    """
    Stream audio chunk for transcription

    - Accepts audio chunks in real-time
    - Returns partial transcription results
    - Maintains conversation context
    """
    try:
        # Validate session
        if session_id not in streaming_sessions:
            raise HTTPException(status_code=404, detail="Streaming session not found")

        session = streaming_sessions[session_id]
        if session["user_id"] != current_user.user_id:
            raise HTTPException(status_code=403, detail="Access denied")

        # Update last activity
        session["last_activity"] = datetime.now(timezone.utc)

        # Read audio chunk
        audio_chunk = await file.read()
        if not audio_chunk:
            raise HTTPException(status_code=400, detail="Empty audio chunk")

        # Process audio chunk
        # This is a simplified implementation - in production, you'd use Google's streaming client
        transcription_result = await stt_service.transcribe_audio_streaming(
            audio_chunk,
            session["config"]
        )

        # Store response
        session["responses"].append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "result": transcription_result
        })

        return StreamingTranscriptionResponse(
            session_id=session_id,
            results=[transcription_result] if transcription_result else [],
            is_final=getattr(transcription_result, 'is_final', False),
            stability=getattr(transcription_result, 'stability', 0.0),
            result_end_time=getattr(transcription_result, 'result_end_time', 0.0),
            speech_final=getattr(transcription_result, 'speech_final', False)
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing audio chunk for session {session_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Error processing audio: {str(e)}")


@router.delete("/transcribe/streaming/{session_id}")
async def end_streaming_transcription(
    session_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    End streaming transcription session

    - Cleans up session resources
    - Returns final transcription summary
    """
    try:
        # Validate session
        if session_id not in streaming_sessions:
            raise HTTPException(status_code=404, detail="Streaming session not found")

        session = streaming_sessions[session_id]
        if session["user_id"] != current_user.user_id:
            raise HTTPException(status_code=403, detail="Access denied")

        # Get session summary
        session_duration = (datetime.now(timezone.utc) - session["created_at"]).total_seconds()
        total_responses = len(session["responses"])

        # Clean up session
        await cleanup_streaming_session(session_id)

        logger.info(f"Ended streaming session {session_id} for user {current_user.user_id} (duration: {session_duration:.1f}s, responses: {total_responses})")

        return {
            "success": True,
            "session_id": session_id,
            "session_duration_seconds": session_duration,
            "total_responses": total_responses,
            "ended_at": datetime.now(timezone.utc).isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error ending streaming session {session_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Error ending session: {str(e)}")


@router.get("/languages")
async def get_supported_languages():
    """
    Get list of supported languages for transcription

    Returns all supported language codes with display names
    """
    languages = [
        {"code": "ko-KR", "name": "Korean (South Korea)", "recommended": True},
        {"code": "en-US", "name": "English (United States)", "recommended": False},
        {"code": "ja-JP", "name": "Japanese (Japan)", "recommended": False},
        {"code": "zh-CN", "name": "Chinese (Simplified)", "recommended": False},
        {"code": "zh-TW", "name": "Chinese (Traditional)", "recommended": False},
        {"code": "es-ES", "name": "Spanish (Spain)", "recommended": False},
        {"code": "fr-FR", "name": "French (France)", "recommended": False},
        {"code": "de-DE", "name": "German (Germany)", "recommended": False},
        {"code": "ru-RU", "name": "Russian (Russia)", "recommended": False},
        {"code": "pt-BR", "name": "Portuguese (Brazil)", "recommended": False}
    ]

    return {"languages": languages}


@router.get("/health")
async def health_check():
    """Health check for STT endpoint"""
    try:
        # Test STT service availability
        is_healthy = await stt_service.health_check()

        return {
            "status": "healthy" if is_healthy else "unhealthy",
            "service": "speech-to-text",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "active_streaming_sessions": len(streaming_sessions)
        }
    except Exception as e:
        logger.error(f"STT health check failed: {e}")
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "service": "speech-to-text",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        )


async def log_transcription_to_session(
    session_id: str,
    user_id: str,
    transcription: str,
    confidence: float
):
    """
    Log transcription result to conversation session
    This runs in background to avoid blocking the response
    """
    try:
        # Get conversation session
        session = await ConversationSession.get_by_id(session_id)
        if session and session.user_id == user_id:
            # Add user message to conversation
            session.add_message(
                role=MessageRole.USER,
                content=transcription,
                confidence_score=confidence,
                metadata={"source": "stt_api"}
            )

            # Update session
            await session.update_in_firebase()
            logger.debug(f"Logged transcription to session {session_id}")

    except Exception as e:
        logger.error(f"Failed to log transcription to session {session_id}: {e}")


async def cleanup_streaming_session(session_id: str):
    """Clean up streaming session resources"""
    try:
        if session_id in streaming_sessions:
            session = streaming_sessions[session_id]

            # Close streaming client if exists
            if session.get("client"):
                try:
                    await session["client"].close()
                except:
                    pass

            # Remove from active sessions
            del streaming_sessions[session_id]

    except Exception as e:
        logger.error(f"Error cleaning up streaming session {session_id}: {e}")


# Background task to clean up expired streaming sessions
async def cleanup_expired_sessions():
    """Clean up streaming sessions that have been inactive for too long"""
    while True:
        try:
            current_time = datetime.now(timezone.utc)
            expired_sessions = []

            for session_id, session in streaming_sessions.items():
                # Remove sessions inactive for more than 30 minutes
                if (current_time - session["last_activity"]).total_seconds() > 1800:
                    expired_sessions.append(session_id)

            for session_id in expired_sessions:
                await cleanup_streaming_session(session_id)
                logger.info(f"Cleaned up expired streaming session {session_id}")

        except Exception as e:
            logger.error(f"Error in session cleanup task: {e}")

        # Run every 5 minutes
        await asyncio.sleep(300)


# Start background cleanup task
asyncio.create_task(cleanup_expired_sessions())