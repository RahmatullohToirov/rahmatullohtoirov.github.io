// Theme and layout controls are optional. Links and project summaries work without JS.
(() => {
  const root = document.documentElement;
  const system = matchMedia("(prefers-color-scheme: dark)");
  const theme = document.getElementById("theme");
  function setTheme(value) {
    root.dataset.theme = value;
    const action = value === "dark" ? "Use light theme" : "Use dark theme";
    theme.setAttribute("aria-label", action);
    theme.title = action;
  }
  function read(key) {
    try {
      return localStorage.getItem("rt.portfolio." + key);
    } catch {
      return null;
    }
  }
  function save(key, value) {
    try {
      localStorage.setItem("rt.portfolio." + key, value);
    } catch {
      /* Storage can be disabled. */
    }
  }
  const matchTheme = () => setTheme(read("theme") || (system.matches ? "dark" : "light"));
  matchTheme();
  system.addEventListener("change", matchTheme);
  theme.onclick = () => {
    setTheme(root.dataset.theme === "dark" ? "light" : "dark");
    save("theme", root.dataset.theme);
  };
  theme.hidden = false;
  const grid = document.querySelector(".studies");
  if (!grid) return;
  const views = document.querySelector(".views");
  function showView(mode) {
    grid.classList.toggle("compact", mode === "list");
    for (const button of views.querySelectorAll("button")) {
      button.setAttribute("aria-pressed", String(button.dataset.view === mode));
    }
  }
  views.hidden = false;
  views.onclick = (event) => {
    const button = event.target.closest("[data-view]");
    if (button) {
      showView(button.dataset.view);
      save("layout", button.dataset.view);
    }
  };
  showView(read("layout") === "list" ? "list" : "grid");
})();
