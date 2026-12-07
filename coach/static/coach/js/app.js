(function () {
  function getCookie(name) {
    const value = `; ${document.cookie}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length === 2) return parts.pop().split(";").shift();
    return "";
  }

  async function apiFetch(url, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const headers = Object.assign(
      { "Content-Type": "application/json" },
      options.headers || {}
    );
    if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
      headers["X-CSRFToken"] = getCookie("csrftoken");
    }
    const resp = await fetch(url, {
      ...options,
      method,
      headers,
      credentials: "same-origin",
    });

    if (resp.status === 204) return null;
    let payload = null;
    try {
      payload = await resp.json();
    } catch (_) {
      payload = null;
    }

    if (!resp.ok) {
      const message =
        (payload && (payload.error || payload.detail)) ||
        `Request failed (${resp.status})`;
      throw new Error(message);
    }
    return payload;
  }

  function showToast(message, type = "success") {
    let region = document.getElementById("toast-region");
    if (!region) {
      region = document.createElement("div");
      region.id = "toast-region";
      region.className = "toast-region";
      document.body.appendChild(region);
    }
    const toast = document.createElement("div");
    toast.className = `toast is-${type}`;
    toast.textContent = message;
    region.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 3600);
  }

  function initMobileSidebar() {
    const sidebar = document.getElementById("app-sidebar");
    const backdrop = document.getElementById("sidebar-backdrop");
    const openBtn = document.getElementById("mobile-menu-btn");
    if (!sidebar || !openBtn) return;

    function closeMenu() {
      sidebar.classList.remove("is-open");
      if (backdrop) backdrop.classList.remove("is-open");
    }

    openBtn.addEventListener("click", () => {
      const willOpen = !sidebar.classList.contains("is-open");
      sidebar.classList.toggle("is-open", willOpen);
      if (backdrop) backdrop.classList.toggle("is-open", willOpen);
    });

    if (backdrop) {
      backdrop.addEventListener("click", closeMenu);
    }
  }

  const activeCharts = [];

  function registerChart(chart) {
    activeCharts.push(chart);
  }

  function updateChartsForTheme() {
    if (!window.FitGeniusTheme) return;
    const palette = window.FitGeniusTheme.getChartPalette();
    activeCharts.forEach((chart) => {
      if (chart.options.plugins && chart.options.plugins.legend && chart.options.plugins.legend.labels) {
        chart.options.plugins.legend.labels.color = palette.text;
      }
      if (chart.options.scales) {
        Object.values(chart.options.scales).forEach((scale) => {
          if (scale.ticks) scale.ticks.color = palette.text;
          if (scale.grid) scale.grid.color = palette.grid;
        });
      }
      chart.update();
    });
  }

  window.addEventListener("fitgenius:theme-changed", updateChartsForTheme);

  function buildWeeklyActivityChart(canvasId, analytics) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || typeof Chart === "undefined" || !analytics) return null;
    const palette = window.FitGeniusTheme.getChartPalette();

    const chart = new Chart(canvas, {
      type: "bar",
      data: {
        labels: analytics.labels,
        datasets: [
          {
            label: "Workout Minutes",
            data: analytics.workout_minutes,
            backgroundColor: palette.teal,
            borderRadius: 5,
            yAxisID: "y",
          },
          {
            label: "Calories Burned (kcal)",
            data: analytics.calories_burned,
            backgroundColor: palette.blue,
            borderRadius: 5,
            yAxisID: "y1",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: palette.text } },
        },
        scales: {
          x: {
            ticks: { color: palette.text },
            grid: { display: false },
          },
          y: {
            beginAtZero: true,
            position: "left",
            ticks: { color: palette.text },
            grid: { color: palette.grid },
          },
          y1: {
            beginAtZero: true,
            position: "right",
            ticks: { color: palette.text },
            grid: { display: false },
          },
        },
      },
    });
    registerChart(chart);
    return chart;
  }

  function buildCalorieBalanceChart(canvasId, analytics) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || typeof Chart === "undefined" || !analytics) return null;
    const palette = window.FitGeniusTheme.getChartPalette();

    const chart = new Chart(canvas, {
      type: "line",
      data: {
        labels: analytics.labels,
        datasets: [
          {
            label: "Calories Consumed",
            data: analytics.calories_consumed,
            borderColor: palette.amber,
            backgroundColor: "rgba(217, 119, 6, 0.12)",
            tension: 0.3,
            fill: true,
          },
          {
            label: "Calories Burned",
            data: analytics.calories_burned,
            borderColor: palette.teal,
            backgroundColor: "rgba(13, 148, 136, 0.1)",
            tension: 0.3,
            fill: false,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: palette.text } },
        },
        scales: {
          x: {
            ticks: { color: palette.text },
            grid: { display: false },
          },
          y: {
            beginAtZero: true,
            ticks: { color: palette.text },
            grid: { color: palette.grid },
          },
        },
      },
    });
    registerChart(chart);
    return chart;
  }

  function buildWeightTrendChart(canvasId, analytics) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || typeof Chart === "undefined" || !analytics) return null;
    const palette = window.FitGeniusTheme.getChartPalette();

    const chart = new Chart(canvas, {
      type: "line",
      data: {
        labels: analytics.weight_labels,
        datasets: [
          {
            label: "Weight (kg)",
            data: analytics.weight_values,
            borderColor: palette.blue,
            backgroundColor: "rgba(37, 99, 235, 0.12)",
            tension: 0.25,
            fill: true,
            pointRadius: 4,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: palette.text } },
        },
        scales: {
          x: {
            ticks: { color: palette.text },
            grid: { display: false },
          },
          y: {
            ticks: { color: palette.text },
            grid: { color: palette.grid },
          },
        },
      },
    });
    registerChart(chart);
    return chart;
  }

  window.FitGeniusApp = {
    apiFetch,
    showToast,
    buildWeeklyActivityChart,
    buildCalorieBalanceChart,
    buildWeightTrendChart,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initMobileSidebar);
  } else {
    initMobileSidebar();
  }
})();
