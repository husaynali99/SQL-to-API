"""Pydantic data models for sql-to-api."""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class ParamType(StrEnum):
    """Supported SQL query parameter types."""

    STR = "str"
    INT = "int"
    FLOAT = "float"
    BOOL = "bool"
    DATE = "date"
    DATETIME = "datetime"

    def python_type(self) -> type[Any]:
        """Return the Python runtime type for FastAPI/Pydantic validation."""
        mapping: dict[ParamType, type[Any]] = {
            ParamType.STR: str,
            ParamType.INT: int,
            ParamType.FLOAT: float,
            ParamType.BOOL: bool,
            ParamType.DATE: date,
            ParamType.DATETIME: datetime,
        }
        return mapping[self]

    def json_schema_type(self) -> dict[str, str]:
        """Return the JSON Schema representation for MCP tool definitions."""
        mapping: dict[ParamType, dict[str, str]] = {
            ParamType.STR: {"type": "string"},
            ParamType.INT: {"type": "integer"},
            ParamType.FLOAT: {"type": "number"},
            ParamType.BOOL: {"type": "boolean"},
            ParamType.DATE: {"type": "string", "format": "date"},
            ParamType.DATETIME: {"type": "string", "format": "date-time"},
        }
        return mapping[self]


class ParamSpec(BaseModel):
    """Specification for a single SQL bind parameter."""

    name: str
    type: ParamType = ParamType.STR
    required: bool = False
    default: Any = None
    description: str | None = None


class QuerySpec(BaseModel):
    """Parsed and AST-validated SQL query specification."""

    name: str
    endpoint: str
    description: str
    sql: str
    source_path: Path
    params: list[ParamSpec] = Field(default_factory=list)
    cache_seconds: int = Field(default=0, ge=0)


class PaginatedResponse(BaseModel):
    """Standard paginated JSON response envelope."""

    endpoint: str
    limit: int
    offset: int
    count: int
    data: list[dict[str, Any]]


class HealthResponse(BaseModel):
    """Health check response payload."""

    status: str
    database: str
    dialect: str
    endpoints_loaded: int
    version: str


class ErrorDetail(BaseModel):
    """Structured error body."""

    code: str
    message: str
    details: Any = None


class ErrorResponse(BaseModel):
    """Standardized error envelope."""

    error: ErrorDetail
