"""FastAPI application factory, dynamic route registration, observability, and studio."""

from __future__ import annotations

import inspect
import time
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from sql_to_api import __version__
from sql_to_api.auth import AuthConfig, build_auth_dependency
from sql_to_api.cache import TTLCache, make_cache_key
from sql_to_api.db import DatabaseClient, DatabaseExecutionError
from sql_to_api.dialects import detect_dialect
from sql_to_api.models import (
    ErrorDetail,
    ErrorResponse,
    HealthResponse,
    PaginatedResponse,
    QuerySpec,
)
from sql_to_api.observability import MetricsRegistry
from sql_to_api.parser import load_queries
from sql_to_api.studio import STUDIO_HTML


class MCPCallRequest(BaseModel):
    """Request payload for invoking a read-only MCP tool over HTTP."""

    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


def execute_query_spec(
    spec: QuerySpec,
    db: DatabaseClient,
    cache: TTLCache,
    params: dict[str, Any],
    limit: int,
    offset: int,
) -> tuple[PaginatedResponse, str]:
    """Execute a QuerySpec with TTL caching and return ``(PaginatedResponse, cache_status)``."""
    if spec.cache_seconds > 0:
        cache_key = make_cache_key(spec.endpoint, params, limit, offset)
        hit, cached_payload = cache.get(cache_key)
        if hit and isinstance(cached_payload, PaginatedResponse):
            return cached_payload, "HIT"

    rows = db.execute_paginated(
        sql=spec.sql,
        params=params,
        limit=limit,
        offset=offset,
    )
    payload = PaginatedResponse(
        endpoint=spec.endpoint,
        limit=limit,
        offset=offset,
        count=len(rows),
        data=rows,
    )

    if spec.cache_seconds > 0:
        cache_key = make_cache_key(spec.endpoint, params, limit, offset)
        cache.set(cache_key, payload, ttl_seconds=spec.cache_seconds)
        return payload, "MISS"

    return payload, "BYPASS"


def _build_route_handler(
    spec: QuerySpec,
    db: DatabaseClient,
    cache: TTLCache,
    default_limit: int,
    max_limit: int,
) -> Callable[..., PaginatedResponse]:
    """Dynamically construct a typed FastAPI route handler for a QuerySpec."""

    def _endpoint(response: Response, **kwargs: Any) -> PaginatedResponse:
        limit: int = kwargs.pop("limit")
        offset: int = kwargs.pop("offset")
        payload, cache_status = execute_query_spec(
            spec=spec,
            db=db,
            cache=cache,
            params=kwargs,
            limit=limit,
            offset=offset,
        )
        response.headers["X-Cache"] = cache_status
        return payload

    sig_params: list[inspect.Parameter] = [
        inspect.Parameter(
            "response",
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            annotation=Response,
        )
    ]

    for p in spec.params:
        py_type = p.type.python_type()
        if p.required:
            default_obj: Any = Query(..., description=p.description)
            annotation: Any = py_type
        else:
            default_obj = Query(p.default, description=p.description)
            annotation = py_type | None
        sig_params.append(
            inspect.Parameter(
                p.name,
                inspect.Parameter.KEYWORD_ONLY,
                default=default_obj,
                annotation=annotation,
            )
        )

    sig_params.append(
        inspect.Parameter(
            "limit",
            inspect.Parameter.KEYWORD_ONLY,
            default=Query(default_limit, ge=1, le=max_limit, description="Maximum rows to return"),
            annotation=int,
        )
    )
    sig_params.append(
        inspect.Parameter(
            "offset",
            inspect.Parameter.KEYWORD_ONLY,
            default=Query(0, ge=0, description="Number of rows to skip"),
            annotation=int,
        )
    )

    _endpoint.__signature__ = inspect.Signature(parameters=sig_params)  # type: ignore[attr-defined]
    _endpoint.__name__ = f"query_{spec.name}"
    _endpoint.__doc__ = spec.description
    return _endpoint


