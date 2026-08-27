const EMOTION_COLORS = {
  happy: "#FFD700",
  sad: "#6699CC",
  angry: "#FF4444",
  surprise: "#FF9900",
  fear: "#9966CC",
  disgust: "#66BB66",
  neutral: "#AAAAAA",
};

export class TrendChart {
  constructor(canvas, distributionContainer) {
    this.canvas = canvas;
    this.distributionContainer = distributionContainer;
    this.chart = null;
    this._initChart();
    document.addEventListener("themechange", () => this._applyTheme());
  }

  _gridColor() {
    return getComputedStyle(document.documentElement).getPropertyValue("--border") || "rgba(255,255,255,0.08)";
  }

  _textColor() {
    return getComputedStyle(document.documentElement).getPropertyValue("--text2") || "#888899";
  }

  _initChart() {
    const labels = Array.from({ length: 60 }, (_, index) => `-${59 - index}`);
    const datasets = Object.entries(EMOTION_COLORS).map(([emotion, color]) => ({
      label: emotion,
      data: Array(60).fill(0),
      borderColor: color,
      backgroundColor: color,
      borderWidth: 2,
      pointRadius: 0,
      tension: 0.4,
    }));
    this.chart = new Chart(this.canvas, {
      type: "line",
      data: { labels, datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: 150 },
        scales: {
          x: {
            grid: { color: this._gridColor() },
            ticks: { color: this._textColor(), maxRotation: 0, autoSkip: true },
          },
          y: {
            min: 0,
            max: 100,
            grid: { color: this._gridColor() },
            ticks: { color: this._textColor() },
          },
        },
        plugins: {
          legend: {
            position: "bottom",
            labels: {
              boxWidth: 10,
              color: getComputedStyle(document.documentElement).getPropertyValue("--text"),
            },
          },
        },
      },
    });
  }

  _applyTheme() {
    if (!this.chart) {
      return;
    }
    this.chart.options.scales.x.grid.color = this._gridColor();
    this.chart.options.scales.y.grid.color = this._gridColor();
    this.chart.options.scales.x.ticks.color = this._textColor();
    this.chart.options.scales.y.ticks.color = this._textColor();
    this.chart.options.plugins.legend.labels.color = getComputedStyle(document.documentElement).getPropertyValue("--text");
    this.chart.update("none");
  }

  _renderDistribution(distribution = {}, velocity = {}) {
    if (!this.distributionContainer) {
      return;
    }
    this.distributionContainer.innerHTML = "";
    Object.entries(EMOTION_COLORS).forEach(([emotion, color]) => {
      const value = Math.round((distribution[emotion] || 0) * 100);
      const delta = velocity[emotion] || 0;
      const arrow = delta > 0.02 ? "▲" : delta < -0.02 ? "▼" : "•";
      const row = document.createElement("div");
      row.className = "distribution-row";
      row.innerHTML = `
        <strong>${emotion}<span class="velocity">${arrow}</span></strong>
        <div class="mini-progress"><span style="width:${value}%; background:${color};"></span></div>
        <em>${value}%</em>
      `;
      this.distributionContainer.appendChild(row);
    });
  }

  _renderDistribution(distribution = {}, velocity = {}) {
    if (!this.distributionContainer) {
      return;
    }
    this.distributionContainer.innerHTML = "";
    Object.entries(EMOTION_COLORS).forEach(([emotion, color]) => {
      const value = Math.round((distribution[emotion] || 0) * 100);
      const delta = velocity[emotion] || 0;
      const arrow = delta > 0.02 ? "\u25B2" : delta < -0.02 ? "\u25BC" : "\u2022";
      const row = document.createElement("div");
      row.className = "distribution-row";
      row.innerHTML = `
        <strong>${emotion}<span class="velocity">${arrow}</span></strong>
        <div class="mini-progress"><span style="width:${value}%; background:${color};"></span></div>
        <em>${value}%</em>
      `;
      this.distributionContainer.appendChild(row);
    });
  }

  update(trend = [], distribution = {}, velocity = {}) {
    if (!this.chart) {
      return;
    }

    const recent = trend.slice(-60);
    const labels = recent.map((entry) => new Date(entry.timestamp).toLocaleTimeString());
    this.chart.data.labels = labels;
    this.chart.data.datasets.forEach((dataset) => {
      dataset.data = recent.map((entry) => (entry.emotion === dataset.label ? Math.round(entry.confidence * 100) : 0));
    });
    this.chart.update("none");
    this._renderDistribution(distribution, velocity);
  }
}
