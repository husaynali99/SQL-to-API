"""Shared pytest fixtures for sql-to-api tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import create_engine, text


@pytest.fixture()
def fixtures_dir() -> Path:
    """Return path to tests/fixtures/valid."""
    return Path(__file__).parent / "fixtures" / "valid"


@pytest.fixture()
def sqlite_db_url(tmp_path: Path) -> str:
    """Create a temporary SQLite database seeded with sample orders."""
    db_file = tmp_path / "test.db"
    url = f"sqlite:///{db_file.as_posix()}"
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE orders (
                    order_id INTEGER PRIMARY KEY,
                    customer_id TEXT NOT NULL,
                    region TEXT NOT NULL,
                    order_date TEXT NOT NULL,
                    amount_usd REAL NOT NULL
                )
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO orders (order_id, customer_id, region, order_date, amount_usd)
                VALUES
                    (1, 'C1', 'EMEA', '2025-01-15', 100.50),
                    (2, 'C2', 'EMEA', '2025-01-15', 250.00),
                    (3, 'C1', 'EMEA', '2025-01-14', 75.25),
                    (4, 'C3', 'AMER', '2025-01-15', 500.00)
                """
            )
        )
    engine.dispose()
    return url
