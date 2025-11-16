"""
JWT Authentication Middleware
Handles authentication and authorization for API requests
"""

import os
import jwt
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from fastapi import HTTPException, Security, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from src.services.mock_services import is_mock_mode_enabled
from src.utils.logging import get_logger

logger = get_logger(__name__)

# Security scheme
security = HTTPBearer(auto_error=False)

class AuthService:
    """JWT authentication service"""

    def __init__(self):
        self.use_mock = is_mock_mode_enabled()
        self.secret_key = os.getenv("JWT_SECRET_KEY")
        self.algorithm = "HS256"
        self.token_expiry_minutes = 60 * 24  # 24 hours

        if not self.use_mock and not self.secret_key:
            raise ValueError("JWT_SECRET_KEY environment variable is required")

    def create_access_token(self, user_id: str, additional_claims: Optional[Dict[str, Any]] = None) -> str:
        """Create a JWT access token"""
        try:
            now = datetime.utcnow()
            expires_delta = timedelta(minutes=self.token_expiry_minutes)
            expires_at = now + expires_delta

            # Standard claims
            payload = {
                "sub": user_id,
                "iat": now,
                "exp": expires_at,
                "type": "access"
            }

            # Add additional claims if provided
            if additional_claims:
                payload.update(additional_claims)

            token = jwt.encode(payload, self.secret_key, algorithm=self.algorithm)

            logger.info("Access token created", user_id=user_id, expires_at=expires_at.isoformat())
            return token

        except Exception as e:
            logger.error("Failed to create access token", user_id=user_id, error=str(e))
            raise

    def verify_token(self, token: str) -> Dict[str, Any]:
        """Verify and decode JWT token"""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])

            # Check token type
            if payload.get("type") != "access":
                raise ValueError("Invalid token type")

            # Check expiration (handled by jwt.decode, but explicit check for clarity)
            exp = payload.get("exp")
            if exp and datetime.utcnow() > datetime.fromtimestamp(exp):
                raise ValueError("Token has expired")

            logger.info("Token verified successfully", user_id=payload.get("sub"))
            return payload

        except jwt.ExpiredSignatureError:
            logger.warning("Token expired")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has expired",
                headers={"WWW-Authenticate": "Bearer"},
            )
        except jwt.InvalidTokenError as e:
            logger.warning("Invalid token", error=str(e))
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
        except Exception as e:
            logger.error("Token verification failed", error=str(e))
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication failed",
                headers={"WWW-Authenticate": "Bearer"},
            )

    def create_refresh_token(self, user_id: str) -> str:
        """Create a JWT refresh token"""
        try:
            now = datetime.utcnow()
            expires_delta = timedelta(days=30)  # 30 days
            expires_at = now + expires_delta

            payload = {
                "sub": user_id,
                "iat": now,
                "exp": expires_at,
                "type": "refresh"
            }

            token = jwt.encode(payload, self.secret_key, algorithm=self.algorithm)

            logger.info("Refresh token created", user_id=user_id, expires_at=expires_at.isoformat())
            return token

        except Exception as e:
            logger.error("Failed to create refresh token", user_id=user_id, error=str(e))
            raise

    def refresh_access_token(self, refresh_token: str) -> str:
        """Create new access token from refresh token"""
        try:
            payload = self.verify_token(refresh_token)

            # Check if it's a refresh token
            if payload.get("type") != "refresh":
                raise ValueError("Invalid refresh token")

            user_id = payload["sub"]
            return self.create_access_token(user_id)

        except Exception as e:
            logger.error("Failed to refresh access token", error=str(e))
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token",
                headers={"WWW-Authenticate": "Bearer"},
            )

# Global auth service instance
auth_service = AuthService()

async def get_current_user(credentials: Optional[HTTPAuthorizationCredentials] = Security(security)) -> str:
    """Get current authenticated user ID from JWT token"""

    # Mock mode: return a default test user
    if auth_service.use_mock:
        logger.info("Mock authentication: Using test user")
        return "mock_test_user"

    if credentials is None:
        logger.warning("No authentication credentials provided")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials are required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        # Verify the token
        payload = auth_service.verify_token(credentials.credentials)
        user_id = payload.get("sub")

        if not user_id:
            logger.warning("Token missing user identifier")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials",
            )

        logger.info("User authenticated", user_id=user_id)
        return user_id

    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        logger.error("Authentication failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication failed",
            headers={"WWW-Authenticate": "Bearer"},
        )

async def get_optional_current_user(credentials: Optional[HTTPAuthorizationCredentials] = Security(security)) -> Optional[str]:
    """Get current user ID from JWT token if provided, otherwise return None"""

    if credentials is None:
        return None

    try:
        payload = auth_service.verify_token(credentials.credentials)
        user_id = payload.get("sub")
        return user_id
    except Exception as e:
        logger.warning("Optional authentication failed", error=str(e))
        return None

def require_auth(user_id: Optional[str]) -> str:
    """Require authentication - raise exception if user_id is None"""
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user_id

class AuthMiddleware:
    """FastAPI middleware for authentication"""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            # Add auth context to request
            scope["auth"] = {
                "get_current_user": get_current_user,
                "get_optional_current_user": get_optional_current_user,
                "require_auth": require_auth
            }

        await self.app(scope, receive, send)