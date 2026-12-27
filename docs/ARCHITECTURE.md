# Architecture & Technical Design — `sql-to-api`

This document specifies the exact module boundaries, data structures, SQL metadata grammar, AST validation rules, dialect pagination algorithms, and request lifecycle for `sql-to-api`.

---

## 1. High-Level Request Data Flow

```mermaid
flowchart LR
    Client["REST Client / Swagger UI / AI Agent (MCP)"] --> Auth["auth.py\n(Basic Auth or X-API-Key\nsecrets.compare_digest)"]
    Auth -- "401 Unauthorized" --> Err401["JSON Error Envelope"]
    Auth -- "Authenticated" --> Validate["FastAPI / Pydantic\nType & Limit Validation"]
    Validate -- "422 Unprocessable" --> Err422["JSON Error Envelope"]
    Validate -- "Valid Params" --> Cache{"cache.py\nTTL Cache Hit?"}
    Cache -- "Hit" --> Resp["200 OK\nPaginated JSON Envelope"]
    Cache -- "Miss" --> Dialect["dialects.py\nPaginated SQL + Bound Params\n(:_limit, :_offset)"]
    Dialect --> DB["db.py\nSQLAlchemy Read-Only Execution\n+ Query Timeout"]
    DB -- "Rows" --> Store["cache.py\nStore if cache_seconds > 0"]
    Store --> Resp
    DB -- "DB Error" --> Err500["500 Internal Error\n(Sanitized, Logged Server-Side)"]
```

---

## 2. Module Breakdown (`src/sql_to_api/`)

| Module | Responsibility |
| :--- | :--- |
| `models.py` | Pydantic v2 models: `ParamType` enum (`str`, `int`, `float`, `bool`, `date`, `datetime`), `ParamSpec`, `QuerySpec`, `PaginatedResponse`, `HealthResponse`, `ErrorResponse`. |
| `parser.py` | Discovers `*.sql` files recursively, parses metadata header comments, extracts `:param` placeholders, cross-checks declared vs. referenced parameters, and runs `sqlglot` read-only AST validation. |
| `dialects.py` | Detects dialect from `DATABASE_URL` (`sqlite`, `duckdb`, `postgres`, `tsql`), normalizes `sqlglot` dialect names, and wraps validated SQL with dialect-specific pagination (`LIMIT/OFFSET` vs. T-SQL `ORDER BY` extraction + `OFFSET/FETCH`). |
| `auth.py` | Implements FastAPI dependency `verify_auth` supporting HTTP Basic Auth (`SQL_API_USER`/`SQL_API_PASS`) and `X-API-Key` (`SQL_API_KEY`) using `secrets.compare_digest`. Enforces fail-closed startup check. |
| `cache.py` | Thread-safe (`threading.Lock`) in-memory TTL cache with LRU eviction (`collections.OrderedDict`), keyed by `(endpoint, tuple(sorted(params.items())), limit, offset)`. |
| `db.py` | Builds SQLAlchemy `Engine` (with `pool_pre_ping=True`), applies dialect-specific query timeouts, executes bound parameterized queries, and converts `RowMapping` objects to JSON-serializable `dict`s (handling `Decimal`, `date`, `datetime`, `UUID`). |
| `app.py` | Exposes `create_app(queries_dir, database_url, ...)` factory. Loads `QuerySpec`s, registers dynamic `GET` routes with typed FastAPI `Query(...)` parameters, registers `/health`, attaches exception handlers, and optionally mounts MCP. |
| `mcp_server.py` | Optional module (imported only when `--mcp` or `--mcp-stdio` is used; requires `sql-to-api[mcp]`). Registers each `QuerySpec` as a read-only MCP tool using the same `db.py`, `dialects.py`, and `cache.py` execution pipeline. |
| `cli.py` | Click CLI entrypoint (`sql-to-api`) with subcommands `serve`, `validate`, and `init`. |

---

## 3. SQL Metadata Comment Specification

Metadata directives are leading single-line SQL comments (`-- ...`) at the top of a `.sql` file. Parsing stops at the first non-comment, non-blank line.

### Supported Directives

```sql
-- description: Daily revenue and order count filtered by region
-- endpoint: /sales/daily-revenue
-- param region: str required
-- param start_date: date default=2025-01-01
-- param min_orders: int default=1
-- cache_seconds: 60
```

| Directive | Syntax | Rules |
| :--- | :--- | :--- |
| `-- description:` | `-- description: <text>` | Optional. Defaults to `"Execute <filename>"`. |
| `-- endpoint:` | `-- endpoint: /<path>` | Optional. Defaults to `/api/<relative_path_without_ext>` (with `/` separators). If specified without `/api` prefix (e.g., `/sales/daily-revenue`), `/api` is prepended automatically. Duplicate endpoints fail startup/validation. |
| `-- param` | `-- param <name>: <type> [required] [default=<val>]` | Optional for `:params` in SQL (undeclared `:params` default to `str`, optional, `default=None`). Supported `<type>`: `str`, `int`, `float`, `bool`, `date`, `datetime`. `required` and `default=...` are mutually exclusive. Reserved names `limit`, `offset`, `_limit`, `_offset` are rejected. |
| `-- cache_seconds:` | `-- cache_seconds: <non-negative int>` | Optional. Default `0` (disabled). |

