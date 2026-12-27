# Implementation Plan — `sql-to-api`

Phased, dependency-ordered task checklist for implementing `sql-to-api` from scratch. Each task includes concrete acceptance criteria and required `pytest` test cases.

---

## Phase 1: `v0.1` — Core MVP

### Task 1.1: Project Scaffolding & Tooling
- **Deliverables:** `pyproject.toml` (`hatchling`, Python `>=3.11`, core deps, optional extras `postgres`, `mssql`, `duckdb`, `mcp`, `dev`, `ruff` & `mypy` config), `src/sql_to_api/__init__.py`, `LICENSE` (MIT), `.github/workflows/ci.yml`.
- **Acceptance Criteria:** `pip install -e ".[dev]"` succeeds; `ruff check src tests` and `mypy src/sql_to_api` exit `0`.

### Task 1.2: Data Models (`models.py`)
- **Deliverables:** `ParamType`, `ParamSpec`, `QuerySpec`, `PaginatedResponse`, `HealthResponse`, `ErrorDetail`, `ErrorResponse`.
- **Acceptance Criteria:** All models serialize cleanly to JSON and match `docs/API_SPEC.md`.
- **Tests (`tests/test_parser.py`):** Model validation for valid/invalid `ParamType` and `PaginatedResponse` fields.

