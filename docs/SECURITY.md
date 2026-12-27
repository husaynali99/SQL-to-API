# Security & Threat Model — `sql-to-api`

`sql-to-api` exposes database queries over HTTP and MCP. Security is enforced through **defense-in-depth**: strict database-level read-only permissions combined with application-layer AST validation, parameterized execution, constant-time authentication, and resource caps.

---

## 1. Threat Model & Mandatory Mitigations

| Threat | Attack Vector | Mandatory Mitigation in `sql-to-api` |
| :--- | :--- | :--- |
| **SQL Injection (SQLi)** | Attacker passes `region=EMEA' OR '1'='1; DROP TABLE orders--` in query string. | **100% Bound Parameters:** All user inputs and pagination values (`:_limit`, `:_offset`) are passed via SQLAlchemy bind parameters. Zero string interpolation is permitted anywhere in the codebase. |
| **Write / DDL Execution via `.sql` Files** | Accidental or malicious `.sql` file containing `DELETE`, `UPDATE`, `DROP`, `EXEC`, `SELECT ... INTO`, or stacked statements (`SELECT 1; DROP TABLE x`). | **AST Read-Only Guardrail (`sqlglot`):** Every `.sql` file is parsed at startup and in `sql-to-api validate`. Only single-statement `SELECT`/`UNION`/`INTERSECT`/`EXCEPT` (including CTEs) is allowed. Write/command AST nodes are recursively rejected. |
| **Timing Attacks on Credentials** | Attacker measures response time differences to brute-force `SQL_API_KEY` or `SQL_API_PASS`. | **Constant-Time Comparison:** `auth.py` exclusively uses `secrets.compare_digest()` on UTF-8 encoded bytes for all username, password, and API key checks. |
| **Accidental Unauthenticated Exposure** | Operator deploys `sql-to-api` forgetting to set auth environment variables. | **Fail-Closed Startup:** Server refuses to boot if neither `SQL_API_KEY` nor (`SQL_API_USER` + `SQL_API_PASS`) is set, unless `--no-auth` or `SQL_API_ALLOW_ANONYMOUS=true` is explicitly configured. |
| **Denial of Service (DoS) via Heavy Queries** | Client requests `limit=10000000` or hammers an expensive aggregation query repeatedly. | **Row Caps, Timeouts & TTL Caching:** `limit` is strictly capped at `SQL_API_MAX_LIMIT` (default `1000`); queries enforce `SQL_API_QUERY_TIMEOUT` (default `30`s); expensive queries support `-- cache_seconds: N` with bounded LRU cache (`SQL_API_CACHE_MAX_ENTRIES`). |
| **Credential & Schema Leakage** | Database error message or stack trace exposes `DATABASE_URL`, password, or internal table structure. | **Sanitized Error Handling:** HTTP `500` responses return a generic error envelope (`"Database query execution failed"`). Detailed exceptions are logged server-side with `DATABASE_URL` credentials redacted. |
| **AI Agent Prompt Injection (MCP)** | Malicious data in a prompt instructs an AI agent to run arbitrary SQL or mutate data. | **Static Curated Tools Only:** `--mcp` never exposes a raw `run_sql` tool. Agents can only invoke pre-validated, read-only `QuerySpec` tools with typed, bound parameters. |

---

## 2. Production Deployment Checklist

Before deploying `sql-to-api` to staging or production, verify every item below:

- [ ] **Dedicated Read-Only DB Role:** Create a database user with `SELECT`-only privileges on only the specific tables/views required. Never use `sa`, `postgres`, `dbo`, or an admin role.
  - *PostgreSQL example:*
    ```sql
    CREATE ROLE sql_api_ro WITH LOGIN PASSWORD 'strong-random-password';
    GRANT CONNECT ON DATABASE analytics TO sql_api_ro;
    GRANT USAGE ON SCHEMA reporting TO sql_api_ro;
    GRANT SELECT ON ALL TABLES IN SCHEMA reporting TO sql_api_ro;
    ```
  - *SQL Server example:*
    ```sql
    CREATE LOGIN sql_api_ro WITH PASSWORD = 'StrongRandomPassword!123';
    USE AnalyticsDB;
    CREATE USER sql_api_ro FOR LOGIN sql_api_ro;
    ALTER ROLE db_datareader ADD MEMBER sql_api_ro;
    ```
- [ ] **HTTPS / TLS Termination:** Always run `sql-to-api` behind a reverse proxy (NGINX, Caddy, Traefik, AWS ALB, Azure Container Apps) with TLS 1.2+ enabled so Basic Auth headers and `X-API-Key` are encrypted in transit.
- [ ] **Strong Credentials:** Generate `SQL_API_KEY` or `SQL_API_PASS` with at least 32 bytes of entropy (`python -c "import secrets; print(secrets.token_urlsafe(32))"`). Inject via secret manager, never commit `.env` files to Git.
- [ ] **CI Validation Gate:** Run `sql-to-api validate ./queries` in GitHub Actions on every pull request touching `.sql` files.
- [ ] **Rate Limiting:** Configure IP/key rate limiting at the reverse proxy or API gateway layer (e.g., 60 req/min per client).
- [ ] **Query Timeouts:** Set `SQL_API_QUERY_TIMEOUT` (e.g., `15`–`30` seconds) and match database-level `statement_timeout` (PostgreSQL) or resource governor limits (SQL Server).
- [ ] **Network Isolation:** Bind `sql-to-api` to `127.0.0.1` or a private VPC/Docker network; expose only the TLS reverse proxy publicly.

---

## 3. Reporting Security Vulnerabilities

Do not open public GitHub issues for security vulnerabilities. Report them privately via GitHub Security Advisories or email the maintainers directly. We aim to acknowledge reports within 48 hours.
