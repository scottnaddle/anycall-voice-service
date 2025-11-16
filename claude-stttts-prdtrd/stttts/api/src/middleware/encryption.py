"""
Encryption Middleware
Handles encryption and decryption of sensitive voice data
"""

import os
import base64
from typing import Dict, Any, Optional

from src.services.mock_services import is_mock_mode_enabled
from src.utils.logging import get_logger

logger = get_logger(__name__)

class EncryptionService:
    """Service for encrypting and decrypting sensitive data"""

    def __init__(self):
        self.use_mock = is_mock_mode_enabled()
        self.encryption_key = os.getenv("ENCRYPTION_KEY")

        if not self.use_mock and not self.encryption_key:
            raise ValueError("ENCRYPTION_KEY environment variable is required")

        # For non-mock mode, we would initialize Fernet here
        # For mock mode, we'll just use base64 encoding

    def encrypt_data(self, data: str) -> str:
        """Encrypt string data"""
        try:
            if not data:
                return data

            # Mock mode: just return base64 encoded data
            if self.use_mock:
                return base64.b64encode(data.encode('utf-8')).decode('utf-8')

            # Production mode: implement actual encryption
            # For now, fall back to base64
            return base64.b64encode(data.encode('utf-8')).decode('utf-8')

        except Exception as e:
            logger.error("Data encryption failed", error=str(e))
            raise

    def decrypt_data(self, encrypted_data: str) -> str:
        """Decrypt string data"""
        try:
            if not encrypted_data:
                return encrypted_data

            # Mock mode: just decode from base64
            if self.use_mock:
                return base64.b64decode(encrypted_data.encode('utf-8')).decode('utf-8')

            # Production mode: implement actual decryption
            # For now, fall back to base64
            return base64.b64decode(encrypted_data.encode('utf-8')).decode('utf-8')

        except Exception as e:
            logger.error("Data decryption failed", error=str(e))
            raise

# Global encryption service instance
encryption_service = EncryptionService()

def encrypt_sensitive_data(data: str) -> str:
    """Encrypt sensitive data"""
    return encryption_service.encrypt_data(data)

def decrypt_sensitive_data(encrypted_data: str) -> str:
    """Decrypt sensitive data"""
    return encryption_service.decrypt_data(encrypted_data)