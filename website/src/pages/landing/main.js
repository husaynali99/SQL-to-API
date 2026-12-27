/* Landing Page Entry Controller */
(function (global) {
  "use strict";
  const NS = global.SqlToApi || {};
  NS.initTheme && NS.initTheme();
  NS.mountPlayground && NS.mountPlayground(document.getElementById("landingPlayground"));
  NS.mountWorkflow && NS.mountWorkflow(document.getElementById("landingWorkflow"));
})(window);
