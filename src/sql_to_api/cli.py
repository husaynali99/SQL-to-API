"""Click CLI entrypoint for sql-to-api (serve, validate, init, doctor)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import click
import uvicorn

from sql_to_api import __version__
from sql_to_api.app import create_app
from sql_to_api.auth import AuthConfig
from sql_to_api.db import DatabaseClient
from sql_to_api.dialects import SUPPORTED_DIALECTS, detect_dialect
from sql_to_api.parser import QueryValidationError, load_queries

_STARTER_SQL = """\
-- description: Sample health-check style query returning static demo rows
-- endpoint: /demo/hello
-- param greeting: str default=hello
-- cache_seconds: 30

SELECT :greeting AS message, 1 AS status_code
"""

_STARTER_ENV = """\
# Copy to .env and customize for your database
DATABASE_URL=sqlite:///./demo.db
SQL_API_KEY=change-me-to-a-strong-random-key
# SQL_API_USER=analyst
# SQL_API_PASS=change-me
SQL_API_QUERY_TIMEOUT=30
SQL_API_DEFAULT_LIMIT=100
SQL_API_MAX_LIMIT=1000
SQL_API_CACHE_MAX_ENTRIES=1024
"""


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return int(raw)


@click.group()
@click.version_option(version=__version__, prog_name="sql-to-api")
def main() -> None:
    """Turn parameterized .sql files into safe, documented REST APIs and MCP tools."""


@main.command()
@click.argument(
    "queries_dir",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
)
@click.option(
    "--database-url",
    "-d",
    envvar="DATABASE_URL",
    required=True,
    help="SQLAlchemy database connection URL (or set DATABASE_URL).",
)
@click.option("--host", default="127.0.0.1", show_default=True, help="Bind host.")
@click.option("--port", "-p", default=8000, show_default=True, type=int, help="Bind port.")
@click.option(
    "--dialect",
    type=click.Choice(sorted(SUPPORTED_DIALECTS), case_sensitive=False),
    default=None,
    help="Override SQL dialect auto-detection.",
)
@click.option(
    "--default-limit",
    default=lambda: _env_int("SQL_API_DEFAULT_LIMIT", 100),
    type=int,
    help="Default pagination limit.",
)
@click.option(
    "--max-limit",
    default=lambda: _env_int("SQL_API_MAX_LIMIT", 1000),
    type=int,
    help="Maximum pagination limit.",
)
@click.option(
    "--query-timeout",
    default=lambda: _env_int("SQL_API_QUERY_TIMEOUT", 30),
    type=int,
    help="Query execution timeout in seconds.",
)
@click.option(
    "--no-auth",
    is_flag=True,
    default=False,
    help="Explicitly allow unauthenticated requests (local development only).",
)
@click.option(
    "--mcp",
    is_flag=True,
    default=False,
    help="Also expose loaded queries as read-only MCP endpoints (/mcp/tools, /mcp/call).",
)
def serve(
    queries_dir: Path,
    database_url: str,
    host: str,
    port: int,
    dialect: str | None,
    default_limit: int,
    max_limit: int,
    query_timeout: int,
    no_auth: bool,
    mcp: bool,
) -> None:
    """Serve a directory of parameterized .sql files as a FastAPI REST API."""
    allow_anon = no_auth or os.getenv("SQL_API_ALLOW_ANONYMOUS", "false").lower() == "true"
    auth_config = AuthConfig(
        api_user=os.getenv("SQL_API_USER"),
        api_pass=os.getenv("SQL_API_PASS"),
        api_key=os.getenv("SQL_API_KEY"),
        allow_anonymous=allow_anon,
    )

    try:
        app = create_app(
            queries_dir=queries_dir,
            database_url=database_url,
            dialect=dialect,
            auth_config=auth_config,
            default_limit=default_limit,
            max_limit=max_limit,
            query_timeout=query_timeout,
            cache_max_entries=_env_int("SQL_API_CACHE_MAX_ENTRIES", 1024),
            enable_mcp=mcp,
        )
    except (ValueError, QueryValidationError) as exc:
        raise click.ClickException(str(exc)) from exc

    click.echo(
        f"Serving {len(app.state.specs)} SQL endpoints ({app.state.dialect}) "
        f"on http://{host}:{port} (studio: /studio, docs: /docs)"
    )
    uvicorn.run(app, host=host, port=port)


@main.command()
@click.argument(
    "queries_dir",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
)
@click.option(
    "--dialect",
    type=click.Choice(sorted(SUPPORTED_DIALECTS), case_sensitive=False),
    default="sqlite",
    show_default=True,
    help="SQL dialect for AST validation.",
)
def validate(queries_dir: Path, dialect: str) -> None:
    """Validate all .sql files in QUERIES_DIR (exits 0 on success, 1 on error)."""
    try:
        specs = load_queries(queries_dir, dialect=dialect)
    except QueryValidationError as exc:
        raise click.ClickException(str(exc)) from exc

    for spec in specs:
        click.echo(f"OK  {spec.endpoint}  ({spec.source_path.name})")
    click.echo(f"Validated {len(specs)} SQL query file(s) successfully.")


@main.command()
@click.argument(
    "queries_dir",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
)
@click.option(
    "--database-url",
    "-d",
    envvar="DATABASE_URL",
    default=None,
    help="Optional DATABASE_URL to test live connectivity.",
)
@click.option(
    "--dialect",
    type=click.Choice(sorted(SUPPORTED_DIALECTS), case_sensitive=False),
    default=None,
    help="Override SQL dialect.",
)
def doctor(queries_dir: Path, database_url: str | None, dialect: str | None) -> None:
    """Run environment, query AST, auth, and database connectivity diagnostics."""
    click.echo(f"sql-to-api {__version__} | Python {sys.version.split()[0]}")
    resolved_dialect = dialect or (detect_dialect(database_url) if database_url else "sqlite")

    try:
        specs = load_queries(queries_dir, dialect=resolved_dialect)
        click.echo(f"[PASS] Queries: {len(specs)} valid .sql file(s) ({resolved_dialect})")
    except QueryValidationError as exc:
        raise click.ClickException(f"[FAIL] Queries: {exc}") from exc

    auth_cfg = AuthConfig(
        api_user=os.getenv("SQL_API_USER"),
        api_pass=os.getenv("SQL_API_PASS"),
        api_key=os.getenv("SQL_API_KEY"),
        allow_anonymous=os.getenv("SQL_API_ALLOW_ANONYMOUS", "false").lower() == "true",
    )
    try:
        auth_cfg.validate_startup()
        click.echo("[PASS] Auth: configuration valid")
    except ValueError as exc:
        click.echo(f"[WARN] Auth: {exc}")

    if database_url:
        db = DatabaseClient(database_url=database_url, dialect=resolved_dialect)
        ok = db.ping()
        db.dispose()
        if not ok:
            raise click.ClickException("[FAIL] Database: ping failed")
        click.echo("[PASS] Database: connected")
    else:
        click.echo("[INFO] Database: skipped (no --database-url or DATABASE_URL provided)")


@main.command()
@click.argument(
    "target_dir",
    default=".",
    type=click.Path(file_okay=False, path_type=Path),
)
def init(target_dir: Path) -> None:
    """Scaffold a starter queries/ folder and .env.example in TARGET_DIR."""
    queries_dir = target_dir / "queries"
    queries_dir.mkdir(parents=True, exist_ok=True)

    sample_sql = queries_dir / "hello.sql"
    if not sample_sql.exists():
        sample_sql.write_text(_STARTER_SQL, encoding="utf-8")

    env_example = target_dir / ".env.example"
    if not env_example.exists():
        env_example.write_text(_STARTER_ENV, encoding="utf-8")

    click.echo(f"Initialized starter project in {target_dir.resolve()}")
    click.echo(f"  - {sample_sql}")
    click.echo(f"  - {env_example}")
