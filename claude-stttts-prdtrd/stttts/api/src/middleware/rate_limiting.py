"""
Rate Limiting Middleware
Handles API rate limiting for protecting against abuse
"""

import time
import asyncio
from typing import Dict, Optional
from fastapi import Request, HTTPException, status
from collections import defaultdict

from src.utils.logging import get_logger

logger = get_logger(__name__)

class RateLimiter:
    """Simple in-memory rate limiter"""

    def __init__(self):
        # Simple in-memory storage for rate limiting
        # In production, use Redis or similar
        self.requests: Dict[str, list] = defaultdict(list)
        self.window_size = 60  # 1 minute window
        self.max_requests = 100  # Max requests per window

    def is_allowed(self, key: str, max_requests: Optional[int] = None) -> bool:
        """Check if request is allowed"""
        current_time = time.time()
        window_start = current_time - self.window_size

        # Clean old requests
        self.requests[key] = [
            req_time for req_time in self.requests[key]
            if req_time > window_start
        ]

        # Check if under limit
        max_req = max_requests or self.max_requests
        if len(self.requests[key]) >= max_req:
            return False

        # Add current request
        self.requests[key].append(current_time)
        return True

    def get_remaining_requests(self, request: Request) -> int:
        """Get remaining requests for client"""
        client_ip = request.client.host if request.client else "unknown"
        current_time = time.time()
        window_start = current_time - self.window_size

        # Count requests in current window
        recent_requests = len([
            req_time for req_time in self.requests[client_ip]
            if req_time > window_start
        ])

        remaining = max(0, self.max_requests - recent_requests)
        return remaining

# Global rate limiter instance
rate_limiter = RateLimiter()

def limit(max_requests: int, window_seconds: int = 60):
    """Rate limiting decorator factory"""
    def rate_limit_decorator():
        pass
    return rate_limit_decorator

# FastAPI dependency for rate limiting
async def check_rate_limit(request: Request):
    """Check rate limit for request"""
    client_ip = request.client.host if request.client else "unknown"

    if not rate_limiter.is_allowed(client_ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
            headers={
                "Retry-After": str(rate_limiter.window_size),
                "X-RateLimit-Limit": str(rate_limiter.max_requests),
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": str(int(time.time() + rate_limiter.window_size))
            }
        )