/* Documentation Portal Controller — Sidebar, Search, TOC, Interactive Mounts */
(function (global) {
  "use strict";
  const NS = global.SqlToApi || {};
  NS.initTheme && NS.initTheme();
  NS.initReadingProgress && NS.initReadingProgress();

  const DOC_GROUPS = NS.DOC_GROUPS || [];
  const FLAT_PAGES = DOC_GROUPS.flatMap((g) => g.pages.map((p) => ({ ...p, group: g.name })));
  let currentId = "getting-started";
  let cleanupInteractive = null;

  function renderSidebar(filter = "") {
    const q = filter.trim().toLowerCase();
    const root = document.getElementById("sidebarTree");
    root.innerHTML =
      DOC_GROUPS.map((g) => {
        const matched = g.pages.filter((p) => !q || p.title.toLowerCase().includes(q) || g.name.toLowerCase().includes(q));
        if (!matched.length) return "";
        return `
          <div style="margin-bottom:0.85rem;">
            <div class="nav-group-label">${g.name}</div>
            ${matched.map((p) => `<button class="nav-link ${p.id === currentId ? "active" : ""}" data-page-id="${p.id}">${p.title}</button>`).join("")}
          </div>
        `;
      }).join("") || '<div style="font-size:0.8rem;color:var(--text-secondary);padding:0.5rem;">No matching pages.</div>';

    root.querySelectorAll("[data-page-id]").forEach((btn) => {
      btn.addEventListener("click", () => selectPage(btn.dataset.pageId));
    });
  }

  function selectPage(id) {
    if (cleanupInteractive) {
      cleanupInteractive();
      cleanupInteractive = null;
    }
    const idx = FLAT_PAGES.findIndex((p) => p.id === id);
    const page = FLAT_PAGES[idx >= 0 ? idx : 0];
    if (!page) return;
    currentId = page.id;
    window.history.replaceState(null, "", "#" + page.id);

    document.getElementById("crumbGroup").textContent = page.group;
    document.getElementById("crumbPage").textContent = page.title;
    document.getElementById("articleRoot").innerHTML = page.html;

    document.getElementById("prevPageBtn").disabled = idx <= 0;
    document.getElementById("nextPageBtn").disabled = idx >= FLAT_PAGES.length - 1;

    const headings = [...document.querySelectorAll("#articleRoot h2[id]")];
    document.getElementById("tocContainer").innerHTML =
      headings.map((h) => `<a href="#${h.id}" style="color:var(--text-secondary);text-decoration:none;">${h.textContent}</a>`).join("") ||
      '<span style="color:var(--text-secondary);">Top of page</span>';

    renderSidebar(document.getElementById("docSearch").value);
    document.getElementById("leftSidebar").classList.remove("open");

    if (page.interactive === "playground") NS.mountPlayground(document.getElementById("docPlaygroundMount"));
    if (page.interactive === "workflow") cleanupInteractive = NS.mountWorkflow(document.getElementById("docWorkflowMount"));
    if (page.interactive === "architecture") NS.mountArchitecture(document.getElementById("docArchMount"));

    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  document.getElementById("docSearch").addEventListener("input", (e) => renderSidebar(e.target.value));
  document.getElementById("prevPageBtn").addEventListener("click", () => {
    const idx = FLAT_PAGES.findIndex((p) => p.id === currentId);
    if (idx > 0) selectPage(FLAT_PAGES[idx - 1].id);
  });
  document.getElementById("nextPageBtn").addEventListener("click", () => {
    const idx = FLAT_PAGES.findIndex((p) => p.id === currentId);
    if (idx < FLAT_PAGES.length - 1) selectPage(FLAT_PAGES[idx + 1].id);
  });

  const hash = window.location.hash.replace("#", "");
  selectPage(FLAT_PAGES.some((p) => p.id === hash) ? hash : "getting-started");
})(window);
