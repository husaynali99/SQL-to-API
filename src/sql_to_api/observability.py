"""Thread-safe observability metrics and request tracing for sql-to-api."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any


@dataclass
class EndpointStats:
    """Aggregated runtime statistics for a single endpoint."""

    requests: int = 0
    errors: int = 0
    cache_hits: int = 0
    cache_misses: int = 0
    total_duration_ms: float = 0.0

    @property
    def avg_duration_ms(self) -> float:
        """Return average request duration in milliseconds."""
        if self.requests == 0:
            return 0.0
        return round(self.total_duration_ms / self.requests, 2)


class MetricsRegistry:
    """Thread-safe in-memory metrics collector for REST and MCP queries."""

    def __init__(self) -> None:
        """Initialize an empty metrics registry."""
        self._lock = threading.Lock()
        self._endpoints: dict[str, EndpointStats] = {}
        self._total_requests: int = 0
        self._total_errors: int = 0
        self._total_cache_hits: int = 0
        self._total_cache_misses: int = 0

    def record(
        self,
        endpoint: str,
        duration_ms: float,
        *,
        is_error: bool = False,
        cache_status: str | None = None,
    ) -> None:
        """Record a completed request observation."""
        with self._lock:
            stats = self._endpoints.setdefault(endpoint, EndpointStats())
            stats.requests += 1
            stats.total_duration_ms += duration_ms
            self._total_requests += 1

            if is_error:
                stats.errors += 1
                self._total_errors += 1
            if cache_status == "HIT":
                stats.cache_hits += 1
                self._total_cache_hits += 1
            elif cache_status == "MISS":
                stats.cache_misses += 1
                self._total_cache_misses += 1

    def snapshot(self) -> dict[str, Any]:
        """Return a JSON-serializable snapshot of all collected metrics."""
        with self._lock:
            return {
                "total_requests": self._total_requests,
                "total_errors": self._total_errors,
                "total_cache_hits": self._total_cache_hits,
                "total_cache_misses": self._total_cache_misses,
                "endpoints": {
                    ep: {
                        "requests": s.requests,
                        "errors": s.errors,
                        "cache_hits": s.cache_hits,
                        "cache_misses": s.cache_misses,
                        "avg_duration_ms": s.avg_duration_ms,
                    }
                    for ep, s in sorted(self._endpoints.items())
                },
            }


@dataclass(frozen=True)
class StudioCatalogItem:
    """Metadata item exposed to the built-in Query Studio UI."""

    name: str
    endpoint: str
    description: str
    cache_seconds: int
    params: list[dict[str, Any]] = field(default_factory=list)
