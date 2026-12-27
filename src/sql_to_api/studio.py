"""Built-in zero-dependency Query Studio UI served at GET /studio."""

from __future__ import annotations

STUDIO_HTML = """<!DOCTYPE html>
<html lang="en" class="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>sql-to-api Studio — Interactive Query Console</title>
  <style>
    :root {
      --bg: #0b1118;
      --surface: #111a24;
      --border: #1e2d3d;
      --text: #f1f5f9;
      --muted: #94a3b8;
      --cyan: #00aae7;
      --green: #31b34a;
      --red: #ef4444;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }
    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 14px 24px;
      border-bottom: 1px solid var(--border);
      background: #0d151f;
      gap: 12px;
      flex-wrap: wrap;
    }
    .brand { font-family: ui-monospace, monospace; font-weight: 700; font-size: 15px; display: flex; align-items: center; gap: 8px; }
    .dot { width: 9px; height: 9px; border-radius: 50%; background: var(--cyan); display: inline-block; }
    .controls { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
    input, select, button {
      font-family: inherit;
      font-size: 13px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      padding: 7px 11px;
    }
    button { cursor: pointer; font-weight: 600; }
    button.primary { background: var(--cyan); color: #061018; border-color: var(--cyan); }
    button.primary:hover { opacity: 0.9; }
    .layout { display: grid; grid-template-columns: 280px 1fr; min-height: calc(100vh - 58px); }
    @media (max-width: 820px) { .layout { grid-template-columns: 1fr; } }
    aside { border-right: 1px solid var(--border); padding: 16px; background: #0d151f; }
    .ep-btn {
      width: 100%;
      text-align: left;
      margin-bottom: 8px;
      padding: 10px 12px;
      border-radius: 10px;
      border: 1px solid transparent;
      background: transparent;
      color: var(--text);
    }
    .ep-btn:hover, .ep-btn.active { background: var(--surface); border-color: var(--border); }
    .ep-path { font-family: ui-monospace, monospace; font-size: 12px; color: var(--cyan); display: block; }
    .ep-desc { font-size: 12px; color: var(--muted); display: block; margin-top: 2px; }
    main { padding: 24px; overflow-x: auto; }
    .card { background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 18px; margin-bottom: 18px; }
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 12px; margin-top: 12px; }
    label { display: block; font-size: 12px; color: var(--muted); margin-bottom: 4px; }
    .meta-bar { display: flex; gap: 12px; flex-wrap: wrap; font-family: ui-monospace, monospace; font-size: 12px; color: var(--muted); margin-bottom: 12px; }
    .badge { padding: 2px 8px; border-radius: 999px; background: rgba(0,170,231,0.14); color: var(--cyan); }
    .badge.hit { background: rgba(49,179,74,0.16); color: var(--green); }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }
    th { color: var(--muted); font-weight: 600; font-size: 12px; }
    pre { background: #080d13; padding: 14px; border-radius: 10px; overflow-x: auto; font-size: 12px; margin: 0; }
    .err { color: var(--red); font-size: 13px; }
  </style>
</head>
<body>
  <header>
    <div class="brand"><span class="dot"></span>sql-to-api Studio</div>
    <div class="controls">
      <input id="apiKeyInput" type="password" placeholder="X-API-Key (optional)" aria-label="API Key" />
      <select id="modeSelect" onchange="renderResult()" aria-label="User Mode">
        <option value="analyst">Analyst Mode (Table + CSV)</option>
        <option value="engineer">Engineer Mode (JSON + cURL)</option>
      </select>
      <button onclick="loadCatalog()">Connect</button>
    </div>
  </header>
  <div class="layout">
    <aside>
      <div style="font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);margin-bottom:10px;">Loaded Queries</div>
      <div id="endpointList" style="font-size:13px;color:var(--muted);">Loading catalog...</div>
    </aside>
    <main>
      <div id="workspace" class="card">Select a query from the sidebar to begin.</div>
      <div id="resultCard" class="card" style="display:none;"></div>
    </main>
  </div>
  <script>
    let catalog = [];
    let activeSpec = null;
    let lastResponse = null;
    let lastHeaders = {};
    let lastUrl = "";

    function authHeaders() {
      const key = document.getElementById("apiKeyInput").value.trim();
      return key ? { "X-API-Key": key } : {};
    }

    async function loadCatalog() {
      const list = document.getElementById("endpointList");
      try {
        const res = await fetch("/api/_catalog", { headers: authHeaders() });
        if (!res.ok) {
          list.innerHTML = `<div class="err">Auth required (${res.status}). Enter X-API-Key above and click Connect.</div>`;
          return;
        }
        const data = await res.json();
        catalog = data.endpoints || [];
        if (!catalog.length) {
          list.textContent = "No .sql endpoints loaded.";
          return;
        }
        list.innerHTML = catalog.map((ep, idx) => `
          <button class="ep-btn" id="ep-${idx}" onclick="selectEndpoint(${idx})">
            <span class="ep-path">${ep.endpoint}</span>
            <span class="ep-desc">${ep.description}</span>
          </button>
        `).join("");
        selectEndpoint(0);
      } catch (e) {
        list.innerHTML = `<div class="err">Failed to load catalog: ${e.message}</div>`;
      }
    }

    function selectEndpoint(idx) {
      activeSpec = catalog[idx];
      catalog.forEach((_, i) => {
        const el = document.getElementById("ep-" + i);
        if (el) el.classList.toggle("active", i === idx);
      });
      const paramsHtml = (activeSpec.params || []).map(p => `
        <div>
          <label for="p-${p.name}">${p.name} (${p.type})${p.required ? " *" : ""}</label>
          <input id="p-${p.name}" value="${p.default ?? ""}" placeholder="${p.description || p.type}" style="width:100%;" />
        </div>
      `).join("");
      document.getElementById("workspace").innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
          <div>
            <div style="font-family:ui-monospace,monospace;color:var(--cyan);font-size:14px;">GET ${activeSpec.endpoint}</div>
            <div style="font-size:13px;color:var(--muted);margin-top:2px;">${activeSpec.description}</div>
          </div>
          <button class="primary" onclick="runQuery()">Run Query</button>
        </div>
        <div class="grid">
          ${paramsHtml}
          <div><label for="p-limit">limit</label><input id="p-limit" type="number" value="50" min="1" style="width:100%;" /></div>
          <div><label for="p-offset">offset</label><input id="p-offset" type="number" value="0" min="0" style="width:100%;" /></div>
        </div>
      `;
    }

    async function runQuery() {
      if (!activeSpec) return;
      const qs = new URLSearchParams();
      for (const p of activeSpec.params || []) {
        const val = document.getElementById("p-" + p.name)?.value.trim();
        if (val) qs.set(p.name, val);
      }
      qs.set("limit", document.getElementById("p-limit").value || "50");
      qs.set("offset", document.getElementById("p-offset").value || "0");
      lastUrl = `${activeSpec.endpoint}?${qs.toString()}`;

      const card = document.getElementById("resultCard");
      card.style.display = "block";
      card.textContent = "Running query...";
      try {
        const res = await fetch(lastUrl, { headers: authHeaders() });
        lastHeaders = {
          status: res.status,
          cache: res.headers.get("X-Cache") || "N/A",
          ms: res.headers.get("X-Response-Time-Ms") || "N/A",
          reqId: res.headers.get("X-Request-ID") || "N/A"
        };
        lastResponse = await res.json();
        renderResult();
      } catch (e) {
        card.innerHTML = `<div class="err">Request failed: ${e.message}</div>`;
      }
    }

    function exportCsv() {
      if (!lastResponse?.data?.length) return;
      const cols = Object.keys(lastResponse.data[0]);
      const rows = [cols.join(",")].concat(
        lastResponse.data.map(r => cols.map(c => JSON.stringify(r[c] ?? "")).join(","))
      );
      const blob = new Blob([rows.join("\\n")], { type: "text/csv" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `${activeSpec.name || "export"}.csv`;
      a.click();
    }

    function renderResult() {
      const card = document.getElementById("resultCard");
      if (!lastResponse) return;
      const mode = document.getElementById("modeSelect").value;
      const meta = `
        <div class="meta-bar">
          <span class="badge">HTTP ${lastHeaders.status}</span>
          <span class="badge ${lastHeaders.cache === "HIT" ? "hit" : ""}">X-Cache: ${lastHeaders.cache}</span>
          <span>Latency: ${lastHeaders.ms} ms</span>
          <span>Rows: ${lastResponse.count ?? 0}</span>
          ${lastResponse.data?.length ? '<button onclick="exportCsv()" style="margin-left:auto;padding:3px 10px;">Export CSV</button>' : ""}
        </div>
      `;
      if (lastResponse.error) {
        card.innerHTML = meta + `<div class="err">${lastResponse.error.code}: ${lastResponse.error.message}</div>`;
        return;
      }
      if (mode === "analyst" && Array.isArray(lastResponse.data)) {
        if (!lastResponse.data.length) {
          card.innerHTML = meta + `<div style="color:var(--muted);font-size:13px;">Query returned 0 rows.</div>`;
          return;
        }
        const cols = Object.keys(lastResponse.data[0]);
        const head = cols.map(c => `<th>${c}</th>`).join("");
        const body = lastResponse.data.map(r => `<tr>${cols.map(c => `<td>${r[c] ?? ""}</td>`).join("")}</tr>`).join("");
        card.innerHTML = meta + `<div style="overflow-x:auto;"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
      } else {
        const curl = `curl -H "X-API-Key: <KEY>" "${window.location.origin}${lastUrl}"`;
        card.innerHTML = meta + `<pre>${JSON.stringify(lastResponse, null, 2)}</pre><div style="margin-top:12px;"><pre>${curl}</pre></div>`;
      }
    }

    loadCatalog();
  </script>
</body>
</html>
"""
