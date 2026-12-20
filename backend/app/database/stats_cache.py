"""Tiny in-process TTL cache for aggregate statistics.

The stats payload contains only aggregate counts, so caching it is privacy-neutral.
A single-worker Render instance makes a per-process cache sufficient.
"""

from __future__ import annotations

import threading
import time
from typing import Any


class StatsCache:
    def __init__(self, ttl_seconds: float) -> None:
        self.ttl_seconds = max(0.0, float(ttl_seconds))
        self._lock = threading.Lock()
        self._value: dict[str, Any] | None = None
        self._stored_at = 0.0

    def get(self) -> dict[str, Any] | None:
        if self.ttl_seconds <= 0:
            return None
        with self._lock:
            if self._value is None or time.monotonic() - self._stored_at > self.ttl_seconds:
                return None
            return self._value

    def set(self, value: dict[str, Any]) -> None:
        with self._lock:
            self._value = value
            self._stored_at = time.monotonic()

    def invalidate(self) -> None:
        with self._lock:
            self._value = None
