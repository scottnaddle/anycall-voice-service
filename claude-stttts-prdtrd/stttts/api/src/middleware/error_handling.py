"""
Error Handling Middleware
Handles centralized error processing and logging
"""

import logging
from typing import Callable
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
import traceback

from src.utils.logging import get_logger

logger = get_logger(__name__)

def setup_error_handlers(app):
    """Setup global error handlers for FastAPI app"""

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        """Handle HTTP exceptions"""
        logger.warning(f"HTTP exception: {exc.status_code} - {exc.detail}")
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "error": exc.detail,
                "status_code": exc.status_code,
                "path": str(request.url),
                "timestamp": "2025-01-16T10:00:00Z"  # Mock timestamp for development
            }
        )

    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError):
        """Handle ValueError exceptions"""
        logger.error(f"Value error: {str(exc)}")
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "error": "Invalid input",
                "details": str(exc),
                "path": str(request.url),
                "timestamp": "2025-01-16T10:00:00Z"
            }
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception):
        """Handle general exceptions"""
        logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": "Internal server error",
                "details": "An unexpected error occurred",
                "path": str(request.url),
                "timestamp": "2025-01-16T10:00:00Z"
            }
        )

class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    """Middleware for centralized error handling"""

    async def dispatch(self, request: Request, call_next: Callable) -> JSONResponse:
        try:
            response = await call_next(request)
            return response
        except Exception as exc:
            logger.error(f"Middleware caught exception: {str(exc)}", exc_info=True)
            return JSONResponse(
                status_code=500,
                content={
                    "success": False,
                    "error": "Internal server error",
                    "details": str(exc),
                    "path": str(request.url),
                    "timestamp": "2025-01-16T10:00:00Z"
                }
            )