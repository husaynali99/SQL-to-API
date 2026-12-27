# Product Requirements Document (PRD) — `sql-to-api`

**Version:** 1.0  
**Status:** Approved for Implementation  
**Package:** `sql-to-api` (Python `>=3.11`, MIT License)

---

## 1. Problem Statement

Data analysts and analytics engineers routinely write high-value, well-tested SQL queries for reporting, operational dashboards, spreadsheets, and internal tools. However, whenever an application, BI tool, or AI agent needs programmatic access to those results, a backend engineer must manually build, document, secure, paginate, and deploy a custom API service.

Existing alternatives either:
- Expose raw database tables with full CRUD (e.g., PostgREST), which is unsafe or too low-level for curated analytical queries,
- Require heavy ecosystem lock-in (.NET/JSON configs or Node.js/YAML templating engines),
- Break on **SQL Server (T-SQL)** pagination because `OFFSET ... FETCH` requires an outer `ORDER BY` clause, or
- Lack native support for **AI agents (MCP)** alongside standard REST endpoints.

## 2. Solution Overview

`sql-to-api` is a zero-config Python CLI and library that watches or loads a directory of parameterized `.sql` files and automatically serves them as:
1. **Read-only, paginated, authenticated FastAPI REST endpoints** with interactive Swagger UI (`/docs`) and OpenAPI 3.1 schemas.
2. **Optional Model Context Protocol (MCP) tools** (`--mcp`) exposing the exact same validated SQL queries to AI agents with identical parameter validation and security guardrails.

---

## 3. Target Personas

### Persona A: The Data Analyst / Analytics Engineer
- **Skills:** Strong SQL, basic CLI/Git; does not want to write Python web frameworks or ORMs.
- **Goals:** Drop a `.sql` file into a folder, add simple comment headers for parameters, run one command, and share a Swagger UI link or API endpoint with stakeholders.
- **Pain Points:** Waiting weeks for backend tickets; cryptic database errors; manually wiring pagination.

### Persona B: The Data / Backend Platform Engineer
- **Skills:** Python, Docker, CI/CD, SQL Server / PostgreSQL / DuckDB, security reviews.
- **Goals:** Git-versioned SQL endpoints, automated CI validation (`sql-to-api validate`), strict AST read-only guardrails, T-SQL compatibility, TTL caching for expensive queries, and safe AI agent access via MCP.
- **Pain Points:** Ad-hoc scripts with SQL injection risks; uncached queries hammering production databases; maintaining duplicate REST and MCP wrappers.

---

## 4. Functional Requirements

