"""Tests for dialect detection and pagination wrapping (including T-SQL)."""

from __future__ import annotations

import pytest
import sqlglot

from sql_to_api.dialects import detect_dialect, wrap_pagination, wrap_tsql_pagination


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("sqlite:///./demo.db", "sqlite"),
        ("duckdb:///./analytics.duckdb", "duckdb"),
        ("postgresql+psycopg://u:p@localhost/db", "postgres"),
        ("mssql+pyodbc://u:p@localhost/db?driver=ODBC+Driver+18", "tsql"),
    ],
)
def test_detect_dialect_from_urls(url: str, expected: str) -> None:
    assert detect_dialect(url) == expected


def test_wrap_standard_pagination_sqlite_duckdb_postgres() -> None:
    sql = "SELECT id, name FROM users ORDER BY id DESC;"
    for dialect in ("sqlite", "duckdb", "postgres"):
        wrapped = wrap_pagination(sql, dialect=dialect)
        assert "LIMIT :_limit OFFSET :_offset" in wrapped
        assert "_sql_to_api_subq" in wrapped
        assert not wrapped.endswith(";")


def test_tsql_extracts_outer_order_by() -> None:
    sql = "SELECT o.order_date, o.region FROM orders o ORDER BY o.order_date DESC"
    wrapped = wrap_tsql_pagination(sql)
    assert "ORDER BY order_date DESC" in wrapped
    assert "OFFSET :_offset ROWS FETCH NEXT :_limit ROWS ONLY" in wrapped
    # Inner subquery must not contain ORDER BY
    inner_part = wrapped.split(") AS _sql_to_api_subq")[0]
    assert "ORDER BY" not in inner_part.upper()
    assert sqlglot.parse_one(wrapped, read="tsql") is not None


def test_tsql_fallback_order_by_select_null() -> None:
    sql = "SELECT id, name FROM users"
    wrapped = wrap_tsql_pagination(sql)
    assert "ORDER BY (SELECT NULL)" in wrapped
    assert "OFFSET :_offset ROWS FETCH NEXT :_limit ROWS ONLY" in wrapped
    assert sqlglot.parse_one(wrapped, read="tsql") is not None


def test_tsql_preserves_top_with_order_by() -> None:
    sql = "SELECT TOP 50 id, amount FROM orders ORDER BY amount DESC"
    wrapped = wrap_tsql_pagination(sql)
    assert "ORDER BY (SELECT NULL)" in wrapped
    inner_part = wrapped.split(") AS _sql_to_api_subq")[0]
    assert "TOP 50" in inner_part.upper()
    assert "ORDER BY" in inner_part.upper()


def test_tsql_cte_with_order_by() -> None:
    sql = "WITH c AS (SELECT id FROM orders) SELECT id FROM c ORDER BY id DESC"
    wrapped = wrap_tsql_pagination(sql)
    assert "ORDER BY id DESC" in wrapped
    assert "OFFSET :_offset ROWS FETCH NEXT :_limit ROWS ONLY" in wrapped
