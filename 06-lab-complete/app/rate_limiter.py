"""
Rate limiting (tiêu chí 7) — Sliding Window lưu trong Redis Sorted Set.

Mỗi API key tối đa RATE_LIMIT_PER_MINUTE request trong 60 giây.
Vượt giới hạn → HTTP 429 kèm header Retry-After.
"""
import time
import uuid
from collections import defaultdict, deque

from fastapi import HTTPException

from app.config import settings
from app.redis_client import r

WINDOW_SECONDS = 60
_fallback_windows: dict[str, deque[float]] = defaultdict(deque)


def _raise_429(limit: int, retry_after: int) -> None:
    raise HTTPException(
        status_code=429,
        detail={
            "error": "Rate limit exceeded",
            "limit": limit,
            "window_seconds": WINDOW_SECONDS,
            "retry_after_seconds": retry_after,
        },
        headers={
            "Retry-After": str(retry_after),
            "X-RateLimit-Limit": str(limit),
            "X-RateLimit-Remaining": "0",
        },
    )


def check_rate_limit(key: str) -> None:
    """Kiểm tra rate limit theo sliding window 60s, ưu tiên Redis."""
    limit = settings.rate_limit_per_minute
    now = time.time()
    window_start = now - WINDOW_SECONDS

    if r is not None:
        redis_key = f"ratelimit:{key}"
        try:
            pipe = r.pipeline()
            pipe.zremrangebyscore(redis_key, 0, window_start)
            pipe.zcard(redis_key)
            _, current_count = pipe.execute()

            if current_count >= limit:
                oldest = r.zrange(redis_key, 0, 0, withscores=True)
                if oldest:
                    retry_after = max(1, int(oldest[0][1] + WINDOW_SECONDS - now) + 1)
                else:
                    retry_after = WINDOW_SECONDS
                _raise_429(limit, retry_after)

            member = f"{now}:{uuid.uuid4().hex}"
            pipe = r.pipeline()
            pipe.zadd(redis_key, {member: now})
            pipe.expire(redis_key, WINDOW_SECONDS + 5)
            pipe.execute()
            return
        except HTTPException:
            raise
        except Exception:
            # Fallback sang in-memory nếu Redis tạm thời mất kết nối
            pass

    window = _fallback_windows[key]
    while window and window[0] < window_start:
        window.popleft()

    if len(window) >= limit:
        retry_after = max(1, int(window[0] + WINDOW_SECONDS - now) + 1)
        _raise_429(limit, retry_after)

    window.append(now)
