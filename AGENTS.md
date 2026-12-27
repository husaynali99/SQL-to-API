# AGENTS.md — AI Coding Agent Instructions

This document defines the strict rules, repository layout, security invariants, and verification commands for any AI coding agent implementing or modifying `sql-to-api`.

**Read `docs/ARCHITECTURE.md`, `docs/API_SPEC.md`, `docs/SECURITY.md`, and `docs/IMPLEMENTATION_PLAN.md` before writing code.** Every implementation detail must match those specifications exactly.

---

## 1. Repository Layout

Use a standard `src/` layout with `hatchling` as the build backend:

```text
sql-to-api/
├── pyproject.toml
├── README.md
├── AGENTS.md
├── LICENSE
├── .github/
│   └── workflows/
│       ├── ci.yml
│       └── release.yml
├── docs/
│   ├── PRD.md
│   ├── ARCHITECTURE.md
│   ├── API_SPEC.md
│   ├── SECURITY.md
│   ├── WEBSITE_SPEC.md
│   ├── IMPLEMENTATION_PLAN.md
│   └── CONTRIBUTING.md
├── website/
│   └── index.html
├── src/
│   └── sql_to_api/
│       ├── __init__.py
│       ├── models.py        # Pydantic models for QuerySpec, ParamSpec, PaginatedResponse, HealthResponse
│       ├── parser.py        # .sql file discovery, metadata comment parsing, sqlglot AST validation
│       ├── dialects.py      # Dialect detection, pagination wrapping (PG/SQLite/DuckDB & T-SQL ORDER BY extraction)
│       ├── auth.py          # Constant-time HTTP Basic Auth & X-API-Key verification
│       ├── cache.py         # Thread-safe in-memory TTL cache with LRU eviction
│       ├── db.py            # SQLAlchemy engine creation, timeout enforcement, query execution
│       ├── app.py           # FastAPI app factory, dynamic route registration, /health, error handlers
│       ├── mcp_server.py    # Optional MCP server exposing the same QuerySpecs as read-only tools
│       └── cli.py           # Click CLI: serve, validate, init
└── tests/
    ├── conftest.py
    ├── fixtures/            # Sample .sql files (valid, invalid, T-SQL, DML injection attempts)
    ├── test_parser.py
    ├── test_dialects.py
    ├── test_auth.py
    ├── test_cache.py
    ├── test_app.py
    ├── test_mcp.py
    └── test_cli.py
```

---

## 2. Coding Standards

- **Python Version:** `>=3.11`. Use modern syntax (`str | None`, `list[str]`, `dict[str, Any]`, `match` where appropriate).
- **Type Hints:** Mandatory on all function signatures, class attributes, and return types. Must pass `mypy src/sql_to_api`.
- **Formatting & Linting:** `ruff` is the single source of truth for linting and formatting (`line-length = 100`).
- **Docstrings:** Google-style docstrings on all public modules, classes, and functions.
- **No Hidden Global State:** `app.py` must expose a factory function `create_app(...) -> FastAPI` so tests can instantiate isolated apps with different configs/databases.
- **Structured Errors:** Never leak raw stack traces, SQLAlchemy connection strings, or database credentials in HTTP responses.

---

## 3. Non-Negotiable Security Invariants

Any PR or agent commit that violates these invariants **must be rejected**:

1. **ZERO String Interpolation for User Parameters:**
   - Never use f-strings, `.format()`, or `%` to inject user-supplied query parameter values into SQL.
   - Always pass user values via SQLAlchemy `text(sql).bindparams(...)` or `conn.execute(text(sql), params_dict)`.
   - Pagination values (`limit`, `offset`) must also be bound as `:_limit` and `:_offset`.
2. **NEVER Bypass `sqlglot` AST Validation:**
   - Every `.sql` file must be parsed with `sqlglot.parse(sql, read=dialect)` at load time.
   - Reject any file with `len(statements) != 1`.
   - Reject any statement whose root AST node is not `exp.Select`, `exp.Union`, `exp.Intersect`, or `exp.Except`.
   - Recursively walk the AST and reject any disallowed write/command nodes (`Insert`, `Update`, `Delete`, `Drop`, `Alter`, `Create`, `Merge`, `TruncateTable`, `Command`, `Grant`, `Revoke`, `Commit`, `Rollback`, `Transaction`, `Pragma`, `Set`).
   - Do not fall back to regex-only validation.
3. **Constant-Time Authentication:**
   - All credential comparisons (`SQL_API_USER`, `SQL_API_PASS`, `SQL_API_KEY`) MUST use `secrets.compare_digest(a.encode("utf-8"), b.encode("utf-8"))`.
   - Never use `==` for secret comparison.
4. **Fail-Closed Startup:**
   - If neither `SQL_API_KEY` nor (`SQL_API_USER` + `SQL_API_PASS`) is configured, the server MUST refuse to start unless `--no-auth` is passed or `SQL_API_ALLOW_ANONYMOUS=true`.
5. **Safe Cache Keys:**
   - Cache keys must include `(endpoint_path, sorted_normalized_params, limit, offset)`. Never cache error responses.
6. **Sanitized Error Responses:**
   - Database execution errors return HTTP `500` with a generic message (`"Database query execution failed"`) in the response body; log the detailed error server-side without credentials.

---

## 4. Environment Variables & Naming Consistency

Use these exact names everywhere (code, CLI, docs, tests):

| Variable | Purpose | Default |
| :--- | :--- | :--- |
| `DATABASE_URL` | SQLAlchemy connection URL | *(required)* |
| `SQL_API_USER` | HTTP Basic Auth username | `None` |
| `SQL_API_PASS` | HTTP Basic Auth password | `None` |
| `SQL_API_KEY` | Static API key for `X-API-Key` header | `None` |
| `SQL_API_ALLOW_ANONYMOUS` | Allow unauthenticated requests (`"true"`/`"false"`) | `"false"` |
| `SQL_API_QUERY_TIMEOUT` | Query execution timeout in seconds | `30` |
| `SQL_API_DEFAULT_LIMIT` | Default pagination `limit` | `100` |
| `SQL_API_MAX_LIMIT` | Maximum pagination `limit` | `1000` |
| `SQL_API_CACHE_MAX_ENTRIES` | Max entries in in-memory TTL cache | `1024` |

---

## 5. Verification Commands

Run these exact commands before considering any task complete:

```bash
# 1. Lint & format check
ruff check src tests
ruff format --check src tests

# 2. Static type check
mypy src/sql_to_api

# 3. Run test suite
pytest -v

# 4. Smoke test CLI validation on test fixtures
sql-to-api validate tests/fixtures/valid
```

All four commands must exit with code `0`.
