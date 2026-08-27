const SUMMARY_COLORS = {
  happy: "#FFD700",
  sad: "#6699CC",
  angry: "#FF4444",
  surprise: "#FF9900",
  fear: "#9966CC",
  disgust: "#66BB66",
  neutral: "#AAAAAA",
};

function formatDuration(seconds = 0) {
  const whole = Math.round(seconds);
  const hours = String(Math.floor(whole / 3600)).padStart(2, "0");
  const minutes = String(Math.floor((whole % 3600) / 60)).padStart(2, "0");
  const secs = String(whole % 60).padStart(2, "0");
  return `${hours}:${minutes}:${secs}`;
}

export class SessionSummaryController {
  constructor(modalEl) {
    this.modalEl = modalEl;
    this.chart = null;
  }

  showSummaryModal(summary, badges = [], sessionId, onNewSession) {
    const topThree = Object.entries(summary.distribution || {})
      .sort((a, b) => b[1] - a[1])
      .slice(0, 3);
    const detectedCounts = Object.entries(summary.detected_expression_counts || {})
      .filter(([, count]) => Number(count) > 0)
      .sort((a, b) => b[1] - a[1]);

    this.modalEl.innerHTML = `
      <div class="modal-card">
        <div class="page-topbar">
          <div>
            <h2>Session Summary</h2>
            <p>${summary.started_at || ""}</p>
          </div>
          <button type="button" class="ghost-button" data-close>Close</button>
        </div>
        <div class="summary-stats">
          <div class="stats-card"><h3>Total Readings</h3><span class="stat-value">${summary.total_readings || 0}</span></div>
          <div class="stats-card"><h3>Session Duration</h3><span class="stat-value">${formatDuration(summary.session_duration_seconds || 0)}</span></div>
          <div class="stats-card"><h3>Dominant Emotion</h3><span class="stat-value">${summary.dominant_emotion || "neutral"}</span></div>
          <div class="stats-card"><h3>Emotion Switches</h3><span class="stat-value">${summary.emotion_switches || 0}</span></div>
          <div class="stats-card"><h3>Detected Expressions</h3><span class="stat-value">${summary.total_detected_expressions || 0}</span></div>
          <div class="stats-card"><h3>Most Detected</h3><span class="stat-value">${summary.most_detected_expression || "neutral"}</span></div>
        </div>
        <div class="modal-grid" style="grid-template-columns:1.2fr 0.8fr;">
          <section class="stats-card">
            <canvas id="summary-chart" height="260"></canvas>
          </section>
          <section class="stats-card">
            <h3>Top Emotions</h3>
            <ol>${topThree.map(([emotion, value]) => `<li>${emotion} - ${Math.round(value * 100)}%</li>`).join("")}</ol>
            <h3>Detected Counts</h3>
            <ul>${detectedCounts.map(([emotion, count]) => `<li>${emotion} - ${count}</li>`).join("") || "<li>No expressions counted yet.</li>"}</ul>
            <h3>Badges Earned</h3>
            <div class="badge-shelf">${badges.map((badge) => `<div class="badge-item"><div class="badge-icon">${badge.svg_data}</div><span>${badge.title}</span></div>`).join("") || "<p>No badges this time.</p>"}</div>
          </section>
        </div>
        <div class="modal-actions" style="margin-top:20px;">
          <a class="action-button" href="/export/csv?session_id=${sessionId}" download>📥 Download CSV</a>
          <a class="action-button" href="/export/pdf?session_id=${sessionId}" download>📄 Download PDF</a>
          <button type="button" class="action-button primary" data-new-session>🔄 New Session</button>
        </div>
      </div>
    `;
    this.modalEl.classList.add("open");
    this._renderChart(summary.distribution || {});
    this.modalEl.querySelector("[data-close]")?.addEventListener("click", () => this.close());
    this.modalEl.querySelector("[data-new-session]")?.addEventListener("click", () => {
      this.close();
      onNewSession?.();
    });
  }

  _renderChart(distribution) {
    const canvas = this.modalEl.querySelector("#summary-chart");
    if (!canvas) {
      return;
    }
    if (this.chart) {
      this.chart.destroy();
    }
    this.chart = new Chart(canvas, {
      type: "doughnut",
      data: {
        labels: Object.keys(SUMMARY_COLORS),
        datasets: [
          {
            data: Object.keys(SUMMARY_COLORS).map((emotion) => Math.round((distribution[emotion] || 0) * 100)),
            backgroundColor: Object.values(SUMMARY_COLORS),
            borderWidth: 0,
          },
        ],
      },
      options: {
        responsive: true,
        plugins: {
          legend: {
            position: "bottom",
            labels: { color: getComputedStyle(document.documentElement).getPropertyValue("--text") },
          },
        },
      },
    });
  }

  close() {
    this.modalEl?.classList.remove("open");
  }
}
