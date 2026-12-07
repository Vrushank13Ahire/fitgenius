(function () {
  const STORAGE_KEY = "fitgenius_theme";

  function getSavedTheme() {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved === "dark" || saved === "light") return saved;
    } catch (_) {}
    return "dark";
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      localStorage.setItem(STORAGE_KEY, theme);
    } catch (_) {}
    updateToggleLabels(theme);
    window.dispatchEvent(new CustomEvent("fitgenius:theme-changed", { detail: { theme } }));
  }

  function updateToggleLabels(theme) {
    const buttons = document.querySelectorAll("[data-theme-toggle]");
    buttons.forEach((btn) => {
      const label = btn.querySelector("[data-theme-label]");
      const sunIcon = btn.querySelector("[data-icon-sun]");
      const moonIcon = btn.querySelector("[data-icon-moon]");
      if (label) {
        label.textContent = theme === "dark" ? "Light Mode" : "Dark Mode";
      }
      if (sunIcon && moonIcon) {
        sunIcon.style.display = theme === "dark" ? "inline" : "none";
        moonIcon.style.display = theme === "dark" ? "none" : "inline";
      }
      btn.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
    });
  }

  function initThemeControls() {
    const current = document.documentElement.getAttribute("data-theme") || getSavedTheme();
    updateToggleLabels(current);
    document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
      btn.addEventListener("click", function () {
        const active = document.documentElement.getAttribute("data-theme") || "dark";
        applyTheme(active === "dark" ? "light" : "dark");
      });
    });
  }

  window.FitGeniusTheme = {
    getTheme: () => document.documentElement.getAttribute("data-theme") || getSavedTheme(),
    applyTheme,
    getChartPalette: () => {
      const styles = getComputedStyle(document.documentElement);
      return {
        text: styles.getPropertyValue("--chart-tick").trim() || "#9cbab0",
        grid: styles.getPropertyValue("--chart-grid").trim() || "rgba(238,247,243,0.08)",
        teal: styles.getPropertyValue("--chart-teal").trim() || "#1fd39a",
        blue: styles.getPropertyValue("--chart-blue").trim() || "#38bdf8",
        amber: styles.getPropertyValue("--chart-amber").trim() || "#fbbf24",
        surface: styles.getPropertyValue("--bg-surface").trim() || "#0b1613",
      };
    },
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initThemeControls);
  } else {
    initThemeControls();
  }
})();
