"""
Main API Router for Anycall Voice Processing System

Integrates all API endpoints with proper middleware, error handling,
and service coordination for the complete voice conversation platform.
"""

import os
import logging
from datetime import datetime, timezone
from typing import Dict, Optional, List, Any
from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import asyncio
import uuid

# Load configuration first
from src.config import config

from src.api.endpoints import stt, chat, tts
from src.middleware.auth import get_current_user
from src.middleware.error_handling import setup_error_handlers
from src.middleware.rate_limiting import rate_limiter
from src.models.user import User
from src.services.firebase_service import firebase_service
from src.services.audio_streaming_service import streaming_service
from src.utils.logging import get_logger

logger = get_logger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Anycall Voice Processing API",
    description="AI-powered voice conversation platform optimized for senior users",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Security
security = HTTPBearer()

# Configure CORS
allowed_origins = [
    "http://localhost:3000",  # React dev server
    "http://localhost:8080",  # Android emulator
    "https://anycall.app",    # Production domain
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Add compression middleware
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Setup error handlers
setup_error_handlers(app)

# Include API routers
app.include_router(stt.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1")
app.include_router(tts.router, prefix="/api/v1")


@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    logger.info("Starting Anycall Voice Processing API...")

    try:
        # Firebase service is already initialized in __init__
        logger.info("Firebase service initialized")

        # Start background cleanup tasks
        asyncio.create_task(streaming_service.start_cleanup_task())
        logger.info("Background cleanup tasks started")

        # Log startup
        logger.info("Anycall Voice Processing API started successfully")

    except Exception as e:
        logger.error(f"Failed to startup API: {e}")
        raise


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Shutting down Anycall Voice Processing API...")

    try:
        # Close all active streaming sessions
        for session_id in list(streaming_service.active_sessions.keys()):
            await streaming_service.close_session(session_id)

        logger.info("Anycall Voice Processing API shut down successfully")

    except Exception as e:
        logger.error(f"Error during shutdown: {e}")


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "Anycall Voice Processing API",
        "version": "1.0.0",
        "status": "operational",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "endpoints": {
            "speech_to_text": "/api/v1/stt",
            "chat": "/api/v1/chat",
            "text_to_speech": "/api/v1/tts",
            "health": "/api/v1/health",
            "docs": "/docs"
        }
    }


@app.get("/api/v1/health")
async def health_check():
    """Comprehensive health check for all services"""
    health_status = {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "services": {},
        "version": "1.0.0"
    }

    # Check individual services
    services = [
        ("stt", stt.health_check),
        ("chat", chat.health_check),
        ("tts", tts.health_check)
    ]

    overall_healthy = True
    for service_name, health_func in services:
        try:
            result = await health_func()
            health_status["services"][service_name] = result
            if result.get("status") != "healthy":
                overall_healthy = False
        except Exception as e:
            health_status["services"][service_name] = {
                "status": "unhealthy",
                "error": str(e)
            }
            overall_healthy = False

    # Check streaming service
    try:
        streaming_health = {
            "status": "healthy",
            "active_sessions": len(streaming_service.active_sessions),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        health_status["services"]["streaming"] = streaming_health
    except Exception as e:
        health_status["services"]["streaming"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        overall_healthy = False

    # Check Firebase connection
    try:
        # Simple connectivity test
        await firebase_service.health_check()
        health_status["services"]["firebase"] = {
            "status": "healthy",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    except Exception as e:
        health_status["services"]["firebase"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        overall_healthy = False

    # Set overall status
    health_status["status"] = "healthy" if overall_healthy else "degraded"

    status_code = 200 if overall_healthy else 503
    return JSONResponse(content=health_status, status_code=status_code)


@app.get("/api/v1/status")
async def get_system_status():
    """Get detailed system status"""
    try:
        # Get streaming session stats
        streaming_stats = []
        for session_id, session in streaming_service.active_sessions.items():
            stats = await streaming_service.get_session_stats(session_id)
            if stats:
                streaming_stats.append(stats)

        return {
            "system": {
                "status": "operational",
                "uptime": "N/A",  # Could track actual uptime
                "version": "1.0.0",
                "environment": os.getenv("ENVIRONMENT", "development")
            },
            "services": {
                "active_streaming_sessions": len(streaming_service.active_sessions),
                "total_processed_chunks": sum(s.total_chunks for s in streaming_service.active_sessions.values()),
                "memory_usage": "N/A"  # Could add actual memory monitoring
            },
            "streaming_sessions": streaming_stats[:10],  # Limit to 10 most recent
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

    except Exception as e:
        logger.error(f"Error getting system status: {e}")
        raise HTTPException(status_code=500, detail="Failed to get system status")


@app.get("/api/v1/user/profile")
async def get_user_profile(current_user: User = Depends(get_current_user)):
    """Get current user profile with sensitive data filtered"""
    try:
        return {
            "success": True,
            "user": {
                "user_id": current_user.user_id,
                "username": current_user.username,
                "full_name": current_user.full_name,
                "email": current_user.email,
                "age_group": current_user.age_group,
                "preferred_language": current_user.preferred_language,
                "voice_settings": current_user.voice_settings,
                "accessibility_settings": current_user.accessibility_settings,
                "total_conversations": current_user.total_conversations,
                "total_minutes_spent": current_user.total_minutes_spent,
                "last_conversation_date": current_user.last_conversation_date.isoformat() if current_user.last_conversation_date else None,
                "created_at": current_user.created_at.isoformat(),
                "last_login": current_user.last_login.isoformat() if current_user.last_login else None
            }
        }

    except Exception as e:
        logger.error(f"Error getting user profile: {e}")
        raise HTTPException(status_code=500, detail="Failed to get user profile")


@app.post("/api/v1/user/preferences")
async def update_user_preferences(
    preferences: Dict[str, Any],
    current_user: User = Depends(get_current_user)
):
    """Update user preferences"""
    try:
        # Update voice settings
        if "voice_settings" in preferences:
            current_user.update_voice_settings(**preferences["voice_settings"])

        # Update accessibility settings
        if "accessibility_settings" in preferences:
            current_user.update_accessibility_settings(**preferences["accessibility_settings"])

        # Save to Firebase
        await current_user.update_in_firebase()

        return {
            "success": True,
            "message": "Preferences updated successfully",
            "updated_at": datetime.now(timezone.utc).isoformat()
        }

    except Exception as e:
        logger.error(f"Error updating user preferences: {e}")
        raise HTTPException(status_code=500, detail="Failed to update preferences")


@app.get("/api/v1/analytics/usage")
async def get_usage_analytics(
    current_user: User = Depends(get_current_user),
    days: int = 30
):
    """Get user usage analytics"""
    try:
        # This would typically query analytics data from database
        # For now, return basic statistics from user model
        return {
            "success": True,
            "period_days": days,
            "usage": {
                "total_conversations": current_user.total_conversations,
                "total_minutes_spent": current_user.total_minutes_spent,
                "average_conversation_length": (
                    current_user.total_minutes_spent / max(current_user.total_conversations, 1)
                ),
                "last_conversation_date": current_user.last_conversation_date.isoformat() if current_user.last_conversation_date else None,
                "favorite_voice_settings": current_user.voice_settings,
                "accessibility_features_used": len([k for k, v in current_user.accessibility_settings.items() if v])
            },
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

    except Exception as e:
        logger.error(f"Error getting usage analytics: {e}")
        raise HTTPException(status_code=500, detail="Failed to get analytics")


@app.post("/api/v1/streaming/start")
async def start_audio_streaming(
    current_user: User = Depends(get_current_user),
    sample_rate: int = 16000,
    channels: int = 1,
    chunk_duration_ms: int = 100,
    vad_enabled: bool = True
):
    """Start audio streaming session"""
    try:
        session = await streaming_service.create_streaming_session(
            user_id=current_user.user_id,
            sample_rate=sample_rate,
            channels=channels,
            chunk_duration_ms=chunk_duration_ms,
            vad_enabled=vad_enabled
        )

        return {
            "success": True,
            "session_id": session.session_id,
            "sample_rate": session.sample_rate,
            "channels": session.channels,
            "chunk_duration_ms": session.chunk_duration_ms,
            "vad_enabled": session.vad_enabled,
            "created_at": session.created_at.isoformat()
        }

    except Exception as e:
        logger.error(f"Error starting audio streaming: {e}")
        raise HTTPException(status_code=500, detail="Failed to start streaming")


@app.post("/api/v1/streaming/{session_id}/audio")
async def stream_audio_chunk(
    session_id: str,
    request: Request,
    current_user: User = Depends(get_current_user)
):
    """Stream audio chunk to existing session"""
    try:
        # Read raw audio data from request body
        audio_data = await request.body()

        if not audio_data:
            raise HTTPException(status_code=400, detail="No audio data provided")

        # Process chunk
        chunk = await streaming_service.process_audio_chunk(
            session_id=session_id,
            audio_data=audio_data,
            format="pcm_16"  # Default format
        )

        if not chunk:
            raise HTTPException(status_code=404, detail="Session not found")

        return {
            "success": True,
            "chunk_id": chunk.chunk_id,
            "timestamp": chunk.timestamp.isoformat(),
            "duration_ms": chunk.duration_ms,
            "is_speech": chunk.is_speech,
            "energy_level": chunk.energy_level,
            "vad_confidence": chunk.metadata.get("vad_result", {}).get("confidence", 0.0)
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error streaming audio chunk: {e}")
        raise HTTPException(status_code=500, detail="Failed to process audio chunk")


@app.delete("/api/v1/streaming/{session_id}")
async def end_audio_streaming(
    session_id: str,
    current_user: User = Depends(get_current_user)
):
    """End audio streaming session"""
    try:
        success = await streaming_service.close_session(session_id)

        if not success:
            raise HTTPException(status_code=404, detail="Session not found")

        return {
            "success": True,
            "session_id": session_id,
            "ended_at": datetime.now(timezone.utc).isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error ending audio streaming: {e}")
        raise HTTPException(status_code=500, detail="Failed to end streaming")


@app.get("/api/v1/streaming/{session_id}/stats")
async def get_streaming_stats(
    session_id: str,
    current_user: User = Depends(get_current_user)
):
    """Get streaming session statistics"""
    try:
        stats = await streaming_service.get_session_stats(session_id)

        if not stats:
            raise HTTPException(status_code=404, detail="Session not found")

        return {
            "success": True,
            "stats": stats
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting streaming stats: {e}")
        raise HTTPException(status_code=500, detail="Failed to get session stats")


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)

    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "Internal server error",
            "message": "An unexpected error occurred. Please try again later.",
            "request_id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    )


# Add rate limiting to sensitive endpoints
@app.middleware("http")
async def add_rate_limit_headers(request: Request, call_next):
    """Add rate limiting headers"""
    response = await call_next(request)

    # Add rate limit headers if available
    if hasattr(rate_limiter, 'get_remaining_requests'):
        remaining = rate_limiter.get_remaining_requests(request)
        response.headers["X-RateLimit-Remaining"] = str(remaining)

    return response


if __name__ == "__main__":
    import uvicorn

    # Configuration
    config = {
        "host": "0.0.0.0",
        "port": int(os.getenv("PORT", 8000)),
        "log_level": os.getenv("LOG_LEVEL", "info").lower(),
        "reload": os.getenv("ENVIRONMENT", "development") == "development",
        "access_log": True
    }

    logger.info(f"Starting server with config: {config}")
    uvicorn.run(app, **config)