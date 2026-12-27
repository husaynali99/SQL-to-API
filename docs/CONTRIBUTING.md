# Contributing to `sql-to-api`

Thank you for contributing to `sql-to-api`! This guide covers local development setup, pull request expectations, the database test matrix, and the PyPI release process.

---

## 1. Local Development Setup

Requires **Python 3.11+**.

```bash
# 1. Clone the repository
git clone https://github.com/husaynali99/sql-to-api.git
cd sql-to-api

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\Activate.ps1     # Windows PowerShell

# 3. Install in editable mode with all dev & optional extras
pip install -e ".[dev,duckdb,postgres,mcp]"
```

---

## 2. Pull Request Expectations

Before opening a PR, ensure all local checks pass:

```bash
ruff check src tests
ruff format --check src tests
mypy src/sql_to_api
pytest -v
```

### PR Checklist
- [ ] Follows the module boundaries in [docs/ARCHITECTURE.md](ARCHITECTURE.md) and API contract in [docs/API_SPEC.md](API_SPEC.md).
- [ ] Respects all security invariants in [AGENTS.md](../AGENTS.md) (bound parameters only, `sqlglot` AST check, `secrets.compare_digest`).
- [ ] Includes unit tests for new behavior and regression tests for bug fixes.
- [ ] Updates relevant documentation if CLI flags, env vars, or metadata directives change.
- [ ] Keeps PRs focused and atomic.

---

## 3. Database Test Matrix

- **Unit & Default CI Tests (`pytest`):** Run against **SQLite** (built-in) and **DuckDB** (in-memory) with zero external services required.
- **Dialect SQL Generation Tests (`tests/test_dialects.py`):** Verify generated SQL ASTs for **SQLite**, **DuckDB**, **PostgreSQL**, and **SQL Server (T-SQL)** using `sqlglot`.
- **Integration Tests (Optional / CI Services):**
  - **PostgreSQL:** `DATABASE_URL="postgresql+psycopg://postgres:postgres@localhost:5432/testdb" pytest -m integration`
  - **SQL Server:** `DATABASE_URL="mssql+pyodbc://sa:YourStrong!Passw0rd@localhost:1433/master?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes" pytest -m integration`

CI runs the unit matrix across Python `3.11`, `3.12`, and `3.13` on `ubuntu-latest` (plus `windows-latest` smoke tests).

---

## 4. Release Process (PyPI via GitHub Actions)

`sql-to-api` uses **PyPI Trusted Publishing (OIDC)** via `.github/workflows/release.yml` — no long-lived PyPI API tokens are stored in GitHub Secrets.

1. Update `__version__` in `src/sql_to_api/__init__.py` (or `pyproject.toml`) and update `CHANGELOG.md`.
2. Merge the release PR to `main` and verify CI is green.
3. Create and push a semantic version tag:
   ```bash
   git tag -a v0.1.0 -m "Release v0.1.0"
   git push origin v0.1.0
   ```
4. GitHub Actions (`release.yml`) automatically:
   - Runs `ruff`, `mypy`, and `pytest`.
   - Builds sdist and wheel via `python -m build` (`hatchling`).
   - Publishes to PyPI using `pypa/gh-action-pypi-publish@release/v1`.
   - Creates a GitHub Release with auto-generated release notes.
