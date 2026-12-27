/* Structured Documentation Content — Separated from Presentation Logic */
(function (global) {
  "use strict";
  const NS = (global.SqlToApi = global.SqlToApi || {});

  function codeBlock(code) {
    const esc = code.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    return `<div class="code-block"><button class="copy-btn" onclick="copyText(this.nextElementSibling.textContent, this)">Copy</button><pre>${esc}</pre></div>`;
  }

  NS.DOC_GROUPS = [
    {
      name: "Getting Started",
      pages: [
        {
          id: "getting-started",
          title: "Introduction & GitHub Install",
          html: `
            <h1 style="font-size:1.95rem;font-weight:800;margin:0 0 0.7rem;">Getting Started with SQL-to-API</h1>
            <p style="color:var(--text-secondary);">SQL-to-API turns parameterized <code>.sql</code> files into secure, AST-validated, paginated REST endpoints, an interactive Query Studio, and read-only MCP tools.</p>
            <div class="callout callout-warn">
              <strong>GitHub-First Distribution:</strong> Distributed via <strong>GitHub</strong> (<code>https://github.com/husaynali99/sql-to-api</code>). Not hosted on PyPI.
            </div>
            <h2 id="install-clone">Clone &amp; Install Locally</h2>
            ${codeBlock("git clone https://github.com/husaynali99/sql-to-api.git\ncd sql-to-api\npython -m venv .venv\n.\\.venv\\Scripts\\Activate.ps1\npython -m pip install .\nsql-to-api --help")}
            <h2 id="install-direct">Install Directly from GitHub</h2>
            ${codeBlock('python -m pip install "git+https://github.com/husaynali99/sql-to-api.git"')}
            <h2 id="first-api">First API in 5 Minutes</h2>
            ${codeBlock('sql-to-api init ./my-api\nsql-to-api validate ./my-api/queries\n$env:DATABASE_URL="sqlite:///./demo.db"\n$env:SQL_API_KEY="dev-secret-key"\nsql-to-api serve ./my-api/queries --port 8000 --mcp')}
          `,
        },
        {
          id: "workflow",
          title: "Animated Request Lifecycle",
          interactive: "workflow",
          html: `
            <h1 style="font-size:1.95rem;font-weight:800;margin:0 0 0.7rem;">How SQL-to-API Works</h1>
            <p style="color:var(--text-secondary);">Step through the verified request pipeline from a <code>.sql</code> file to a paginated JSON response.</p>
            <div id="docWorkflowMount" class="card" style="background:var(--bg);margin-top:1rem;"></div>
          `,
        },
      ],
    },
    {
      name: "SQL Development",
      pages: [
        {
          id: "playground",
          title: "Interactive SQL Playground",
          interactive: "playground",
          html: `
            <h1 style="font-size:1.95rem;font-weight:800;margin:0 0 0.7rem;">Interactive SQL Playground</h1>
            <div class="callout"><strong>Client-Side Demonstration:</strong> Runs in your browser to demonstrate AST validation, parameter detection, and PostgreSQL/T-SQL pagination. Not connected to a live database.</div>
            <div id="docPlaygroundMount" class="card" style="background:var(--bg);margin-top:1rem;"></div>
          `,
        },
        {
          id: "sql-dialects",
          title: "Metadata, Dialects & Validation",
          html: `
            <h1 style="font-size:1.95rem;font-weight:800;margin:0 0 0.7rem;">SQL Metadata, Dialects &amp; Validation</h1>
            <h2 id="metadata">Comment Directives</h2>
            <table class="doc-table">
              <thead><tr><th>Directive</th><th>Example</th><th>Purpose</th></tr></thead>
              <tbody>
                <tr><td><code>-- description:</code></td><td><code>-- description: Daily revenue</code></td><td>OpenAPI, Query Studio, and MCP description.</td></tr>
                <tr><td><code>-- endpoint:</code></td><td><code>-- endpoint: /sales/daily</code></td><td>Custom path under <code>/api/</code>.</td></tr>
                <tr><td><code>-- param</code></td><td><code>-- param region: str required</code></td><td>Typed validation (<code>str, int, float, bool, date, datetime</code>).</td></tr>
                <tr><td><code>-- cache_seconds:</code></td><td><code>-- cache_seconds: 60</code></td><td>Per-query in-memory LRU TTL cache.</td></tr>
              </tbody>
            </table>
            <h2 id="tsql">SQL Server (T-SQL) vs. PostgreSQL</h2>
            <p style="color:var(--text-secondary);">For SQL Server (<code>tsql</code>), <code>dialects.py</code> extracts outer <code>ORDER BY</code> clauses and emits <code>OFFSET :_offset ROWS FETCH NEXT :_limit ROWS ONLY</code> while preserving <code>TOP</code> queries.</p>
            <div class="callout callout-danger"><strong>Read-Only Guardrail:</strong> Only single-statement <code>SELECT</code>, <code>WITH ... SELECT</code>, <code>UNION</code>, <code>INTERSECT</code>, and <code>EXCEPT</code> are permitted.</div>
          `,
        },
      ],
    },
    {
      name: "API, Studio & MCP",
      pages: [
        {
          id: "api",
          title: "REST API & Query Studio",
          html: `
            <h1 style="font-size:1.95rem;font-weight:800;margin:0 0 0.7rem;">REST API &amp; Query Studio</h1>
            <h2 id="envelope">Response Envelope</h2>
            ${codeBlock('{\n  "endpoint": "/api/sales/daily-revenue",\n  "limit": 2,\n  "offset": 0,\n  "count": 2,\n  "data": [...]\n}')}
            <h2 id="studio">Query Studio (<code>GET /studio</code>)</h2>
            <p style="color:var(--text-secondary);">Built-in zero-dependency web console backed by <code>GET /api/_catalog</code>. Includes Analyst Mode (clean table + 1-click CSV export) and Engineer Mode (JSON + cURL).</p>
          `,
        },
        {
          id: "mcp",
          title: "MCP Integration & Observability",
          html: `
            <h1 style="font-size:1.95rem;font-weight:800;margin:0 0 0.7rem;">MCP Integration &amp; Observability</h1>
            <h2 id="mcp-tools">MCP Endpoints (<code>--mcp</code>)</h2>
            ${codeBlock('curl -H "X-API-Key: dev-secret-key" http://127.0.0.1:8000/mcp/tools\ncurl -X POST -H "X-API-Key: dev-secret-key" -H "Content-Type: application/json" \\\n  -d \'{"name":"sales_daily_revenue","arguments":{"region":"EMEA","limit":5}}\' \\\n  http://127.0.0.1:8000/mcp/call')}
            <h2 id="metrics">Metrics &amp; Tracing</h2>
            <p style="color:var(--text-secondary);">Every response emits <code>X-Request-ID</code>, <code>X-Response-Time-Ms</code>, and <code>X-Cache</code>. Live counters are exposed at <code>GET /metrics</code> and liveness at <code>GET /health</code>.</p>
          `,
        },
      ],
    },
    {
      name: "Deployment & Reference",
      pages: [
        {
          id: "deployment",
          title: "Docker, CLI & Troubleshooting",
          html: `
            <h1 style="font-size:1.95rem;font-weight:800;margin:0 0 0.7rem;">Deployment, CLI &amp; Troubleshooting</h1>
            <h2 id="docker">Docker Compose</h2>
            ${codeBlock("docker compose up -d")}
            <h2 id="cli">CLI Reference</h2>
            ${codeBlock("sql-to-api init ./my-api\nsql-to-api validate ./queries --dialect tsql\nsql-to-api doctor ./queries --database-url sqlite:///./demo.db\nsql-to-api serve ./queries --host 0.0.0.0 --port 8000 --mcp")}
            <h2 id="troubleshooting">Troubleshooting</h2>
            <ul style="color:var(--text-secondary);font-size:0.88rem;padding-left:1.25rem;">
              <li><strong>Refusing to start without authentication:</strong> Set <code>SQL_API_KEY</code> or <code>SQL_API_USER</code>+<code>SQL_API_PASS</code> (or pass <code>--no-auth</code> locally).</li>
              <li><strong>AST validation failure:</strong> Run <code>sql-to-api validate ./queries</code> to inspect the exact file.</li>
              <li><strong>DB connection error:</strong> Run <code>sql-to-api doctor ./queries --database-url "$DATABASE_URL"</code>.</li>
            </ul>
          `,
        },
        {
          id: "architecture",
          title: "Architecture Explorer",
          interactive: "architecture",
          html: `
            <h1 style="font-size:1.95rem;font-weight:800;margin:0 0 0.7rem;">Interactive Architecture Explorer</h1>
            <p style="color:var(--text-secondary);">Select any component to inspect its exact module and responsibility in <code>src/sql_to_api/</code>.</p>
            <div id="docArchMount" class="card" style="background:var(--bg);margin-top:1rem;"></div>
          `,
        },
      ],
    },
  ];
})(window);
