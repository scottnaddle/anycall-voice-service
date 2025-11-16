"""
Environment utilities for Anycall Voice Processing System

Provides helper functions for environment variable management.
"""

import os
from typing import Optional

def get_env_var(key: str, default: Optional[str] = None) -> Optional[str]:
    """Get environment variable with optional default value"""
    return os.getenv(key, default)

def get_bool_env_var(key: str, default: bool = False) -> bool:
    """Get boolean environment variable"""
    value = os.getenv(key, "").lower()
    return value in ("true", "1", "yes", "on")

def get_int_env_var(key: str, default: int = 0) -> int:
    """Get integer environment variable"""
    try:
        return int(os.getenv(key, str(default)))
    except (ValueError, TypeError):
        return default

def get_float_env_var(key: str, default: float = 0.0) -> float:
    """Get float environment variable"""
    try:
        return float(os.getenv(key, str(default)))
    except (ValueError, TypeError):
        return default

def is_development_mode() -> bool:
    """Check if running in development mode"""
    return get_bool_env_var("DEVELOPMENT_MODE", True)

def is_debug_mode() -> bool:
    """Check if debug mode is enabled"""
    return get_bool_env_var("DEBUG", True)

def get_api_host() -> str:
    """Get API host"""
    return get_env_var("API_HOST", "0.0.0.0")

def get_api_port() -> int:
    """Get API port"""
    return get_int_env_var("API_PORT", 8000)