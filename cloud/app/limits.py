"""A small in-memory rate limit per client address (one process, docs/SPEC.md)."""

from __future__ import annotations

import time
from collections import deque


class RateLimit:
    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self.seen: dict[str, deque[float]] = {}

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        hits = self.seen.setdefault(key, deque())
        while hits and now - hits[0] > 60:
            hits.popleft()
        if len(hits) >= self.per_minute:
            return False
        hits.append(now)
        if len(self.seen) > 10000:  # forget idle addresses
            for idle in [k for k, v in self.seen.items() if not v]:
                del self.seen[idle]
        return True