### Parameter Consistency Rules
- Every `:param_name` referenced in the SQL body (ignoring string literals, comments, and PostgreSQL `::type` casts) is extracted via `sqlglot` `exp.Placeholder` / `exp.Parameter` inspection.
- If a `-- param foo:` is declared in metadata but `:foo` does not appear in the SQL body, `parser.py` raises `QueryValidationError` (prevents silent typos).
- If `:bar` appears in the SQL body without a `-- param bar:` directive, it is auto-registered as `ParamSpec(name="bar", type=ParamType.STR, required=False, default=None)`.

---

## 4. Read-Only AST Validation Rules (`parser.py`)

Every `.sql` file is validated using `sqlglot.parse(sql_body, read=sqlglot_dialect)`:

1. **Non-Empty & Single Statement:**
   - `statements = [s for s in sqlglot.parse(sql_body, read=dialect) if s is not None]`
   - If `len(statements) != 1`, reject with `QueryValidationError("Only a single SQL statement is allowed")`.
2. **Root Expression Whitelist:**
   - Root node `stmt` MUST be an instance of `(exp.Select, exp.Union, exp.Intersect, exp.Except)`.
   - Note: In `sqlglot`, a `WITH cte AS (...) SELECT ...` statement parses as an `exp.Select` (or `exp.Union`) with a `with_` clause attached, so CTEs are naturally permitted.
3. **Recursive Node Blacklist:**
   - Walk every node via `stmt.walk()`. Reject if any node is an instance of:
     - `exp.Insert`, `exp.Update`, `exp.Delete`, `exp.Merge`
     - `exp.Create`, `exp.Drop`, `exp.Alter`, `exp.TruncateTable`
     - `exp.Command` (catches `EXEC`, `EXECUTE`, `CALL`, and unparseable vendor commands)
     - `exp.Grant`, `exp.Revoke`, `exp.Commit`, `exp.Rollback`, `exp.Transaction`, `exp.Pragma`, `exp.Set`
   - Reject `SELECT ... INTO <new_table>` (check `node.args.get("into")` on `exp.Select`).
4. **Trailing Semicolons:**
   - Stripped cleanly before wrapping for pagination.

---

## 5. Dialect-Specific Pagination Rules (`dialects.py`)

### Dialect Detection from `DATABASE_URL`

| URL Scheme Prefix | Internal Dialect | `sqlglot` Read Dialect |
| :--- | :--- | :--- |
| `sqlite` | `sqlite` | `sqlite` |
| `duckdb` | `duckdb` | `duckdb` |
| `postgresql`, `postgres` | `postgres` | `postgres` |
| `mssql` | `tsql` | `tsql` |

Can be overridden explicitly via `--dialect`.

### Standard Pagination (`sqlite`, `duckdb`, `postgres`)

Wrap the validated query as a derived subquery with bound parameters:

```sql
SELECT * FROM (
    <validated_sql_without_trailing_semicolon>
) AS _sql_to_api_subq
LIMIT :_limit OFFSET :_offset
```

### First-Class SQL Server Pagination (`tsql`)

In T-SQL:
1. `OFFSET :_offset ROWS FETCH NEXT :_limit ROWS ONLY` **requires** an `ORDER BY` clause on the outer query.
2. An `ORDER BY` clause inside a derived subquery (`SELECT * FROM (SELECT ... ORDER BY ...) AS subq`) is **illegal** in SQL Server unless `TOP` is present.

**Algorithm (`wrap_tsql_pagination`):**
1. Parse the validated query with `sqlglot.parse_one(sql, read="tsql")`.
2. Inspect the outermost `ORDER BY` clause (`ast.args.get("order")`):
   - **Case A (Outer `ORDER BY` exists):**
     - Extract the `ORDER BY` AST node and remove it from the inner query (`ast.set("order", None)`).
     - Rewrite any unqualified table-prefixed column references in the extracted `ORDER BY` (e.g., `o.order_date DESC` → `order_date DESC`) or preserve alias names so they resolve against `_sql_to_api_subq`.
     - Render inner SQL and outer `ORDER BY` using `sqlglot` (`dialect="tsql"`).
   - **Case B (No outer `ORDER BY`):**
     - Use deterministic fallback `ORDER BY (SELECT NULL)` (standard T-SQL idiom for unordered `OFFSET/FETCH`).
3. Emit:

```sql
SELECT * FROM (
    <inner_tsql_without_outer_order_by>
) AS _sql_to_api_subq
ORDER BY <extracted_order_by_or_(SELECT NULL)>
OFFSET :_offset ROWS FETCH NEXT :_limit ROWS ONLY
```

> **Note:** If the user's query already uses `TOP` with `ORDER BY`, leave the inner `ORDER BY` intact and use `ORDER BY (SELECT NULL)` on the outer wrapper so `TOP` semantics are preserved.

---

## 6. MCP Server Integration (`mcp_server.py`)

When `--mcp` is enabled:
- Each loaded `QuerySpec` is registered as an MCP tool:
  - **Tool Name:** Derived from endpoint path (e.g., `/api/sales/daily-revenue` → `sales_daily_revenue`).
  - **Description:** `spec.description` + `" (Read-only SQL query)"`.
  - **Input Schema:** JSON Schema generated from `spec.params` plus optional `limit` (default `default_limit`, max `max_limit`) and `offset` (default `0`).
  - **Execution:** Calls the exact same `execute_query(spec, params, limit, offset)` service function used by FastAPI, inheriting AST validation, bound parameters, timeouts, and TTL caching.
- **Transports:**
  - `--mcp`: Mounts Streamable HTTP / SSE MCP endpoint at `/mcp` on the FastAPI app (protected by the same `verify_auth` middleware).
  - `--mcp-stdio`: Runs standalone stdio MCP server for local clients (e.g., Claude Desktop, Cursor, Antigravity IDE).
