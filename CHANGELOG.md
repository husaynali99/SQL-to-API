# Changelog

All notable changes to **SQL-to-API** (`husaynali99/sql-to-api`) are documented in this file.

## [0.3.0] - 2026-12-27

### Added
- Built-in **Query Studio** (`GET /studio`) backed by `GET /api/_catalog` with Analyst Mode (table + CSV export) and Engineer Mode (JSON + cURL).
- **Observability & Tracing:** `GET /metrics`, `X-Request-ID`, `X-Response-Time-Ms`, and `X-Cache` headers.
- **MCP Integration (`--mcp`):** Authenticated `GET /mcp/tools` and `POST /mcp/call` endpoints.
- **Diagnostics CLI:** `sql-to-api doctor` checking Python, AST validation, auth config, and DB connectivity.
- **Production Containerization:** Non-root multi-stage `Dockerfile` and `docker-compose.yml`.
- **GitHub-First Distribution & Classic Three-Column Documentation Website** with light/dark themes, animated workflow, interactive SQL playground, and architecture explorer.