def create_app(
    queries_dir: Path,
    database_url: str,
    *,
    dialect: str | None = None,
    auth_config: AuthConfig | None = None,
    default_limit: int = 100,
    max_limit: int = 1000,
    query_timeout: int = 30,
    cache_max_entries: int = 1024,
    enable_mcp: bool = False,
) -> FastAPI:
    """Create and configure a FastAPI application serving ``queries_dir``."""
    resolved_auth = auth_config or AuthConfig()
    resolved_auth.validate_startup()

    resolved_dialect = detect_dialect(database_url, override=dialect)
    specs = load_queries(queries_dir, dialect=resolved_dialect)
    db = DatabaseClient(
        database_url=database_url,
        dialect=resolved_dialect,
        query_timeout=query_timeout,
    )
    cache = TTLCache(max_entries=cache_max_entries)
    metrics = MetricsRegistry()

    app = FastAPI(
        title="sql-to-api",
        description="Read-only REST API generated automatically from parameterized .sql files.",
        version=__version__,
    )
    app.state.db = db
    app.state.cache = cache
    app.state.specs = specs
    app.state.dialect = resolved_dialect
    app.state.metrics = metrics

    @app.middleware("http")
    async def _observability_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Response-Time-Ms"] = str(duration_ms)
        if request.url.path.startswith("/api/"):
            metrics.record(
                endpoint=request.url.path,
                duration_ms=duration_ms,
                is_error=response.status_code >= 400,
                cache_status=response.headers.get("X-Cache"),
            )
        return response

    @app.exception_handler(HTTPException)
    async def _http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
        code_map = {
            status.HTTP_400_BAD_REQUEST: "BAD_REQUEST",
            status.HTTP_401_UNAUTHORIZED: "UNAUTHORIZED",
            status.HTTP_404_NOT_FOUND: "NOT_FOUND",
            status.HTTP_503_SERVICE_UNAVAILABLE: "SERVICE_UNAVAILABLE",
        }
        code = code_map.get(exc.status_code, "HTTP_ERROR")
        body = ErrorResponse(error=ErrorDetail(code=code, message=str(exc.detail)))
        return JSONResponse(
            status_code=exc.status_code,
            content=body.model_dump(),
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error=ErrorDetail(
                code="VALIDATION_ERROR",
                message="Request parameter validation failed",
                details=exc.errors(),
            )
        )
        return JSONResponse(
            status_code=422,
            content=body.model_dump(),
        )

    @app.exception_handler(DatabaseExecutionError)
    async def _db_exception_handler(
        _request: Request, _exc: DatabaseExecutionError
    ) -> JSONResponse:
        body = ErrorResponse(
            error=ErrorDetail(
                code="DATABASE_ERROR",
                message="Database query execution failed",
            )
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=body.model_dump(),
        )

    @app.get("/health", response_model=HealthResponse, tags=["System"])
    def health(response: Response) -> HealthResponse:
        connected = db.ping()
        if not connected:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return HealthResponse(
            status="ok" if connected else "error",
            database="connected" if connected else "disconnected",
            dialect=resolved_dialect,
            endpoints_loaded=len(specs),
            version=__version__,
        )

    @app.get("/studio", response_class=HTMLResponse, include_in_schema=False)
    def studio() -> HTMLResponse:
        return HTMLResponse(content=STUDIO_HTML)

    auth_dep = build_auth_dependency(resolved_auth)

    @app.get("/metrics", tags=["System"], dependencies=[Depends(auth_dep)])
    def get_metrics() -> dict[str, Any]:
        return metrics.snapshot()

    @app.get("/api/_catalog", tags=["System"], dependencies=[Depends(auth_dep)])
    def get_catalog() -> dict[str, Any]:
        return {
            "dialect": resolved_dialect,
            "version": __version__,
            "endpoints": [
                {
                    "name": s.name,
                    "endpoint": s.endpoint,
                    "description": s.description,
                    "cache_seconds": s.cache_seconds,
                    "params": [
                        {
                            "name": p.name,
                            "type": p.type.value,
                            "required": p.required,
                            "default": (
                                p.default.isoformat()
                                if hasattr(p.default, "isoformat")
                                else p.default
                            ),
                            "description": p.description,
                        }
                        for p in s.params
                    ],
                }
                for s in specs
            ],
        }

    for spec in specs:
        handler = _build_route_handler(
            spec=spec,
            db=db,
            cache=cache,
            default_limit=default_limit,
            max_limit=max_limit,
        )
        app.add_api_route(
            path=spec.endpoint,
            endpoint=handler,
            methods=["GET"],
            response_model=PaginatedResponse,
            summary=spec.description,
            tags=["Queries"],
            dependencies=[Depends(auth_dep)],
        )

    if enable_mcp:
        from sql_to_api.mcp_server import build_mcp_tool_definitions, invoke_mcp_tool

        specs_by_name = {s.name: s for s in specs}
        mcp_tools = build_mcp_tool_definitions(
            specs,
            default_limit=default_limit,
            max_limit=max_limit,
        )

        @app.get("/mcp/tools", tags=["MCP"], dependencies=[Depends(auth_dep)])
        def list_mcp_tools() -> dict[str, Any]:
            return {"tools": mcp_tools}

        @app.post("/mcp/call", tags=["MCP"], dependencies=[Depends(auth_dep)])
        def call_mcp_tool(payload: MCPCallRequest) -> dict[str, Any]:
            try:
                return invoke_mcp_tool(
                    tool_name=payload.name,
                    arguments=payload.arguments,
                    specs_by_name=specs_by_name,
                    db=db,
                    cache=cache,
                    default_limit=default_limit,
                    max_limit=max_limit,
                )
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=str(exc),
                ) from exc

    return app
