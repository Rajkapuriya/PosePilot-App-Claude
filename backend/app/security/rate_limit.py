"""Fixed-window rate limiter backed by Redis."""

import time

from redis.asyncio import Redis

from app.core.errors import AppError, ErrorCode


class RateLimiter:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def hit(self, scope: str, key: str, *, limit: int, window_seconds: int) -> None:
        window = int(time.time() // window_seconds)
        redis_key = f"rl:{scope}:{key}:{window}"
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.incr(redis_key)
            pipe.expire(redis_key, window_seconds + 1)
            count, _ = await pipe.execute()
        if int(count) > limit:
            retry_after = window_seconds - int(time.time() % window_seconds)
            raise AppError(
                ErrorCode.RATE_LIMITED,
                429,
                "Too many requests",
                "Please wait before trying again.",
                headers={"Retry-After": str(max(retry_after, 1))},
            )
