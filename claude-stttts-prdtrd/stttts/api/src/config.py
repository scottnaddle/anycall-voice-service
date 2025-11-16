"""
Configuration management for Anycall Voice Processing System
"""

import os
from pathlib import Path
from typing import Optional

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    # Try to load .env from multiple possible locations
    env_files = [
        Path(__file__).parent.parent.parent / ".env",
        Path(__file__).parent.parent / ".env",
        Path(".env")
    ]

    for env_file in env_files:
        if env_file.exists():
            load_dotenv(env_file)
            print(f"Loaded environment from: {env_file}")
            break
    else:
        print("No .env file found, using environment variables")
except ImportError:
    print("python-dotenv not installed, using environment variables")

# Configuration constants
class Config:
    # API Configuration
    API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
    API_PORT: int = int(os.getenv("API_PORT", "8000"))

    # Mock Services
    USE_MOCK_SERVICES: bool = os.getenv("USE_MOCK_SERVICES", "false").lower() == "true"
    MOCK_STT_RESPONSES: bool = os.getenv("MOCK_STT_RESPONSES", "false").lower() == "true"
    MOCK_LLM_RESPONSES: bool = os.getenv("MOCK_LLM_RESPONSES", "false").lower() == "true"
    MOCK_TTS_RESPONSES: bool = os.getenv("MOCK_TTS_RESPONSES", "false").lower() == "true"

    # Security
    JWT_SECRET_KEY: Optional[str] = os.getenv("JWT_SECRET_KEY")
    ENCRYPTION_KEY: Optional[str] = os.getenv("ENCRYPTION_KEY")

    # Development
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"
    DEVELOPMENT_MODE: bool = os.getenv("DEVELOPMENT_MODE", "false").lower() == "true"

    # Firebase
    FIREBASE_PROJECT_ID: Optional[str] = os.getenv("FIREBASE_PROJECT_ID")
    FIREBASE_PRIVATE_KEY_PATH: Optional[str] = os.getenv("FIREBASE_PRIVATE_KEY_PATH")

    # API Keys
    GOOGLE_SPEECH_API_KEY: Optional[str] = os.getenv("GOOGLE_SPEECH_API_KEY")
    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY")
    ELEVENLABS_API_KEY: Optional[str] = os.getenv("ELEVENLABS_API_KEY")

# Create global config instance
config = Config()

# Print configuration status
print(f"Configuration loaded:")
print(f"  - Mock Services: {config.USE_MOCK_SERVICES}")
print(f"  - Development Mode: {config.DEVELOPMENT_MODE}")
print(f"  - Debug: {config.DEBUG}")