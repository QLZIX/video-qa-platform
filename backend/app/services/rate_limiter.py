"""Rate limiting service using Redis"""
import logging
from typing import Optional
from datetime import datetime, timedelta
import redis
from app.config import settings

logger = logging.getLogger(__name__)


class RateLimiter:
    """Redis-based rate limiter for video processing"""

    def __init__(self, redis_url: Optional[str] = None):
        """
        Initialize rate limiter with Redis connection

        Args:
            redis_url: Redis connection URL (optional, uses settings if not provided)
        """
        self.redis_url = redis_url or settings.redis_url
        try:
            self.redis_client = redis.from_url(self.redis_url, decode_responses=True)
            self.redis_client.ping()
            logger.info("Rate limiter initialized with Redis")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self.redis_client = None

    def is_available(self) -> bool:
        """Check if Redis is available"""
        return self.redis_client is not None

    def check_rate_limit(
        self,
        key: str,
        max_requests: int,
        window_seconds: int
    ) -> tuple[bool, int, int]:
        """
        Check if request is within rate limit using sliding window

        Args:
            key: Unique identifier (e.g., IP address, user ID)
            max_requests: Maximum requests allowed in window
            window_seconds: Time window in seconds

        Returns:
            Tuple of (allowed: bool, current_count: int, retry_after_seconds: int)
        """
        if not self.is_available():
            logger.warning("Redis not available, rate limiting disabled")
            return True, 0, 0

        try:
            redis_key = f"rate_limit:{key}"
            now = datetime.utcnow().timestamp()
            window_start = now - window_seconds

            # Remove old entries outside the window
            self.redis_client.zremrangebyscore(redis_key, 0, window_start)

            # Count requests in current window
            current_count = self.redis_client.zcard(redis_key)

            if current_count >= max_requests:
                # Get oldest request timestamp
                oldest = self.redis_client.zrange(redis_key, 0, 0, withscores=True)
                if oldest:
                    oldest_timestamp = oldest[0][1]
                    retry_after = int(oldest_timestamp + window_seconds - now)
                    logger.warning(
                        f"Rate limit exceeded for {key}: {current_count}/{max_requests} "
                        f"requests in {window_seconds}s window"
                    )
                    return False, current_count, max(0, retry_after)
                else:
                    return False, current_count, window_seconds

            # Add current request
            self.redis_client.zadd(redis_key, {str(now): now})
            self.redis_client.expire(redis_key, window_seconds)

            logger.debug(f"Rate limit OK for {key}: {current_count + 1}/{max_requests}")
            return True, current_count + 1, 0

        except Exception as e:
            logger.error(f"Rate limit check failed: {e}")
            # Fail open - allow request if Redis fails
            return True, 0, 0

    def check_video_processing_limit(self, ip_address: str) -> tuple[bool, int, int]:
        """
        Check if IP can process another video (3 videos per hour)

        Args:
            ip_address: Client IP address

        Returns:
            Tuple of (allowed: bool, current_count: int, retry_after_seconds: int)
        """
        return self.check_rate_limit(
            key=f"video_processing:{ip_address}",
            max_requests=3,
            window_seconds=3600  # 1 hour
        )

    def check_api_limit(self, ip_address: str) -> tuple[bool, int, int]:
        """
        Check general API rate limit (100 requests per minute)

        Args:
            ip_address: Client IP address

        Returns:
            Tuple of (allowed: bool, current_count: int, retry_after_seconds: int)
        """
        return self.check_rate_limit(
            key=f"api:{ip_address}",
            max_requests=100,
            window_seconds=60
        )

    def reset_limit(self, key: str):
        """
        Reset rate limit for a specific key

        Args:
            key: Rate limit key
        """
        if not self.is_available():
            return

        try:
            redis_key = f"rate_limit:{key}"
            self.redis_client.delete(redis_key)
            logger.info(f"Reset rate limit for {key}")
        except Exception as e:
            logger.error(f"Failed to reset rate limit: {e}")

    def get_limit_info(self, key: str, window_seconds: int) -> dict:
        """
        Get current rate limit information

        Args:
            key: Rate limit key
            window_seconds: Time window in seconds

        Returns:
            Dict with count and reset_at timestamp
        """
        if not self.is_available():
            return {"count": 0, "reset_at": None}

        try:
            redis_key = f"rate_limit:{key}"
            now = datetime.utcnow().timestamp()
            window_start = now - window_seconds

            # Clean up old entries
            self.redis_client.zremrangebyscore(redis_key, 0, window_start)

            # Get count
            count = self.redis_client.zcard(redis_key)

            # Get oldest entry for reset time
            reset_at = None
            if count > 0:
                oldest = self.redis_client.zrange(redis_key, 0, 0, withscores=True)
                if oldest:
                    oldest_timestamp = oldest[0][1]
                    reset_at = datetime.fromtimestamp(oldest_timestamp + window_seconds)

            return {
                "count": count,
                "reset_at": reset_at.isoformat() if reset_at else None
            }

        except Exception as e:
            logger.error(f"Failed to get rate limit info: {e}")
            return {"count": 0, "reset_at": None}


# Global instance
rate_limiter = RateLimiter()
