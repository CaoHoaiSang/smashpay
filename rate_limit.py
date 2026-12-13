"""Tiny in-memory sliding-window limiter (single process, enough for one Botkeep slot)."""

import threading
import time
from collections import deque
from typing import Deque, Dict, Optional


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: float, max_keys: int = 20000) -> None:
        self.limit = limit
        self.window = window_seconds
        self.max_keys = max_keys
        self._hits: Dict[str, Deque[float]] = {}
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> Optional[Deque[float]]:
        bucket = self._hits.get(key)
        if bucket is None:
            return None
        cutoff = now - self.window
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if not bucket:
            del self._hits[key]
            return None
        return bucket

    def _gc(self, now: float) -> None:
        if len(self._hits) <= self.max_keys:
            return
        for key in list(self._hits.keys()):
            self._prune(key, now)
        # Still too many distinct keys: drop the oldest half rather than grow forever.
        if len(self._hits) > self.max_keys:
            ordered = sorted(self._hits.items(), key=lambda kv: kv[1][-1])
            for key, _ in ordered[: len(ordered) // 2]:
                del self._hits[key]

    def blocked(self, key: str) -> bool:
        """True when the key already used its whole allowance (does not record a hit)."""
        with self._lock:
            bucket = self._prune(key, time.monotonic())
            return bool(bucket) and len(bucket) >= self.limit

    def record(self, key: str) -> None:
        with self._lock:
            now = time.monotonic()
            self._gc(now)
            self._hits.setdefault(key, deque()).append(now)

    def hit(self, key: str) -> bool:
        """Record one hit; return False when over the limit (the hit is not counted then)."""
        with self._lock:
            now = time.monotonic()
            bucket = self._prune(key, now)
            if bucket is not None and len(bucket) >= self.limit:
                return False
            self._gc(now)
            self._hits.setdefault(key, deque()).append(now)
            return True

    def count(self, key: str) -> int:
        """Hits still inside the window."""
        with self._lock:
            bucket = self._prune(key, time.monotonic())
            return len(bucket) if bucket else 0

    def retry_after(self, key: str) -> int:
        """Seconds until one more hit is allowed (0 when not blocked)."""
        with self._lock:
            now = time.monotonic()
            bucket = self._prune(key, now)
            if not bucket or len(bucket) < self.limit:
                return 0
            return max(1, int(bucket[-self.limit] + self.window - now + 0.999))

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()
