"""
Anycall AI Voice Service - FastAPI Backend
Senior-focused AI voice companion service
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from src.api.endpoints import stt, chat, tts, profile, emergency, feedback
from src.middleware.auth import AuthMiddleware
from src.middleware.encryption import EncryptionMiddleware
from src.middleware.error_handling import ErrorHandlingMiddleware

# Initialize FastAPI app
app = FastAPI(
    title="Anycall AI Voice Service API",
    description="Senior-focused AI voice companion service",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add custom middleware
app.add_middleware(ErrorHandlingMiddleware)
app.add_middleware(EncryptionMiddleware)
app.add_middleware(AuthMiddleware)

# Include API routers
app.include_router(stt.router, prefix="/api/stt", tags=["Voice Processing"])
app.include_router(chat.router, prefix="/api/chat", tags=["Conversation"])
app.include_router(tts.router, prefix="/api/tts", tags=["Voice Processing"])
app.include_router(profile.router, prefix="/api/profile", tags=["User Management"])
app.include_router(emergency.router, prefix="/api/emergency", tags=["Emergency Services"])
app.include_router(feedback.router, prefix="/api/feedback", tags=["User Experience"])

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "anycall-voice-api",
        "version": "1.0.0"
    }

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Anycall AI Voice Service API",
        "docs": "/docs",
        "health": "/health"
    }

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )