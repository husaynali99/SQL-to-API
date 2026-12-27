# API Specification — `sql-to-api`

This document defines the exact HTTP contract, authentication headers, pagination envelope, `/health` schema, and error responses for `sql-to-api`.

---

## 1. Authentication

All `/api/*` endpoints (and `/mcp` when enabled) require authentication unless `--no-auth` or `SQL_API_ALLOW_ANONYMOUS=true` is set.

Two schemes are supported (if both are configured, either valid credential grants access):

### Option A: API Key Header (`SQL_API_KEY`)
```http
X-API-Key: <your-api-key>
```

### Option B: HTTP Basic Auth (`SQL_API_USER` + `SQL_API_PASS`)
```http
Authorization: Basic <base64(user:pass)>
```

- **Unauthenticated Endpoints:** `GET /health`, `GET /docs`, `GET /redoc`, `GET /openapi.json`.
- **Failed Auth Response:** HTTP `401 Unauthorized` with `WWW-Authenticate: Basic realm="sql-to-api"` header (when Basic Auth is enabled) and JSON error body.

---

## 2. Query Endpoints (`GET /api/...`)

Each valid `.sql` file registers a `GET` endpoint.

### URL Mapping
- Default: `queries/sales/daily_revenue.sql` → `GET /api/sales/daily_revenue`
- Override: `-- endpoint: /sales/daily-revenue` → `GET /api/sales/daily-revenue`
- Override with `/api` prefix: `-- endpoint: /api/v1/sales` → `GET /api/v1/sales` (no double prefixing)

### Reserved Query Parameters
Every query endpoint automatically accepts:

| Parameter | Type | Default | Constraints | Description |
| :--- | :--- | :--- | :--- | :--- |
| `limit` | `integer` | `100` (`SQL_API_DEFAULT_LIMIT`) | `1 <= limit <= SQL_API_MAX_LIMIT` (default `1000`) | Maximum rows to return. |
| `offset` | `integer` | `0` | `offset >= 0` | Number of rows to skip. |

### Custom Query Parameters
Defined via `-- param <name>: <type> [required] [default=<val>]`:

| SQL Metadata Type | OpenAPI Type / Format | Example Valid Value |
| :--- | :--- | :--- |
| `str` | `string` | `EMEA` |
| `int` | `integer` | `42` |
| `float` | `number` | `19.95` |
| `bool` | `boolean` | `true`, `false`, `1`, `0` |
| `date` | `string` (`format: date`) | `2025-01-15` |
| `datetime` | `string` (`format: date-time`) | `2025-01-15T14:30:00Z` |

### Success Response (`200 OK`)

```json
{
  "endpoint": "/api/sales/daily-revenue",
  "limit": 2,
  "offset": 0,
  "count": 2,
  "data": [
    {
      "order_date": "2025-01-15",
      "region": "EMEA",
      "order_count": 42,
      "total_revenue": 18450.0
    },
    {
      "order_date": "2025-01-14",
      "region": "EMEA",
      "order_count": 37,
      "total_revenue": 15920.5
    }
  ]
}
```

| Field | Type | Description |
| :--- | :--- | :--- |
| `endpoint` | `string` | Canonical path of the executed endpoint. |
| `limit` | `integer` | Effective `limit` applied to the query. |
| `offset` | `integer` | Effective `offset` applied to the query. |
| `count` | `integer` | Exact number of rows in `data` (`len(data)`). |
| `data` | `array<object>` | List of row objects (`column_name -> value`). |

**Response Headers:**
- `X-Cache`: `HIT` | `MISS` | `BYPASS` (when `cache_seconds == 0`)

---

## 3. Health Endpoint (`GET /health`)

Unauthenticated liveness and database connectivity check.

### Healthy (`200 OK`)
```json
{
  "status": "ok",
  "database": "connected",
  "dialect": "tsql",
  "endpoints_loaded": 5,
  "version": "0.1.0"
}
```

### Unhealthy (`503 Service Unavailable`)
Returned when the database ping (`SELECT 1`) fails:
```json
{
  "status": "error",
  "database": "disconnected",
  "dialect": "tsql",
  "endpoints_loaded": 5,
  "version": "0.1.0"
}
```

---

## 4. Error Response Contract

All error responses use a consistent JSON structure:

```json
{
  "error": {
    "code": "UNAUTHORIZED",
    "message": "Invalid or missing authentication credentials",
    "details": null
  }
}
```

### Standard HTTP Status Codes

| Status | `error.code` | When Returned | Example `message` |
| :--- | :--- | :--- | :--- |
| `400` | `BAD_REQUEST` | Malformed request or invalid query state. | `"Invalid request parameters"` |
| `401` | `UNAUTHORIZED` | Missing or invalid Basic Auth / `X-API-Key`. | `"Invalid or missing authentication credentials"` |
| `422` | `VALIDATION_ERROR` | Missing required param, wrong param type, or `limit`/`offset` out of bounds. `details` contains Pydantic field errors. | `"Request parameter validation failed"` |
| `500` | `DATABASE_ERROR` | Database execution failure or query timeout (never exposes raw SQL or credentials). | `"Database query execution failed"` |
| `503` | `SERVICE_UNAVAILABLE` | Database unreachable during `/health` check. | `"Database connection unavailable"` |

### Example `422 Unprocessable Entity` Response

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request parameter validation failed",
    "details": [
      {
        "loc": ["query", "region"],
        "msg": "Field required",
        "type": "missing"
      }
    ]
  }
}
```