### Task 1.3: SQL Parser & AST Validator (`parser.py`)
- **Deliverables:** Recursive `*.sql` discovery, metadata comment parser (`-- description:`, `-- endpoint:`, `-- param`, `-- cache_seconds:`), `:param` extraction, `sqlglot` AST read-only validator, duplicate endpoint detection.
- **Acceptance Criteria:**
  - Accepts `SELECT`, `WITH ... SELECT`, `UNION`, `INTERSECT`, `EXCEPT`.
  - Rejects `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `EXEC`, `SELECT ... INTO`, and multi-statement files.
  - Rejects reserved param names (`limit`, `offset`, `_limit`, `_offset`) and unused declared params.
- **Tests (`tests/test_parser.py`):**
  - `test_valid_select_and_cte`
  - `test_rejects_dml_ddl_and_exec` (parametrized across `DELETE`, `UPDATE`, `INSERT`, `DROP`, `EXEC`, `SELECT INTO`)
  - `test_rejects_multi_statement`
  - `test_metadata_parsing_and_endpoint_normalization`
  - `test_rejects_duplicate_endpoints`
  - `test_rejects_unused_or_reserved_params`

### Task 1.4: Dialect Detection & Standard Pagination (`dialects.py`)
- **Deliverables:** `detect_dialect(database_url)`, `wrap_pagination(sql, dialect)` for `sqlite`, `duckdb`, `postgres`.
- **Acceptance Criteria:** Wraps SQL in derived subquery with `LIMIT :_limit OFFSET :_offset` and strips trailing semicolons.
- **Tests (`tests/test_dialects.py`):**
  - `test_detect_dialect_from_urls`
  - `test_wrap_standard_pagination_sqlite_duckdb_postgres`

### Task 1.5: Authentication (`auth.py`)
- **Deliverables:** `AuthConfig`, fail-closed startup validation, HTTP Basic Auth using `secrets.compare_digest`.
- **Acceptance Criteria:** Server refuses to start without auth unless `allow_anonymous=True`; invalid credentials return `401`.
- **Tests (`tests/test_auth.py`):**
  - `test_fail_closed_without_credentials`
  - `test_basic_auth_valid_and_invalid`
  - `test_allow_anonymous_override`

### Task 1.6: Database Execution (`db.py`) & FastAPI App (`app.py`)
- **Deliverables:** `DatabaseClient` (SQLAlchemy 2.0, `pool_pre_ping=True`, bound params, JSON serialization), `create_app(...)`, dynamic `GET` route registration, `GET /health`, standardized `400`/`401`/`422`/`500` error handlers.
- **Acceptance Criteria:** End-to-end queries execute against in-memory/temp SQLite DB, return exact pagination envelope, and never leak DB errors on `500`.
- **Tests (`tests/test_app.py`):**
  - `test_health_endpoint_ok_and_503`
  - `test_query_endpoint_pagination_and_filtering`
  - `test_sql_injection_payload_treated_as_literal`
  - `test_422_on_missing_required_param_or_limit_exceeded`
  - `test_500_sanitizes_db_errors`

### Task 1.7: CLI (`cli.py`)
- **Deliverables:** `sql-to-api serve`, `sql-to-api validate`, `sql-to-api init`.
- **Acceptance Criteria:** `validate` exits `0` on valid directory and `1` on invalid SQL; `init` scaffolds starter files.
- **Tests (`tests/test_cli.py`):**
  - `test_cli_validate_success_and_failure`
  - `test_cli_init_scaffolds_files`

---

## Phase 2: `v0.2` — Enterprise, T-SQL & Performance

### Task 2.1: First-Class SQL Server (T-SQL) Pagination (`dialects.py`)
- **Deliverables:** `wrap_tsql_pagination(sql)` extracting outer `ORDER BY` to outer query, fallback `ORDER BY (SELECT NULL)`, preserving `TOP` queries.
- **Acceptance Criteria:** Generated T-SQL is valid under `sqlglot.parse_one(..., read="tsql")` and executes cleanly on SQL Server.
- **Tests (`tests/test_dialects.py`):**
  - `test_tsql_extracts_outer_order_by`
  - `test_tsql_fallback_order_by_select_null`
  - `test_tsql_preserves_top_with_order_by`
  - `test_tsql_cte_with_order_by`

### Task 2.2: Full Parameter Typing & `X-API-Key` Auth
- **Deliverables:** Full FastAPI/Pydantic coercion for `str`, `int`, `float`, `bool`, `date`, `datetime`; `X-API-Key` support in `auth.py` (alongside Basic Auth).
- **Acceptance Criteria:** Invalid `date` or `int` returns `422`; valid `X-API-Key` authenticates via `secrets.compare_digest`.
- **Tests (`tests/test_auth.py`, `tests/test_app.py`):**
  - `test_api_key_auth_valid_and_invalid`
  - `test_typed_params_int_float_bool_date_datetime`

### Task 2.3: Thread-Safe In-Memory TTL Cache (`cache.py`) & Query Timeouts (`db.py`)
- **Deliverables:** `TTLCache(max_entries)` with `threading.Lock` and LRU eviction; `X-Cache: HIT|MISS|BYPASS` response header; dialect-aware `SQL_API_QUERY_TIMEOUT`.
- **Acceptance Criteria:** Repeated requests within `cache_seconds` return `X-Cache: HIT` without hitting DB; expired entries re-query DB; error responses are never cached.
- **Tests (`tests/test_cache.py`, `tests/test_app.py`):**
  - `test_cache_hit_miss_and_ttl_expiry`
  - `test_cache_lru_eviction`
  - `test_x_cache_header_values`

---

## Phase 3: `v0.3` — AI-Native MCP & Website

### Task 3.1: MCP Dual Server (`mcp_server.py`)
- **Deliverables:** Optional `mcp` integration mounted at `/mcp` (`--mcp`) and stdio mode (`--mcp-stdio`), exposing every `QuerySpec` as a read-only MCP tool using the shared execution pipeline.
- **Acceptance Criteria:** Tool list matches loaded `.sql` files; calling an MCP tool returns paginated JSON and respects `limit`, `offset`, caching, and auth.
- **Tests (`tests/test_mcp.py`):**
  - `test_mcp_registers_tools_from_query_specs`
  - `test_mcp_tool_execution_and_validation`

### Task 3.2: Product & Docs Website (`website/index.html`)
- **Deliverables:** Single-file responsive `website/index.html` implementing every requirement in `docs/WEBSITE_SPEC.md`.
- **Acceptance Criteria:** Opens cleanly in browser with zero console errors; copy button, preset switcher, PG/T-SQL toggle, blocked `DELETE` indicator, output tabs, and Analyst/Engineer switcher all work client-side.
