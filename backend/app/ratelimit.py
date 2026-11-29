"""Simple in-memory rate limiting.

Purpose: cap cost and load (Claude calls cost money; Whisper uses a lot of CPU), and stop a stuck
client or script from flooding the API. This is NOT authentication or abuse protection:
limits are per client address, reset when the server restarts, and every client behind
one proxy shares one address (so behind the Vite dev proxy the limit is effectively global).
"""

import os
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request


class RateLimiter:
    def __init__(self, limit: int, window_seconds: int = 60):
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> int | None:
        """Record a hit. Return None if allowed, else seconds until the next request is allowed."""
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] >= self.window:
                q.popleft()
            if len(q) >= self.limit:
                return max(1, int(self.window - (now - q[0])) + 1)
            q.append(now)
            return None

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


def client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def too_many(what: str, retry_after: int) -> HTTPException:
    return HTTPException(
        429,
        f"Too many {what}. Please wait {retry_after} seconds and try again.",
        headers={"Retry-After": str(retry_after)},
    )


def per_minute(env_name: str, default: int) -> int:
    try:
        return max(1, int(os.getenv(env_name, default)))
    except ValueError:
        return default


# Strict limits on expensive endpoints, a looser one on all writes.
draft_limiter = RateLimiter(per_minute("T2C_RATE_DRAFT_PER_MIN", 10))
audio_limiter = RateLimiter(per_minute("T2C_RATE_AUDIO_PER_MIN", 6))
write_limiter = RateLimiter(per_minute("T2C_RATE_WRITES_PER_MIN", 120))


def limit_draft(request: Request) -> None:
    retry = draft_limiter.check(client_key(request))
    if retry:
        raise too_many("AI draft requests", retry)


def limit_audio(request: Request) -> None:
    retry = audio_limiter.check(client_key(request))
    if retry:
        raise too_many("audio uploads", retry)