| ID | Requirement | Priority | Release |
| :--- | :--- | :---: | :---: |
| **FR-01** | **Folder-to-Endpoint Discovery:** Recursively scan a target directory for `*.sql` files and register a `GET` endpoint for each valid file under `/api/<relative_path>` (or custom `-- endpoint:` override). | P0 | `v0.1` |
| **FR-02** | **SQL Metadata Comments:** Parse structured header comments (`-- description:`, `-- endpoint:`, `-- param <name>: <type> [required] [default=<val>]`, `-- cache_seconds:`) to generate typed FastAPI/OpenAPI parameters and MCP tool schemas. | P0 | `v0.1` (basic), `v0.2` (full types & cache) |
| **FR-03** | **AST Read-Only Validation:** Parse every `.sql` file at startup and during `validate` using `sqlglot`. Allow only single-statement `SELECT` (including CTEs and `UNION`/`INTERSECT`/`EXCEPT`). Reject DML, DDL, `EXEC`, and multi-statement files with clear file/line error messages. | P0 | `v0.1` |
| **FR-04** | **Parameterized Execution:** Bind all query parameters (`:name`) and pagination parameters (`:_limit`, `:_offset`) via SQLAlchemy bound parameters. Never interpolate user input into SQL strings. | P0 | `v0.1` |
| **FR-05** | **Dialect-Aware Pagination:** Wrap queries with pagination (`limit`, `offset`) and return a standard envelope (`endpoint`, `limit`, `offset`, `count`, `data`). Support SQLite, DuckDB, PostgreSQL (`LIMIT/OFFSET`), and first-class SQL Server T-SQL (`ORDER BY` extraction + `OFFSET :_offset ROWS FETCH NEXT :_limit ROWS ONLY`). | P0 | `v0.1` (PG/SQLite/DuckDB), `v0.2` (T-SQL) |
| **FR-06** | **Authentication & Fail-Closed Startup:** Support HTTP Basic Auth (`SQL_API_USER` + `SQL_API_PASS`) and static API key (`SQL_API_KEY` via `X-API-Key` header) using constant-time comparison (`secrets.compare_digest`). Refuse to start without auth unless `--no-auth` or `SQL_API_ALLOW_ANONYMOUS=true` is explicitly set. | P0 | `v0.1` (Basic), `v0.2` (API Key) |
| **FR-07** | **Health & Observability Endpoint:** Expose unauthenticated `GET /health` returning service status, DB connectivity, active dialect, loaded endpoint count, and package version. | P0 | `v0.1` |
| **FR-08** | **CLI Commands:** Provide `sql-to-api serve <dir>`, `sql-to-api validate <dir>` (CI/CD exit code 0/1), and `sql-to-api init [dir]` (starter scaffold). | P0 | `v0.1` |
| **FR-09** | **In-Memory TTL Caching:** Cache query results per `(endpoint, normalized_params, limit, offset)` for `-- cache_seconds: N` seconds with thread-safe LRU eviction (`SQL_API_CACHE_MAX_ENTRIES`). | P1 | `v0.2` |
| **FR-10** | **Query Timeouts & Row Caps:** Enforce configurable `SQL_API_MAX_LIMIT` (default `1000`) and `SQL_API_QUERY_TIMEOUT` (default `30`s) to protect databases from runaway queries. | P1 | `v0.2` |
| **FR-11** | **MCP Dual Serving (`--mcp`):** When `--mcp` is passed, expose every loaded `QuerySpec` as a read-only MCP tool (with identical parameter types, descriptions, pagination, caching, and AST guardrails) over Streamable HTTP (`/mcp`) or stdio (`--mcp-stdio`). | P1 | `v0.3` |
| **FR-12** | **Interactive Product & Docs Website:** Single-file responsive site (`website/index.html`) featuring a client-side SQL → API playground (with PG/T-SQL toggle and blocked `DELETE` demo) and Analyst/Engineer switcher. | P2 | `v0.3` |

---

## 5. Non-Functional Requirements

- **Latency Overhead:** Application-layer overhead (auth + param validation + pagination wrapping + JSON serialization) must be `< 15 ms` p95 for cached or lightweight local queries.
- **Security:** Zero SQL injection vectors; constant-time secret comparison; no credential or stack-trace leakage in HTTP responses; fail-closed authentication by default.
- **Compatibility:**
  - Python `3.11`, `3.12`, `3.13` on Linux, macOS, and Windows.
  - Databases: SQLite (built-in), DuckDB, PostgreSQL (`psycopg`), SQL Server (`pyodbc`).
- **Maintainability:** `>= 90%` unit test coverage on core modules (`parser.py`, `dialects.py`, `auth.py`, `cache.py`); zero `ruff` or `mypy` errors in CI.

---

## 6. Out of Scope (Explicit Non-Goals)

- **Write Operations (`POST`/`PUT`/`PATCH`/`DELETE`):** `sql-to-api` is strictly read-only by design.
- **ORM / Auto-CRUD Table Generation:** Use PostgREST or Hasura if you want automatic CRUD over raw tables.
- **Jinja / Dynamic SQL Templating:** Dynamic SQL string templates (e.g., `{% if %}` altering table names) break static AST verification and are intentionally excluded.
- **Built-in User Management / OAuth2 IdP:** Deploy behind an API gateway (NGINX, Kong, Cloudflare Access, Azure APIM) for OAuth2/JWT/SSO.
- **Distributed Caching (Redis):** `v0.1`–`v0.3` use in-memory TTL caching; Redis may be considered in `v0.4+`.

---

## 7. Success Metrics

- **Time to First Endpoint:** `< 60 seconds` from `pip install sql-to-api` to a working Swagger UI endpoint.
- **CI Adoption:** `sql-to-api validate` catches 100% of malformed metadata, duplicate endpoints, and non-`SELECT` statements in PR checks.
- **T-SQL Parity:** 100% of pagination integration tests pass identically across SQLite, DuckDB, PostgreSQL, and SQL Server.
- **Zero Critical Security Findings:** Clean pass on static analysis (`ruff`, `mypy`) and SQL injection / auth bypass test suites.
