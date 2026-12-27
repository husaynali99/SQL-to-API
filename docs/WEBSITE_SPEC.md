# Website Specification — `sql-to-api` (`website/index.html`)

This document specifies the exact design, visual tokens, sections, and interactive behavior for the single-file product and documentation website (`website/index.html`).

---

## 1. Technical & Visual Design Tokens

- **Deliverable:** Single self-contained `website/index.html` (zero build step required; deployable directly to GitHub Pages, Cloudflare Pages, or Netlify).
- **Styling:** Tailwind CSS via CDN (`https://cdn.tailwindcss.com`) with inline `tailwind.config` extending colors and fonts.
- **Typography:**
  - UI / Headings: `Inter` (Google Fonts: weights 400, 500, 600, 700, 800)
  - Code / SQL / Terminal: `JetBrains Mono` (Google Fonts: weights 400, 500, 600)
- **Color Palette (Dark Mode First):**
  - Page Background: `#0B1118` (Dark Slate)
  - Surface / Cards: `#111A24` with `1px solid #1E2D3D` border
  - Primary Accent (Cyan): `#00AAE7` (hover: `#1EC2FF`, soft glow: `rgba(0, 170, 231, 0.15)`)
  - Secondary / Success Accent (Green): `#31B34A` (badges, valid AST state, `200 OK`)
  - Danger / Blocked Accent (Red): `#EF4444` (blocked `DELETE` security test)
  - Primary Text: `#F1F5F9` | Secondary Text: `#94A3B8` | Muted Text: `#64748B`
- **Responsiveness:** Fully responsive across mobile (`375px`), tablet (`768px`), and desktop (`1280px+`).

---

## 2. Page Sections (Top to Bottom)

### Section 1: Sticky Navbar
- Left: `sql-to-api` wordmark with subtle cyan database-to-API icon.
- Center links: `Workflow`, `Playground`, `Security`, `Quickstart`, `Roadmap`.
- Right: GitHub star button + `pip install` anchor button.

### Section 2: Hero Section
- Pill badge: `Open Source · MIT · Python 3.11+ · REST + MCP`
- Headline: **"Turn `.sql` files into safe REST APIs & MCP tools."**
- Subheadline: One sentence explaining zero-config FastAPI serving, AST read-only validation, first-class SQL Server T-SQL pagination, and AI agent readiness.
- **Install Snippet Bar:** `pip install sql-to-api` in `JetBrains Mono` with a working **Copy** button that swaps to `"Copied!"` (green `#31B34A`) for 2 seconds.
- Dual CTAs: **"Try Live Playground"** (scrolls to `#playground`) and **"Read the Docs"** (links to GitHub/README).

### Section 3: 3-Step Visual Workflow
Three equal cards connected by subtle directional arrows on desktop:
1. **01 · Write SQL:** Drop parameterized `.sql` files with `-- param` and `-- cache_seconds` comments into `./queries`.
2. **02 · Run CLI:** Execute `sql-to-api serve ./queries --mcp` with `DATABASE_URL` and `SQL_API_KEY`.
3. **03 · Consume Anywhere:** Call paginated `/api/*` JSON endpoints, browse `/docs` Swagger UI, or connect AI agents via `/mcp`.

### Section 4: Interactive Client-Side SQL → API Playground (`#playground`)
100% client-side JavaScript simulation (no backend required) with two side-by-side panes on desktop (stacked on mobile):

- **Top Controls Bar:**
  - **Preset Selector (3 presets):**
    1. `Daily Revenue (Parameterized)` — `SELECT` with `:region`, `:start_date`, `ORDER BY order_date DESC`, `-- cache_seconds: 60`.
    2. `Top Customers (CTE)` — `WITH ranked AS (...) SELECT ...` demonstrating CTE support.
    3. `Blocked DELETE (Security Test)` — `DELETE FROM orders WHERE region = :region` demonstrating AST rejection.
  - **Dialect Toggle:** `PostgreSQL` (`LIMIT :_limit OFFSET :_offset`) vs. `SQL Server (T-SQL)` (extracts outer `ORDER BY` + `OFFSET :_offset ROWS FETCH NEXT :_limit ROWS ONLY`).
- **Left Pane (SQL Editor):**
  - Editable `<textarea>` in `JetBrains Mono` showing the active `.sql` file.
  - Live AST Status Badge:
    - Green (`#31B34A`): `✓ AST Valid · Read-Only SELECT`
    - Red (`#EF4444`): `✕ AST Blocked · Write/DDL Statement Rejected` (triggers whenever SQL contains `DELETE`, `INSERT`, `UPDATE`, `DROP`, `ALTER`, `EXEC`, `TRUNCATE`, or multiple statements separated by `;`).
- **Right Pane (Live Output Tabs):**
  Four interactive tabs that update live as the user switches presets, edits SQL, or toggles dialect:
  1. **`JSON Response`** — Shows exact `200 OK` pagination envelope (`endpoint`, `limit`, `offset`, `count`, `data`) or `400/Startup Blocked` error banner for the `DELETE` preset.
  2. **`Paginated SQL`** — Shows the exact wrapped SQL generated for the selected dialect (`LIMIT/OFFSET` vs. T-SQL `ORDER BY` extraction + `OFFSET/FETCH`).
  3. **`cURL`** — Ready-to-copy `curl -H "X-API-Key: ..." "http://127.0.0.1:8000/api/..."` command.
  4. **`MCP Tool`** — Shows the generated MCP tool JSON schema (`name`, `description`, `inputSchema`) exposed when `--mcp` is enabled.

### Section 5: Dual Audience Switcher ("For Analysts" vs. "For Engineers")
Segmented toggle button switching between two tailored views:
- **For Analysts:** Highlights SQL-first workflow, zero Python required, automatic Swagger UI `/docs`, Excel/PowerBI/Sheets JSON consumption, and clear parameter validation errors.
- **For Engineers:** Highlights Git-versioned SQL, `sql-to-api validate` in CI/CD, `sqlglot` AST guardrails, T-SQL `OFFSET/FETCH` parity, TTL caching, `secrets.compare_digest` auth, and Docker/MCP deployment.

### Section 6: Security Guardrails Grid
4-card grid summarizing:
1. `sqlglot` AST Read-Only Validation
2. 100% SQLAlchemy Bound Parameters
3. Fail-Closed Auth (`secrets.compare_digest`)
4. Row Caps, Timeouts & Read-Only DB Role Reminder

### Section 7: Quickstart & Roadmap
- Compact 3-command Quickstart block (`pip install`, `export DATABASE_URL`, `sql-to-api serve`).
- 3-column Roadmap (`v0.1` Core MVP, `v0.2` T-SQL + Cache + API Keys, `v0.3` MCP Server + Website).

### Section 8: Footer
- MIT License notice, links to GitHub, PyPI, `SECURITY.md`, and `CONTRIBUTING.md`.
