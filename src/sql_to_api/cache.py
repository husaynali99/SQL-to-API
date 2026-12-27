"""Thread-safe in-memory TTL cache with LRU eviction."""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from typing import Any

CacheKey = tuple[str, tuple[tuple[str, Any], ...], int, int]


def make_cache_key(
    endpoint: str,
    params: dict[str, Any],
    limit: int,
    offset: int,
) -> CacheKey:
    """Build a deterministic, hashable cache key for a query request."""
    normalized_params = tuple(sorted((k, repr(v)) for k, v in params.items()))
    return (endpoint, normalized_params, limit, offset)


class TTLCache:
    """Thread-safe in-memory TTL cache with LRU eviction."""

    def __init__(self, max_entries: int = 1024) -> None:
        """Initialize the cache.

        Args:
            max_entries: Maximum number of entries retained before LRU eviction.
        """
        if max_entries < 1:
            raise ValueError("max_entries must be >= 1")
        self._max_entries = max_entries
        self._store: OrderedDict[CacheKey, tuple[float, Any]] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: CacheKey) -> tuple[bool, Any]:
        """Retrieve a cached value if present and not expired.

        Returns:
            A ``(hit, value)`` tuple.
        """
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return False, None
            expires_at, value = entry
            if now >= expires_at:
                del self._store[key]
                return False, None
            self._store.move_to_end(key)
            return True, value

    def set(self, key: CacheKey, value: Any, ttl_seconds: int) -> None:
        """Store a value in the cache for ``ttl_seconds``."""
        if ttl_seconds <= 0:
            return
        expires_at = time.monotonic() + ttl_seconds
        with self._lock:
            self._store[key] = (expires_at, value)
            self._store.move_to_end(key)
            while len(self._store) > self._max_entries:
                self._store.popitem(last=False)

    def clear(self) -> None:
        """Remove all entries from the cache."""
        with self._lock:
            self._store.clear()

    def __len__(self) -> int:
        """Return the current number of stored entries."""
        with self._lock:
            return len(self._store)
