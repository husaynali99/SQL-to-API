"""SQLAlchemy database engine management and parameterized read-only execution."""

from __future__ import annotations

import logging
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from sql_to_api.dialects import wrap_pagination

logger = logging.getLogger(__name__)


class DatabaseExecutionError(RuntimeError):
    """Raised when a database query fails at runtime (sanitized for HTTP 500)."""


def _serialize_value(value: Any) -> Any:
    """Convert non-JSON-native database values into JSON-serializable primitives."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


class DatabaseClient:
    """Wrapper around a SQLAlchemy Engine for safe parameterized read-only queries."""

    def __init__(
        self,
        database_url: str,
        dialect: str,
        query_timeout: int = 30,
    ) -> None:
        """Initialize the SQLAlchemy engine.

        Args:
            database_url: SQLAlchemy connection string.
            dialect: Normalized internal dialect (``sqlite``, ``duckdb``, ``postgres``, ``tsql``).
            query_timeout: Statement timeout in seconds.
        """
        self.dialect = dialect
        self.query_timeout = query_timeout

        connect_args: dict[str, Any] = {}
        if dialect == "sqlite":
            connect_args["check_same_thread"] = False
            connect_args["timeout"] = query_timeout
        elif dialect == "postgres":
            connect_args["options"] = f"-c statement_timeout={query_timeout * 1000}"

        self.engine: Engine = create_engine(
            database_url,
            pool_pre_ping=True,
            connect_args=connect_args,
        )

    def ping(self) -> bool:
        """Verify database connectivity with ``SELECT 1``."""
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except SQLAlchemyError:
            logger.warning("Database health check failed")
            return False

    def execute_paginated(
        self,
        sql: str,
        params: dict[str, Any],
        limit: int,
        offset: int,
    ) -> list[dict[str, Any]]:
        """Execute a validated SQL query with dialect-aware pagination and bound parameters.

        Args:
            sql: Validated read-only SQL query.
            params: User-supplied parameter values (bound via SQLAlchemy).
            limit: Maximum rows to return (bound as ``:_limit``).
            offset: Row offset (bound as ``:_offset``).

        Returns:
            List of JSON-serializable row dictionaries.

        Raises:
            DatabaseExecutionError: On any SQLAlchemy execution error.
        """
        paginated_sql = wrap_pagination(sql, dialect=self.dialect)
        bind_values: dict[str, Any] = {
            **params,
            "_limit": limit,
            "_offset": offset,
        }

        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(paginated_sql), bind_values)
                rows = result.mappings().all()
                return [
                    {str(col): _serialize_value(val) for col, val in row.items()} for row in rows
                ]
        except SQLAlchemyError as exc:
            logger.exception("Database query execution failed: %s", type(exc).__name__)
            raise DatabaseExecutionError("Database query execution failed") from exc

    def dispose(self) -> None:
        """Dispose of the underlying SQLAlchemy connection pool."""
        self.engine.dispose()
