/* Shared Theme, Clipboard, and GPU-Composited Reading Progress */
(function (global) {
  "use strict";
  const NS = (global.SqlToApi = global.SqlToApi || {});

  function syncThemeLabels() {
    const isDark = document.documentElement.classList.contains("dark");
    document.querySelectorAll("[data-theme-label]").forEach((el) => {
      el.textContent = isDark ? "Light Mode" : "Dark Mode";
    });
  }

  NS.initTheme = function () {
    const saved = localStorage.getItem("sql-to-api-theme");
    const osDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    const theme = saved || (osDark ? "dark" : "light");
    document.documentElement.classList.toggle("dark", theme === "dark");
    syncThemeLabels();
  };

  NS.toggleTheme = function () {
    const isDark = document.documentElement.classList.toggle("dark");
    localStorage.setItem("sql-to-api-theme", isDark ? "dark" : "light");
    syncThemeLabels();
  };

  NS.copyText = function (text, btn) {
    if (navigator.clipboard) {
      navigator.clipboard.writeText(text).catch(() => {});
    }
    if (!btn) return;
    const orig = btn.textContent;
    btn.textContent = "Copied!";
    setTimeout(() => {
      btn.textContent = orig;
    }, 1500);
  };

  NS.initReadingProgress = function () {
    let ticking = false;
    window.addEventListener(
      "scroll",
      () => {
        if (ticking) return;
        ticking = true;
        window.requestAnimationFrame(() => {
          const bar = document.getElementById("readingProgress");
          if (bar) {
            const doc = document.documentElement;
            const max = doc.scrollHeight - doc.clientHeight;
            const ratio = max > 0 ? Math.min(1, doc.scrollTop / max) : 0;
            bar.style.transform = `scaleX(${ratio})`;
          }
          ticking = false;
        });
      },
      { passive: true }
    );
  };

  global.toggleTheme = NS.toggleTheme;
  global.copyText = NS.copyText;
})(window);
