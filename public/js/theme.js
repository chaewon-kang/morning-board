// Applies a remembered light or dark theme before the first paint. A classic script on
// purpose: it blocks for a moment, so the page never flashes the other theme. app.js keeps the toggle.
(function () {
  try {
    var saved = window.localStorage.getItem("morning-board:theme");
    if (saved === "light" || saved === "dark") document.documentElement.setAttribute("data-theme", saved);
  } catch (e) {
    // Blocked storage: follow the system setting.
  }
})();
