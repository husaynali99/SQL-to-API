"""Tests for thread-safe in-memory TTL cache with LRU eviction."""

from __future__ import annotations

import time

from sql_to_api.cache import TTLCache, make_cache_key


def test_cache_hit_miss_and_ttl_expiry() -> None:
    cache = TTLCache(max_entries=10)
    key = make_cache_key("/api/sales", {"region": "EMEA"}, limit=10, offset=0)

    assert cache.get(key) == (False, None)
    cache.set(key, {"ok": True}, ttl_seconds=1)
    assert cache.get(key) == (True, {"ok": True})

    time.sleep(1.05)
    assert cache.get(key) == (False, None)


def test_cache_lru_eviction() -> None:
    cache = TTLCache(max_entries=2)
    k1 = make_cache_key("/a", {}, 10, 0)
    k2 = make_cache_key("/b", {}, 10, 0)
    k3 = make_cache_key("/c", {}, 10, 0)

    cache.set(k1, 1, ttl_seconds=60)
    cache.set(k2, 2, ttl_seconds=60)
    # Access k1 so k2 becomes least-recently used
    assert cache.get(k1) == (True, 1)

    cache.set(k3, 3, ttl_seconds=60)
    assert len(cache) == 2
    assert cache.get(k2) == (False, None)
    assert cache.get(k1) == (True, 1)
    assert cache.get(k3) == (True, 3)
