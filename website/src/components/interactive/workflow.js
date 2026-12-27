/* Animated Request Lifecycle & 10-Component Architecture Explorer */
(function (global) {
  "use strict";
  const NS = (global.SqlToApi = global.SqlToApi || {});

  const STAGES = [
    { title: "1. SQL File", io: "queries/sales/daily_revenue.sql", detail: "Analysts write parameterized SQL with -- param and -- cache_seconds directives." },
    { title: "2. AST Validation", io: "sqlglot.parse(sql, read=dialect)", detail: "Parser verifies single-statement read-only SELECT/CTE/UNION and blocks DML/DDL/EXEC." },
    { title: "3. Authentication", io: "secrets.compare_digest(header, key)", detail: "Fail-closed startup enforces X-API-Key or HTTP Basic Auth in constant time." },
    { title: "4. Parameter Binding", io: "text(sql), {'region': 'EMEA', '_limit': 50}", detail: "All user inputs and pagination bounds use SQLAlchemy bind parameters." },
    { title: "5. DB & Cache", io: "TTLCache + SQLAlchemy Engine", detail: "Checks thread-safe LRU TTL cache first; on miss, runs dialect-paginated SQL." },
    { title: "6. JSON + Tracing", io: "200 OK · X-Cache · X-Request-ID", detail: "Returns pagination envelope with latency and correlation headers." },
  ];

  const ARCH = [
    { name: "1. SQL Query Files", file: "queries/**/*.sql", desc: "Git-versioned read-only SQL files with leading metadata comments." },
    { name: "2. SQL Parser", file: "src/sql_to_api/parser.py", desc: "Discovers .sql files, parses directives, extracts :params, checks duplicates." },
    { name: "3. AST Validation", file: "parser.py (sqlglot)", desc: "Recursively blocks Insert, Update, Delete, Drop, Alter, Create, Exec, SELECT INTO." },
    { name: "4. Dialects", file: "src/sql_to_api/dialects.py", desc: "Auto-detects SQLite/DuckDB/Postgres/T-SQL; extracts outer ORDER BY for T-SQL." },
    { name: "5. Authentication", file: "src/sql_to_api/auth.py", desc: "Constant-time X-API-Key and HTTP Basic Auth with fail-closed startup." },
    { name: "6. REST API Layer", file: "src/sql_to_api/app.py", desc: "FastAPI factory registering typed GET routes, /health, /studio, /api/_catalog." },
    { name: "7. DB Execution", file: "src/sql_to_api/db.py", desc: "SQLAlchemy 2.0 engine with pool_pre_ping, timeouts, and sanitized 500 errors." },
    { name: "8. Cache Layer", file: "src/sql_to_api/cache.py", desc: "Thread-safe in-memory TTL cache with LRU eviction." },
    { name: "9. Observability", file: "src/sql_to_api/observability.py", desc: "Per-endpoint metrics at GET /metrics plus X-Request-ID and X-Response-Time-Ms." },
    { name: "10. MCP Server", file: "src/sql_to_api/mcp_server.py", desc: "Exposes validated QuerySpecs as read-only MCP tools (/mcp/tools, /mcp/call)." },
  ];

  NS.mountWorkflow = function (container) {
    if (!container) return () => {};
    let idx = 0;
    let timer = null;
    const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    container.innerHTML = `
      <div data-wf-btns style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:0.85rem;"></div>
      <div data-wf-detail style="padding:0.95rem;border-radius:8px;background:var(--article-bg);border:1px solid var(--border);"></div>
      <div style="display:flex;gap:8px;margin-top:0.85rem;">
        <button class="btn" data-wf-prev>&larr; Prev</button>
        <button class="btn btn-primary" data-wf-toggle>${reducedMotion ? "Play" : "Pause"}</button>
        <button class="btn" data-wf-next>Next &rarr;</button>
      </div>
    `;

    const btnsEl = container.querySelector("[data-wf-btns]");
    const detEl = container.querySelector("[data-wf-detail]");
    const toggleBtn = container.querySelector("[data-wf-toggle]");

    function render() {
      btnsEl.innerHTML = STAGES.map((s, i) => `<button class="pill-tab ${i === idx ? "active" : ""}" data-wf-i="${i}">${s.title}</button>`).join("");
      btnsEl.querySelectorAll("[data-wf-i]").forEach((b) => b.addEventListener("click", () => { idx = Number(b.dataset.wfI); render(); }));
      const s = STAGES[idx];
      detEl.innerHTML = `
        <div class="font-mono" style="font-size:0.76rem;color:var(--accent);font-weight:700;">${s.title}</div>
        <div class="font-mono" style="font-size:0.78rem;margin:0.35rem 0;color:var(--accent-2);">${s.io}</div>
        <div style="font-size:0.86rem;color:var(--text-secondary);">${s.detail}</div>
      `;
    }

    function start() {
      if (timer) return;
      timer = setInterval(() => {
        if (!document.hidden) {
          idx = (idx + 1) % STAGES.length;
          render();
        }
      }, 3200);
    }

    container.querySelector("[data-wf-prev]").addEventListener("click", () => { idx = (idx - 1 + STAGES.length) % STAGES.length; render(); });
    container.querySelector("[data-wf-next]").addEventListener("click", () => { idx = (idx + 1) % STAGES.length; render(); });
    toggleBtn.addEventListener("click", () => {
      if (timer) { clearInterval(timer); timer = null; toggleBtn.textContent = "Play"; }
      else { start(); toggleBtn.textContent = "Pause"; }
    });

    render();
    if (!reducedMotion) start();
    return () => { if (timer) clearInterval(timer); };
  };

  NS.mountArchitecture = function (container) {
    if (!container) return;
    container.innerHTML = `
      <div data-arch-grid style="display:grid;grid-template-columns:repeat(auto-fill,minmax(165px,1fr));gap:8px;"></div>
      <div data-arch-detail style="margin-top:0.95rem;padding:0.95rem;border-radius:8px;background:var(--article-bg);border:1px solid var(--border);"></div>
    `;
    const grid = container.querySelector("[data-arch-grid]");
    const detail = container.querySelector("[data-arch-detail]");

    function select(i) {
      grid.querySelectorAll("button").forEach((b, bi) => b.classList.toggle("active", bi === i));
      const c = ARCH[i];
      detail.innerHTML = `
        <div style="font-weight:700;font-size:0.95rem;">${c.name}</div>
        <div class="font-mono" style="font-size:0.78rem;color:var(--accent);margin:0.25rem 0;">${c.file}</div>
        <div style="font-size:0.86rem;color:var(--text-secondary);">${c.desc}</div>
      `;
    }

    grid.innerHTML = ARCH.map((c, i) => `<button class="pill-tab" style="text-align:left;" data-arch-i="${i}">${c.name}</button>`).join("");
    grid.querySelectorAll("[data-arch-i]").forEach((b) => b.addEventListener("click", () => select(Number(b.dataset.archI))));
    select(0);
  };
})(window);
