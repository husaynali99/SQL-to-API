# SQL-to-API

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-2563EB.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-16A34A.svg)](LICENSE)
[![Distribution: GitHub](https://img.shields.io/badge/Distribution-GitHub-111827.svg)](https://github.com/husaynali99/sql-to-api)

**Turn parameterized `.sql` files into safe, documented, paginated REST APIs, an interactive Query Studio, and read-only MCP tools.**

- **Official Repository:** `https://github.com/husaynali99/sql-to-api` *(GitHub-first distribution — not hosted on PyPI)*

---

## Key Capabilities

- **SQL-to-REST Generation:** Drop `.sql` files into a folder and serve typed, paginated `GET /api/*` endpoints with Swagger UI (`/docs`).
- **Strict Read-Only AST Guardrail (`sqlglot`):** Only single-statement `SELECT`, `WITH ... SELECT`, `UNION`, `INTERSECT`, and `EXCEPT` are allowed.
- **First-Class T-SQL & Multi-DB Support:** SQLite, DuckDB, PostgreSQL (`LIMIT/OFFSET`), and SQL Server (`ORDER BY` extraction + `OFFSET/FETCH`).
- **Built-in Query Studio (`/studio`):** Zero-code web console for analysts (table view + 1-click CSV export) and engineers (JSON + cURL).
- **MCP Integration (`--mcp`):** Exposes the same validated queries at `GET /mcp/tools` and `POST /mcp/call`.
- **Observability & Diagnostics:** `GET /health`, `GET /metrics`, `X-Request-ID`, `X-Response-Time-Ms`, `X-Cache`, and `sql-to-api doctor`.

---

## Installation (GitHub)

> **Note:** SQL-to-API is distributed via **GitHub** (`husaynali99/sql-to-api`) and is not published on PyPI.

### Method A: Clone and Install Locally (Recommended)

```powershell
git clone https://github.com/husaynali99/sql-to-api.git
cd sql-to-api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install .
sql-to-api --help
```

### Method B: Install Directly from GitHub

```bash
python -m pip install "git+https://github.com/husaynali99/sql-to-api.git"
```

Install optional database drivers as needed:

```bash
python -m pip install ".[postgres]"   # PostgreSQL (psycopg)
python -m pip install ".[mssql]"      # SQL Server (pyodbc)
python -m pip install ".[duckdb]"     # DuckDB
```

### Method C: Docker

```bash
docker compose up -d
```

---

## 60-Second Quick Start

```powershell
sql-to-api init ./my-api
sql-to-api validate ./my-api/queries
$env:DATABASE_URL = "sqlite:///./demo.db"
$env:SQL_API_KEY = "dev-secret-key"
sql-to-api doctor ./my-api/queries --database-url $env:DATABASE_URL
sql-to-api serve ./my-api/queries --port 8000 --mcp
```

Open:
- **Query Studio:** `http://127.0.0.1:8000/studio`
- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **Health Check:** `http://127.0.0.1:8000/health`

---

## Documentation & Interactive Website

- [Interactive Documentation Website](website/index.html) — Classic three-column documentation, light/dark themes, animated workflow, SQL playground, and architecture explorer.
- [Full User Manual & Developer Docs](website/docs/index.html)
- [Architecture](docs/ARCHITECTURE.md) | [API Spec](docs/API_SPEC.md) | [Security](docs/SECURITY.md) | [Contributing](docs/CONTRIBUTING.md) | [Changelog](CHANGELOG.md)

## Development & Testing

```bash
python -m pip install -e ".[dev]"
ruff check src tests
ruff format --check src tests
mypy src/sql_to_api
pytest -v
sql-to-api validate tests/fixtures/valid
```

## License

MIT — see [LICENSE](LICENSE).
