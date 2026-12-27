"""Tests for MCP tool schema generation and read-only execution."""

from __future__ import annotations

from pathlib import Path

import pytest

from sql_to_api.cache import TTLCache
from sql_to_api.db import DatabaseClient
from sql_to_api.mcp_server import build_mcp_tool_definitions, invoke_mcp_tool
from sql_to_api.parser import load_queries


def test_mcp_registers_tools_from_query_specs(fixtures_dir: Path) -> None:
    specs = load_queries(fixtures_dir, dialect="sqlite")
    tools = build_mcp_tool_definitions(specs, default_limit=50, max_limit=500)
    by_name = {t["name"]: t for t in tools}

    assert "sales_daily_revenue" in by_name
    assert "top_customers" in by_name

    rev_tool = by_name["sales_daily_revenue"]
    assert "region" in rev_tool["inputSchema"]["required"]
    assert rev_tool["inputSchema"]["properties"]["limit"]["maximum"] == 500


def test_mcp_tool_execution_and_validation(fixtures_dir: Path, sqlite_db_url: str) -> None:
    specs = load_queries(fixtures_dir, dialect="sqlite")
    specs_by_name = {s.name: s for s in specs}
    db = DatabaseClient(sqlite_db_url, dialect="sqlite")
    cache = TTLCache()

    result = invoke_mcp_tool(
        tool_name="sales_daily_revenue",
        arguments={"region": "EMEA", "limit": 5},
        specs_by_name=specs_by_name,
        db=db,
        cache=cache,
    )
    assert result["endpoint"] == "/api/sales/daily-revenue"
    assert result["count"] == 2

    with pytest.raises(ValueError, match="Missing required parameter"):
        invoke_mcp_tool(
            tool_name="sales_daily_revenue",
            arguments={},
            specs_by_name=specs_by_name,
            db=db,
            cache=cache,
        )

    db.dispose()
