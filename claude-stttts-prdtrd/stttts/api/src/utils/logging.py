"""
Logging configuration for Anycall Voice Processing System

Provides centralized logging setup with structured logging support.
"""

import logging
import sys
from typing import Any, Dict
from datetime import datetime

# Configure basic logging for development
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

def get_logger(name: str) -> logging.Logger:
    """Get logger instance for specified module"""
    return logging.getLogger(name)

def setup_logging():
    """Setup structured logging configuration"""
    logger = logging.getLogger("anycall")
    logger.setLevel(logging.INFO)

    # Create console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)

    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    console_handler.setFormatter(formatter)

    # Add handler to logger
    if not logger.handlers:
        logger.addHandler(console_handler)

    return logger

# Initialize logging on module import
setup_logging()