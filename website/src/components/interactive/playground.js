/* Reusable Interactive SQL-to-API Playground (Client-Side Demonstration) */
(function (global) {
  "use strict";
  const NS = (global.SqlToApi = global.SqlToApi || {});

  const PRESETS = {
    revenue: {
      file: "queries/sales/daily_revenue.sql",
      sql: "-- endpoint: /sales/daily-revenue\n-- param region: str required\n-- param start_date: date default=2025-01-01\n-- cache_seconds: 60\n\nSELECT order_date, region, COUNT(order_id) AS orders, SUM(amount_usd) AS revenue\nFROM orders\nWHERE region = :region AND order_date >= :start_date\nGROUP BY order_date, region\nORDER BY order_date DESC",
    },
    cte: {
      file: "queries/top_customers.sql",
      sql: "-- param min_spend: float default=1000\n\nWITH totals AS (\n  SELECT customer_id, SUM(amount_usd) AS spend FROM orders GROUP BY customer_id\n)\nSELECT customer_id, spend FROM totals WHERE spend >= :min_spend ORDER BY spend DESC",
    },
    delete: {
      file: "queries/invalid/delete_orders.sql",
      sql: "DELETE FROM orders WHERE region = :region",
    },
  };

  NS.mountPlayground = function (container) {
    if (!container) return;
    let dialect = "postgres";
    let tab = "json";

    container.innerHTML = `
      <div style="display:flex;flex-wrap:wrap;gap:8px;justify-content:space-between;margin-bottom:0.75rem;">
        <select data-pg-preset aria-label="SQL Preset" style="padding:0.4rem 0.65rem;border-radius:7px;border:1px solid var(--border);background:var(--article-bg);color:var(--text);font-size:0.8rem;">
          <option value="revenue">Daily Revenue (Parameterized)</option>
          <option value="cte">Top Customers (CTE)</option>
          <option value="delete">Blocked DELETE (Security Test)</option>
        </select>
        <div style="display:flex;gap:6px;">
          <button data-pg-dialect="postgres" class="pill-tab active">PostgreSQL</button>
          <button data-pg-dialect="tsql" class="pill-tab">SQL Server (T-SQL)</button>
        </div>
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;font-size:0.78rem;">
        <span class="font-mono" data-pg-file style="color:var(--text-secondary);"></span>
        <span class="font-mono" data-pg-badge aria-live="polite" style="padding:2px 8px;border-radius:999px;font-weight:600;"></span>
      </div>
      <textarea data-pg-input rows="10" aria-label="SQL Query Editor" style="width:100%;padding:0.8rem;border-radius:8px;border:1px solid var(--border);background:var(--code-bg);color:var(--code-text);font-family:'JetBrains Mono',monospace;font-size:0.8rem;"></textarea>
      <div data-pg-params class="font-mono" style="font-size:0.75rem;color:var(--text-secondary);margin:0.5rem 0 0.85rem;"></div>
      <div style="display:flex;gap:6px;margin-bottom:8px;flex-wrap:wrap;">
        <button data-pg-tab="json" class="pill-tab active">JSON Response</button>
        <button data-pg-tab="sql" class="pill-tab">Paginated SQL</button>
        <button data-pg-tab="curl" class="pill-tab">cURL</button>
        <button data-pg-tab="mcp" class="pill-tab">MCP Tool</button>
      </div>
      <div class="code-block">
        <button class="copy-btn" data-pg-copy>Copy</button>
        <pre data-pg-out></pre>
      </div>
    `;

    const presetEl = container.querySelector("[data-pg-preset]");
    const fileEl = container.querySelector("[data-pg-file]");
    const badgeEl = container.querySelector("[data-pg-badge]");
    const inputEl = container.querySelector("[data-pg-input]");
    const paramsEl = container.querySelector("[data-pg-params]");
    const outEl = container.querySelector("[data-pg-out]");

    function render() {
      const sql = inputEl.value;
      const body = sql.split("\n").filter((l) => !l.trim().startsWith("--")).join("\n").trim();
      const params = [...new Set([...body.matchAll(/(?<!:):([a-zA-Z_][a-zA-Z0-9_]*)/g)].map((m) => m[1]))];
      paramsEl.textContent = "Bound parameters: " + (params.length ? params.map((p) => ":" + p).join(", ") + ", " : "") + ":_limit, :_offset";

      const blocked = /\b(DELETE|INSERT|UPDATE|DROP|ALTER|TRUNCATE|EXEC|MERGE)\b/i.test(body) || body.split(";").filter((s) => s.trim()).length > 1;
      if (blocked) {
        badgeEl.style.background = "var(--error-soft)";
        badgeEl.style.color = "var(--error)";
        badgeEl.textContent = "✕ AST Blocked";
        outEl.textContent = JSON.stringify({ error: { code: "AST_VALIDATION_FAILED", message: "Only single-statement SELECT/CTE/UNION queries are permitted." } }, null, 2);
        return;
      }

      badgeEl.style.background = "var(--success-soft)";
      badgeEl.style.color = "var(--success)";
      badgeEl.textContent = "✓ AST Valid";

      if (tab === "json") {
        outEl.textContent = JSON.stringify({ endpoint: "/api/sales/daily-revenue", limit: 2, offset: 0, count: 1, data: [{ order_date: "2025-01-15", region: "EMEA", orders: 42, revenue: 18450.0 }] }, null, 2);
      } else if (tab === "sql") {
        if (dialect === "tsql") {
          const m = body.match(/ORDER\s+BY\s+([\s\S]+)$/i);
          const ord = m ? m[1].trim() : "(SELECT NULL)";
          const inner = m ? body.slice(0, m.index).trim() : body;
          outEl.textContent = `SELECT * FROM (\n${inner}\n) AS _sql_to_api_subq\nORDER BY ${ord}\nOFFSET :_offset ROWS FETCH NEXT :_limit ROWS ONLY`;
        } else {
          outEl.textContent = `SELECT * FROM (\n${body}\n) AS _sql_to_api_subq\nLIMIT :_limit OFFSET :_offset`;
        }
      } else if (tab === "curl") {
        outEl.textContent = 'curl -H "X-API-Key: dev-secret-key" "http://127.0.0.1:8000/api/sales/daily-revenue?region=EMEA&limit=2"';
      } else {
        outEl.textContent = JSON.stringify({ name: "sales_daily_revenue", description: "Read-only SQL query", inputSchema: { type: "object", properties: { region: { type: "string" }, limit: { type: "integer", default: 100 } }, required: ["region"] } }, null, 2);
      }
    }

    function loadPreset() {
      const p = PRESETS[presetEl.value];
      fileEl.textContent = p.file;
      inputEl.value = p.sql;
      render();
    }

    presetEl.addEventListener("change", loadPreset);
    inputEl.addEventListener("input", render);
    container.querySelectorAll("[data-pg-dialect]").forEach((btn) => {
      btn.addEventListener("click", () => {
        dialect = btn.dataset.pgDialect;
        container.querySelectorAll("[data-pg-dialect]").forEach((b) => b.classList.toggle("active", b === btn));
        render();
      });
    });
    container.querySelectorAll("[data-pg-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        tab = btn.dataset.pgTab;
        container.querySelectorAll("[data-pg-tab]").forEach((b) => b.classList.toggle("active", b === btn));
        render();
      });
    });
    container.querySelector("[data-pg-copy]").addEventListener("click", (e) => NS.copyText(outEl.textContent, e.currentTarget));

    loadPreset();
  };
})(window);
