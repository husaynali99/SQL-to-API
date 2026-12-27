"""End-to-end FastAPI tests for sql-to-api."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from sql_to_api.app import create_app
from sql_to_api.auth import AuthConfig


def test_health_endpoint_ok(fixtures_dir: Path, sqlite_db_url: str) -> None:
    app = create_app(
        queries_dir=fixtures_dir,
        database_url=sqlite_db_url,
        auth_config=AuthConfig(api_key="test-key"),
    )
    client = TestClient(app)

    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["dialect"] == "sqlite"
    assert body["endpoints_loaded"] == 2


def test_query_endpoint_auth_pagination_and_cache(fixtures_dir: Path, sqlite_db_url: str) -> None:
    app = create_app(
        queries_dir=fixtures_dir,
        database_url=sqlite_db_url,
        auth_config=AuthConfig(api_key="test-key"),
        max_limit=50,
    )
    client = TestClient(app)

    # Missing auth -> 401
    unauth = client.get("/api/sales/daily-revenue?region=EMEA")
    assert unauth.status_code == 401
    assert unauth.json()["error"]["code"] == "UNAUTHORIZED"

    # Valid auth -> 200 + X-Cache: MISS then HIT
    headers = {"X-API-Key": "test-key"}
    r1 = client.get(
        "/api/sales/daily-revenue?region=EMEA&start_date=2025-01-01&limit=1&offset=0",
        headers=headers,
    )
    assert r1.status_code == 200
    assert r1.headers["X-Cache"] == "MISS"
    body1 = r1.json()
    assert body1["endpoint"] == "/api/sales/daily-revenue"
    assert body1["limit"] == 1
    assert body1["offset"] == 0
    assert body1["count"] == 1
    assert body1["data"][0]["order_date"] == "2025-01-15"
    assert body1["data"][0]["order_count"] == 2

    r2 = client.get(
        "/api/sales/daily-revenue?region=EMEA&start_date=2025-01-01&limit=1&offset=0",
        headers=headers,
    )
    assert r2.status_code == 200
    assert r2.headers["X-Cache"] == "HIT"


def test_sql_injection_payload_treated_as_literal(fixtures_dir: Path, sqlite_db_url: str) -> None:
    app = create_app(
        queries_dir=fixtures_dir,
        database_url=sqlite_db_url,
        auth_config=AuthConfig(allow_anonymous=True),
    )
    client = TestClient(app)

    resp = client.get("/api/sales/daily-revenue", params={"region": "EMEA' OR '1'='1"})
    assert resp.status_code == 200
    assert resp.json()["count"] == 0


def test_422_on_missing_required_param_or_limit_exceeded(
    fixtures_dir: Path, sqlite_db_url: str
) -> None:
    app = create_app(
        queries_dir=fixtures_dir,
        database_url=sqlite_db_url,
        auth_config=AuthConfig(allow_anonymous=True),
        max_limit=10,
    )
    client = TestClient(app)

    missing = client.get("/api/sales/daily-revenue")
    assert missing.status_code == 422
    assert missing.json()["error"]["code"] == "VALIDATION_ERROR"

    too_big = client.get("/api/top_customers?limit=999")
    assert too_big.status_code == 422
    assert too_big.json()["error"]["code"] == "VALIDATION_ERROR"


def test_500_sanitizes_db_errors(tmp_path: Path, sqlite_db_url: str) -> None:
    (tmp_path / "broken.sql").write_text("SELECT * FROM nonexistent_table", encoding="utf-8")
    app = create_app(
        queries_dir=tmp_path,
        database_url=sqlite_db_url,
        auth_config=AuthConfig(allow_anonymous=True),
    )
    client = TestClient(app)

    resp = client.get("/api/broken")
    assert resp.status_code == 500
    body = resp.json()
    assert body["error"]["code"] == "DATABASE_ERROR"
    assert body["error"]["message"] == "Database query execution failed"
    assert "nonexistent_table" not in str(body)
