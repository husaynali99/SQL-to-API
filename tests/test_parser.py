"""Tests for SQL metadata parsing and sqlglot AST read-only validation."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from sql_to_api.models import ParamType
from sql_to_api.parser import QueryValidationError, load_queries, parse_sql_file


def test_valid_select_and_cte(fixtures_dir: Path) -> None:
    specs = load_queries(fixtures_dir, dialect="sqlite")
    by_endpoint = {s.endpoint: s for s in specs}

    assert "/api/sales/daily-revenue" in by_endpoint
    assert "/api/top_customers" in by_endpoint

    rev = by_endpoint["/api/sales/daily-revenue"]
    assert rev.cache_seconds == 60
    assert len(rev.params) == 2
    assert rev.params[0].name == "region"
    assert rev.params[0].required is True
    assert rev.params[1].name == "start_date"
    assert rev.params[1].type is ParamType.DATE
    assert rev.params[1].default == date(2025, 1, 1)


@pytest.mark.parametrize(
    "bad_sql",
    [
        "DELETE FROM orders WHERE region = :region",
        "UPDATE orders SET amount_usd = 0",
        "INSERT INTO orders (order_id) VALUES (99)",
        "DROP TABLE orders",
        "ALTER TABLE orders ADD COLUMN x INT",
        "EXEC sp_executesql N'SELECT 1'",
        "SELECT * INTO backup_orders FROM orders",
    ],
)
def test_rejects_dml_ddl_and_exec(tmp_path: Path, bad_sql: str) -> None:
    sql_file = tmp_path / "bad.sql"
    sql_file.write_text(bad_sql, encoding="utf-8")
    with pytest.raises(QueryValidationError):
        parse_sql_file(sql_file, root_dir=tmp_path, dialect="tsql")


def test_rejects_multi_statement(tmp_path: Path) -> None:
    sql_file = tmp_path / "multi.sql"
    sql_file.write_text("SELECT 1; SELECT 2;", encoding="utf-8")
    with pytest.raises(QueryValidationError, match="single SQL statement"):
        parse_sql_file(sql_file, root_dir=tmp_path, dialect="sqlite")


def test_rejects_duplicate_endpoints(tmp_path: Path) -> None:
    (tmp_path / "a.sql").write_text("-- endpoint: /dup\nSELECT 1 AS a", encoding="utf-8")
    (tmp_path / "b.sql").write_text("-- endpoint: /api/dup\nSELECT 2 AS b", encoding="utf-8")
    with pytest.raises(QueryValidationError, match="Duplicate endpoint"):
        load_queries(tmp_path, dialect="sqlite")


def test_rejects_unused_or_reserved_params(tmp_path: Path) -> None:
    unused = tmp_path / "unused.sql"
    unused.write_text("-- param ghost: str\nSELECT 1 AS a", encoding="utf-8")
    with pytest.raises(QueryValidationError, match="not used"):
        parse_sql_file(unused, root_dir=tmp_path)

    reserved = tmp_path / "reserved.sql"
    reserved.write_text("-- param limit: int\nSELECT :limit AS x", encoding="utf-8")
    with pytest.raises(QueryValidationError, match="reserved"):
        parse_sql_file(reserved, root_dir=tmp_path)
