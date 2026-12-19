/* FeedbackIQ — Chart.js visualization renderers (consistent light theme) */

const Charts = {
  instances: {},

  destroy(id) {
    if (this.instances[id]) {
      this.instances[id].destroy();
      delete this.instances[id];
    }
  },

  make(id, config) {
    const canvas = document.getElementById(id);
    if (!canvas || typeof Chart === "undefined") return;
    this.destroy(id);
    Chart.defaults.font.family = "'Inter', -apple-system, sans-serif";
    Chart.defaults.color = "#5e5d78";
    this.instances[id] = new Chart(canvas.getContext("2d"), config);
  },

  palette: ["#5b4cf5", "#7c3aed", "#ec4899", "#0ea5e9", "#10b981", "#f59e0b", "#64748b", "#e11d48"],

  gridOpts: {
    color: "rgba(99, 102, 241, 0.08)",
    drawBorder: false,
  },

  emptyConfig(label = "No data yet") {
    return {
      type: "doughnut",
      data: { labels: [label], datasets: [{ data: [1], backgroundColor: ["#ece9f6"], borderWidth: 0 }] },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom" }, tooltip: { enabled: false } },
      },
    };
  },

  renderOverview(chartsData) {
    // 1. Sentiment distribution
    const s = chartsData.sentiment_distribution;
    const sSum = (s.values || []).reduce((a, b) => a + b, 0);
    this.make(
      "chartSentiment",
      sSum === 0
        ? this.emptyConfig()
        : {
            type: "doughnut",
            data: {
              labels: s.labels,
              datasets: [{ data: s.values, backgroundColor: ["#10b981", "#ef4444", "#94a3b8"], borderWidth: 2, borderColor: "#ffffff" }],
            },
            options: {
              responsive: true,
              maintainAspectRatio: false,
              cutout: "66%",
              plugins: { legend: { position: "bottom", labels: { boxWidth: 12, padding: 14 } } },
            },
          }
    );

    // 2. Volume over time
    const v = chartsData.volume_over_time;
    this.make("chartVolume", {
      type: "line",
      data: {
        labels: v.labels.length ? v.labels : ["No data"],
        datasets: [
          {
            label: "Total Feedback",
            data: v.total.length ? v.total : [0],
            borderColor: "#5b4cf5",
            backgroundColor: "rgba(91, 76, 245, 0.12)",
            fill: true,
            tension: 0.35,
            pointRadius: 4,
            pointBackgroundColor: "#5b4cf5",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { y: { beginAtZero: true, grid: this.gridOpts, ticks: { precision: 0 } }, x: { grid: { display: false } } },
      },
    });

    // 3. Feedback by category
    const c = chartsData.by_category;
    this.make("chartCategory", {
      type: "bar",
      data: {
        labels: c.labels.length ? c.labels : ["No data"],
        datasets: [
          {
            label: "Feedback Count",
            data: c.values.length ? c.values : [0],
            backgroundColor: this.palette,
            borderRadius: 7,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          y: { beginAtZero: true, grid: this.gridOpts, ticks: { precision: 0 } },
          x: { grid: { display: false }, ticks: { maxRotation: 25, font: { size: 11 } } },
        },
      },
    });

    // 4. Issue severity distribution
    const sv = chartsData.severity_distribution;
    const svSum = (sv.values || []).reduce((a, b) => a + b, 0);
    this.make(
      "chartSeverity",
      svSum === 0
        ? this.emptyConfig()
        : {
            type: "doughnut",
            data: {
              labels: sv.labels,
              datasets: [{ data: sv.values, backgroundColor: ["#e11d48", "#f59e0b", "#6366f1", "#94a3b8"], borderWidth: 2, borderColor: "#fff" }],
            },
            options: {
              responsive: true,
              maintainAspectRatio: false,
              cutout: "62%",
              plugins: { legend: { position: "bottom", labels: { boxWidth: 12, padding: 14 } } },
            },
          }
    );

    // 5. Top recurring complaints (horizontal bar)
    const r = chartsData.top_recurring;
    this.make("chartRecurring", {
      type: "bar",
      data: {
        labels: r.labels.length ? r.labels : ["No recurring issues yet"],
        datasets: [
          {
            label: "Negative Reports",
            data: r.values.length ? r.values : [0],
            backgroundColor: "#ef4444",
            borderRadius: 6,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { x: { beginAtZero: true, grid: this.gridOpts, ticks: { precision: 0 } }, y: { grid: { display: false } } },
      },
    });

    // 6. Positive vs negative trends
    this.make("chartPosNeg", {
      type: "line",
      data: {
        labels: v.labels.length ? v.labels : ["No data"],
        datasets: [
          { label: "Positive", data: v.positive.length ? v.positive : [0], borderColor: "#10b981", backgroundColor: "rgba(16,185,129,0.08)", tension: 0.35, fill: false, pointRadius: 3 },
          { label: "Negative", data: v.negative.length ? v.negative : [0], borderColor: "#ef4444", backgroundColor: "rgba(239,68,68,0.08)", tension: 0.35, fill: false, pointRadius: 3 },
          { label: "Neutral", data: v.neutral.length ? v.neutral : [0], borderColor: "#94a3b8", borderDash: [4, 4], tension: 0.35, fill: false, pointRadius: 2 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom", labels: { boxWidth: 12 } } },
        scales: { y: { beginAtZero: true, grid: this.gridOpts, ticks: { precision: 0 } }, x: { grid: { display: false } } },
      },
    });

    // 7. Product improvement progress (before vs after negative %)
    const p = chartsData.improvement_progress;
    this.make("chartProgress", {
      type: "bar",
      data: {
        labels: p && p.labels && p.labels.length ? p.labels : ["Load Batch 1 & Batch 2"],
        datasets: [
          { label: "Baseline Negative %", data: p && p.baseline_neg_pct && p.baseline_neg_pct.length ? p.baseline_neg_pct : [0], backgroundColor: "#f87171", borderRadius: 6 },
          { label: "Post-Fix Negative %", data: p && p.postfix_neg_pct && p.postfix_neg_pct.length ? p.postfix_neg_pct : [0], backgroundColor: "#5b4cf5", borderRadius: 6 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom", labels: { boxWidth: 12 } } },
        scales: {
          y: { beginAtZero: true, max: 100, grid: this.gridOpts, ticks: { callback: (val) => `${val}%` } },
          x: { grid: { display: false }, ticks: { maxRotation: 22, font: { size: 11 } } },
        },
      },
    });
  },

  renderTrends(data) {
    const labels = data.periods.length ? data.periods : ["No data"];
    const pos = data.series.length ? data.series.map((x) => x.positive) : [0];
    const neg = data.series.length ? data.series.map((x) => x.negative) : [0];
    const neu = data.series.length ? data.series.map((x) => x.neutral) : [0];
    const sat = data.series.length ? data.series.map((x) => x.satisfaction_pct) : [0];

    this.make("chartTrendSentiment", {
      type: "bar",
      data: {
        labels,
        datasets: [
          { label: "Positive", data: pos, backgroundColor: "#10b981", borderRadius: 5 },
          { label: "Negative", data: neg, backgroundColor: "#ef4444", borderRadius: 5 },
          { label: "Neutral", data: neu, backgroundColor: "#cbd5e1", borderRadius: 5 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom", labels: { boxWidth: 12 } } },
        scales: {
          x: { stacked: true, grid: { display: false } },
          y: { stacked: true, beginAtZero: true, grid: this.gridOpts, ticks: { precision: 0 } },
        },
      },
    });

    this.make("chartTrendSatisfaction", {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: "Satisfaction % (Positive Share)",
            data: sat,
            borderColor: "#7c3aed",
            backgroundColor: "rgba(124, 58, 237, 0.12)",
            fill: true,
            tension: 0.35,
            pointRadius: 4,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          y: { beginAtZero: true, max: 100, grid: this.gridOpts, ticks: { callback: (v) => `${v}%` } },
          x: { grid: { display: false } },
        },
      },
    });

    const catEntries = Object.entries(data.category_trends || {});
    this.make("chartTrendCategories", {
      type: "line",
      data: {
        labels,
        datasets: catEntries.length
          ? catEntries.map(([cat, vals], idx) => ({
              label: cat,
              data: vals,
              borderColor: this.palette[idx % this.palette.length],
              tension: 0.3,
              fill: false,
              pointRadius: 3,
            }))
          : [{ label: "No data", data: [0], borderColor: "#cbd5e1" }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom", labels: { boxWidth: 11, font: { size: 11 } } } },
        scales: { y: { beginAtZero: true, grid: this.gridOpts, ticks: { precision: 0 } }, x: { grid: { display: false } } },
      },
    });

    this.renderComparisonChart("chartTrendComparison", data.comparison);
  },

  renderComparisonChart(canvasId, comp) {
    if (!comp || !comp.has_comparison) {
      this.make(canvasId, {
        type: "bar",
        data: { labels: ["Before Fix", "After Fix"], datasets: [{ label: "Negative Reports", data: [0, 0], backgroundColor: ["#f87171", "#5b4cf5"], borderRadius: 7 }] },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } },
      });
      return;
    }
    this.make(canvasId, {
      type: "bar",
      data: {
        labels: ["Negative Reports", "Critical Issues", "Positive Mentions"],
        datasets: [
          {
            label: `Baseline (n=${comp.before_total})`,
            data: [comp.before_count, comp.before_critical || 0, comp.before_positive || 0],
            backgroundColor: "#f87171",
            borderRadius: 7,
          },
          {
            label: `Post-Fix (n=${comp.after_total})`,
            data: [comp.after_count, comp.after_critical || 0, comp.after_positive || 0],
            backgroundColor: "#5b4cf5",
            borderRadius: 7,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom", labels: { boxWidth: 12 } } },
        scales: { y: { beginAtZero: true, grid: this.gridOpts, ticks: { precision: 0 } }, x: { grid: { display: false } } },
      },
    });
  },
};
