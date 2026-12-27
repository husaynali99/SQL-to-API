"""Tests for observability, Query Studio, catalog, HTTP MCP call, and CLI doctor."""

from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner
from fastapi.testclient import TestClient

from sql_to_api.app import create_app
from sql_to_api.auth import AuthConfig
from sql_to_api.cli import main


def test_studio_catalog_metrics_and_tracing_headers(fixtures_dir: Path, sqlite_db_url: str) -> None:
    app = create_app(
        queries_dir=fixtures_dir,
        database_url=sqlite_db_url,
        auth_config=AuthConfig(api_key="prod-key"),
    )
    client = TestClient(app)
    headers = {"X-API-Key": "prod-key"}

    studio_resp = client.get("/studio")
    assert studio_resp.status_code == 200
    assert "sql-to-api Studio" in studio_resp.text

    catalog_resp = client.get("/api/_catalog", headers=headers)
    assert catalog_resp.status_code == 200
    catalog = catalog_resp.json()
    assert catalog["dialect"] == "sqlite"
    assert len(catalog["endpoints"]) == 2

    q_resp = client.get(
        "/api/sales/daily-revenue?region=EMEA&limit=5",
        headers=headers,
    )
    assert q_resp.status_code == 200
    assert "X-Request-ID" in q_resp.headers
    assert "X-Response-Time-Ms" in q_resp.headers

    metrics_resp = client.get("/metrics", headers=headers)
    assert metrics_resp.status_code == 200
    snap = metrics_resp.json()
    assert snap["total_requests"] >= 2
    assert "/api/sales/daily-revenue" in snap["endpoints"]


def test_http_mcp_tools_and_call_endpoints(fixtures_dir: Path, sqlite_db_url: str) -> None:
    app = create_app(
        queries_dir=fixtures_dir,
        database_url=sqlite_db_url,
        auth_config=AuthConfig(api_key="mcp-key"),
        enable_mcp=True,
    )
    client = TestClient(app)
    headers = {"X-API-Key": "mcp-key"}

    tools_resp = client.get("/mcp/tools", headers=headers)
    assert tools_resp.status_code == 200
    tool_names = [t["name"] for t in tools_resp.json()["tools"]]
    assert "sales_daily_revenue" in tool_names

    call_resp = client.post(
        "/mcp/call",
        headers=headers,
        json={"name": "sales_daily_revenue", "arguments": {"region": "EMEA", "limit": 2}},
    )
    assert call_resp.status_code == 200
    assert call_resp.json()["count"] == 2

    bad_call = client.post(
        "/mcp/call",
        headers=headers,
        json={"name": "nonexistent_tool", "arguments": {}},
    )
    assert bad_call.status_code == 400
    assert bad_call.json()["error"]["code"] == "BAD_REQUEST"


def test_cli_doctor_command(fixtures_dir: Path, sqlite_db_url: str) -> None:
    runner = CliRunner()
    res = runner.invoke(
        main,
        ["doctor", str(fixtures_dir), "--database-url", sqlite_db_url],
    )
    assert res.exit_code == 0
    assert "[PASS] Queries: 2 valid .sql file(s) (sqlite)" in res.output
    assert "[PASS] Database: connected" in res.output


def test_website_and_docs_portal_assets_exist() -> None:
    repo_root = Path(__file__).parent.parent
    index_html = (repo_root / "website" / "index.html").read_text(encoding="utf-8")
    docs_html = (repo_root / "website" / "docs" / "index.html").read_text(encoding="utf-8")
    readme_md = (repo_root / "README.md").read_text(encoding="utf-8")
    release_yml = (repo_root / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")

    assert (repo_root / "website" / "src" / "styles" / "tokens.css").exists()
    assert (repo_root / "website" / "src" / "styles" / "base.css").exists()
    assert (repo_root / "website" / "src" / "utilities" / "theme.js").exists()
    assert (repo_root / "website" / "src" / "content" / "docs" / "pages.js").exists()
    assert (repo_root / "website" / "src" / "components" / "interactive" / "playground.js").exists()
    assert (repo_root / "website" / "src" / "components" / "interactive" / "workflow.js").exists()
    assert (repo_root / "website" / "src" / "pages" / "landing" / "main.js").exists()
    assert (repo_root / "website" / "src" / "pages" / "documentation" / "main.js").exists()

    assert "husaynali99/sql-to-api" in index_html
    assert "husaynali99/sql-to-api" in docs_html
    assert "husaynali99/sql-to-api" in readme_md
    assert "pip install sql-to-api" not in index_html
    assert "pip install sql-to-api" not in docs_html
    assert "pip install sql-to-api" not in readme_md
    assert "gh-action-pypi-publish" not in release_yml
    assert "action-gh-release" in release_yml
