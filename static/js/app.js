/* FeedbackIQ — Complete Frontend Controller for all 7 Sections */

const STATE = {
  section: "overview",
  granularity: "daily",
  memoryOp: "retain",
  categories: [],
  status: null,
  searchTimer: null,
};

const PAGE_META = {
  overview: ["Overview Dashboard", "Transform scattered customer opinions into intelligent product decisions."],
  inbox: ["Feedback Inbox", "Add feedback manually, upload CSV batches, search, filter, and inspect AI analysis."],
  insights: ["AI Insights", "Explainable sentiment themes, customer emotions, and Groq-powered product recommendations."],
  trends: ["Trend Analysis", "Track daily, weekly, and monthly patterns, recurring issues, and before-and-after impact."],
  assistant: ["AI Assistant", "Ask evidence-grounded questions backed by SQLite feedback and Hindsight memory."],
  decisions: ["Product Decisions", "Record decisions, link them to Hindsight Cloud, and evaluate improvement outcomes."],
  memory: ["Memory & Intelligence", "Live Hindsight Cloud Retain, Recall, and Reflect operations with full audit history."],
};

// ---------------- Initialization ----------------
document.addEventListener("DOMContentLoaded", async () => {
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => navigateTo(btn.dataset.section));
  });
  const today = new Date().toISOString().slice(0, 10);
  const fbDate = document.getElementById("fbDate");
  const decDate = document.getElementById("decDate");
  if (fbDate) fbDate.value = today;
  if (decDate) decDate.value = today;

  await loadStatus();
  await loadOverview();
});

function toggleSidebar(open) {
  document.getElementById("sidebar").classList.toggle("open", open);
  document.getElementById("sidebarBackdrop").classList.toggle("open", open);
}

function navigateTo(section) {
  if (!PAGE_META[section]) return;
  STATE.section = section;
  document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.section === section));
  document.querySelectorAll(".page-section").forEach((s) => s.classList.toggle("active", s.id === `section-${section}`));
  document.getElementById("pageTitle").textContent = PAGE_META[section][0];
  document.getElementById("pageSubtitle").textContent = PAGE_META[section][1];
  toggleSidebar(false);
  refreshCurrentSection();
}

async function refreshCurrentSection() {
  await loadStatus();
  if (STATE.section === "overview") return loadOverview();
  if (STATE.section === "inbox") return loadInbox();
  if (STATE.section === "insights") return loadInsights();
  if (STATE.section === "trends") return loadTrends();
  if (STATE.section === "decisions") return loadDecisions();
  if (STATE.section === "memory") return loadMemory();
}

// ---------------- Status & Categories ----------------
async function loadStatus() {
  try {
    const data = await API.get("/api/status");
    STATE.status = data;
    STATE.categories = data.categories || [];

    // Update sidebar counts
    document.getElementById("navFeedbackCount").textContent = data.counts.feedback;
    document.getElementById("navDecisionCount").textContent = data.counts.decisions;
    document.getElementById("demoWorkspacePill").classList.toggle("hidden", data.counts.demo_feedback === 0);

    // Honest status dots
    const groqOk = data.groq.configured;
    const hsOk = data.hindsight.configured;
    document.getElementById("groqDot").className = `status-dot ${groqOk ? "dot-ok" : "dot-warn"}`;
    document.getElementById("groqStatusShort").textContent = groqOk ? "Live" : "Fallback";
    document.getElementById("hindsightDot").className = `status-dot ${hsOk ? "dot-ok" : "dot-warn"}`;
    document.getElementById("hindsightStatusShort").textContent = hsOk ? "Live" : "Local Log";

    const banner = document.getElementById("serviceBanner");
    const warnings = [];
    if (!groqOk) warnings.push("<strong>Groq API</strong> not configured (<code>GROQ_API_KEY</code>) — analyses use transparent local rule-based fallback.");
    if (!hsOk) warnings.push("<strong>Hindsight Cloud</strong> not configured (<code>HINDSIGHT_API_KEY</code>) — memory events are logged locally as <code>local_only</code>.");
    if (warnings.length) {
      banner.innerHTML = warnings.join(" &nbsp;|&nbsp; ");
      banner.classList.remove("hidden");
    } else {
      banner.classList.add("hidden");
    }

    const assistantBadge = document.getElementById("assistantEngineBadge");
    if (assistantBadge) {
      assistantBadge.textContent = groqOk ? `Groq Live (${data.groq.model})` : "Local Data-Grounded Fallback";
      assistantBadge.className = `pill ${groqOk ? "pill-green" : "pill-amber"}`;
    }

    populateCategorySelects();
  } catch (err) {
    showToast(`Failed to check service status: ${err.message}`, "err");
  }
}

function populateCategorySelects() {
  const selects = [
    { id: "filterCategory", includeAll: true },
    { id: "trendCategory", includeAll: true },
    { id: "decCategory", includeAll: false },
  ];
  for (const cfg of selects) {
    const el = document.getElementById(cfg.id);
    if (!el) continue;
    const current = el.value;
    el.innerHTML = cfg.includeAll ? `<option value="All">All Categories</option>` : "";
    for (const cat of STATE.categories) {
      const opt = document.createElement("option");
      opt.value = cat;
      opt.textContent = cat;
      el.appendChild(opt);
    }
    if (current && [...el.options].some((o) => o.value === current)) {
      el.value = current;
    }
  }
}

// ---------------- SECTION 1: OVERVIEW ----------------
async function loadOverview() {
  try {
    const data = await API.get("/api/dashboard/overview");
    const k = data.kpis;
    document.getElementById("overviewEmptyBanner").classList.toggle("hidden", k.total_feedback > 0);

    document.getElementById("kpiTotal").textContent = k.total_feedback;
    document.getElementById("kpiTotalFoot").textContent = `${k.demo_records} demo · ${k.real_records} live`;
    document.getElementById("kpiPos").textContent = `${k.positive_pct}%`;
    document.getElementById("kpiPosCount").textContent = `${k.positive_count} responses`;
    document.getElementById("kpiNeg").textContent = `${k.negative_pct}%`;
    document.getElementById("kpiNegCount").textContent = `${k.negative_count} responses`;
    document.getElementById("kpiNeu").textContent = `${k.neutral_pct}%`;
    document.getElementById("kpiNeuCount").textContent = `${k.neutral_count} responses`;
    document.getElementById("kpiCritical").textContent = k.critical_issues;
    document.getElementById("kpiRecurring").textContent = k.recurring_complaints;
    document.getElementById("kpiEmerging").textContent = k.emerging_issues;
    document.getElementById("kpiDecisions").textContent = k.product_decisions;

    Charts.renderOverview(data.charts);

    // Recent feedback table
    const rf = document.getElementById("overviewRecentFeedback");
    rf.innerHTML = data.recent_feedback.length
      ? data.recent_feedback
          .map(
            (f) => `
        <tr style="cursor:pointer" onclick="openDetailModal(${f.id})">
          <td class="td-code">${esc(f.code)}${f.is_demo ? ' <span class="pill pill-demo">Demo</span>' : ""}</td>
          <td class="td-clip">${esc(f.text.slice(0, 88))}${f.text.length > 88 ? "…" : ""}</td>
          <td>${sentimentPill(f.sentiment)}</td>
          <td>${esc(f.category)}</td>
          <td>${severityPill(f.severity)}</td>
        </tr>`
          )
          .join("")
      : `<tr><td colspan="5" class="empty-cell">No feedback recorded yet.</td></tr>`;

    // Top reported issues
    document.getElementById("overviewTopIssues").innerHTML = data.recurring_issues.length
      ? data.recurring_issues
          .slice(0, 5)
          .map(
            (r) => `
        <div class="list-item">
          <div class="list-item-top">
            <span class="list-item-title">${esc(r.theme)}</span>
            ${severityPill(r.severity)}
          </div>
          <div class="list-item-desc">${esc(r.category)} · <strong>${r.count}</strong> negative reports · ${r.status}</div>
        </div>`
          )
          .join("")
      : `<div class="list-item"><div class="list-item-desc">No recurring issues detected yet.</div></div>`;

    // Recommended actions
    document.getElementById("overviewRecommendations").innerHTML = data.recommended_actions.length
      ? data.recommended_actions
          .map(
            (a) => `
        <div class="list-item">
          <div class="list-item-top"><span class="list-item-title">${esc(a.title)}</span>${severityPill(a.priority)}</div>
          <div class="list-item-desc">${esc(a.action)}</div>
        </div>`
          )
          .join("")
      : `<div class="list-item"><div class="list-item-desc">Recommendations will appear once negative feedback patterns are detected.</div></div>`;

    // Emerging
    document.getElementById("overviewEmerging").innerHTML = data.emerging_issues.length
      ? data.emerging_issues
          .map(
            (e) => `
        <div class="list-item">
          <div class="list-item-top"><span class="list-item-title">${esc(e.theme)}</span><span class="pill pill-indigo">${esc(e.trend)}</span></div>
          <div class="list-item-desc">${esc(e.category)} · ${e.recent_count} recent report(s)</div>
        </div>`
          )
          .join("")
      : `<div class="list-item"><div class="list-item-desc">No recent emerging spikes.</div></div>`;

    // Decisions
    document.getElementById("overviewDecisions").innerHTML = data.recent_decisions.length
      ? data.recent_decisions
          .map(
            (d) => `
        <div class="list-item">
          <div class="list-item-top"><span class="list-item-title">${esc(d.code)} · ${esc(d.related_issue)}</span>${statusPill(d.status)}</div>
          <div class="list-item-desc">${esc(d.evaluation_status)} · ${esc(shortDate(d.decision_date))}</div>
        </div>`
          )
          .join("")
      : `<div class="list-item"><div class="list-item-desc">No product decisions recorded yet.</div></div>`;

    // Memory events
    document.getElementById("overviewMemory").innerHTML = data.recent_memory_events.length
      ? data.recent_memory_events
          .slice(0, 5)
          .map(
            (m) => `
        <div class="list-item">
          <div class="list-item-top"><span class="list-item-title">${esc(m.operation.toUpperCase())} · ${esc(m.title.slice(0, 34))}</span>${statusPill(m.status)}</div>
          <div class="list-item-desc">${esc(shortDate(m.created_at))} · Bank: ${esc(m.bank_id)}</div>
        </div>`
          )
          .join("")
      : `<div class="list-item"><div class="list-item-desc">No Hindsight memory activity yet.</div></div>`;

    // Latest insight snapshot
    const ins = await API.get("/api/insights");
    const box = document.getElementById("overviewLatestInsight");
    if (ins.snapshot) {
      box.innerHTML = `<div style="margin-bottom:8px;display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
        ${statusPill(ins.snapshot.engine === "groq" ? "Groq Live" : "Local Fallback")}
        <span class="helper-text" style="margin:0">${esc(shortDate(ins.snapshot.created_at))} · Based on ${ins.snapshot.feedback_count} feedback items</span>
      </div><p>${esc(ins.snapshot.executive_summary)}</p>`;
    } else {
      box.innerHTML = `<p>No AI insight snapshot generated yet. Click <strong>Generate Insights</strong> to summarize your feedback database.</p>`;
    }
  } catch (err) {
    showToast(`Error loading overview: ${err.message}`, "err");
  }
}

// ---------------- SECTION 2: FEEDBACK INBOX ----------------
function debouncedLoadInbox() {
  clearTimeout(STATE.searchTimer);
  STATE.searchTimer = setTimeout(loadInbox, 240);
}

function clearInboxFilters() {
  document.getElementById("inboxSearch").value = "";
  document.getElementById("filterSentiment").value = "All";
  document.getElementById("filterCategory").value = "All";
  document.getElementById("filterSeverity").value = "All";
  document.getElementById("filterDateFrom").value = "";
  document.getElementById("filterDateTo").value = "";
  document.getElementById("sortBy").value = "date";
  loadInbox();
}

async function loadInbox() {
  try {
    const params = new URLSearchParams({
      search: document.getElementById("inboxSearch").value.trim(),
      sentiment: document.getElementById("filterSentiment").value,
      category: document.getElementById("filterCategory").value,
      severity: document.getElementById("filterSeverity").value,
      date_from: document.getElementById("filterDateFrom").value,
      date_to: document.getElementById("filterDateTo").value,
      sort_by: document.getElementById("sortBy").value,
      sort_dir: "desc",
    });
    const data = await API.get(`/api/feedback?${params}`);
    document.getElementById("inboxResultCount").textContent = `${data.total} feedback record(s)`;
    const tbody = document.getElementById("inboxTableBody");
    if (!data.feedback.length) {
      tbody.innerHTML = `<tr><td colspan="10" class="empty-cell">No feedback matches your current filters.</td></tr>`;
      return;
    }
    tbody.innerHTML = data.feedback
      .map(
        (f) => `
      <tr>
        <td class="td-code">${esc(f.code)}${f.is_demo ? '<br><span class="pill pill-demo">Demo</span>' : ""}</td>
        <td class="td-clip"><strong>${esc(f.customer_name)}</strong> · <span class="helper-text">${esc(f.channel)}</span><br>${esc(f.text)}</td>
        <td>${sentimentPill(f.sentiment)}</td>
        <td><strong>${f.sentiment_score > 0 ? "+" : ""}${f.sentiment_score.toFixed(2)}</strong></td>
        <td>${esc(f.category)}</td>
        <td>${severityPill(f.severity)}</td>
        <td>${esc(f.emotion)}</td>
        <td style="white-space:nowrap">${esc(shortDate(f.feedback_date))}</td>
        <td>
          ${statusPill(f.analysis_status)}
          <div class="helper-text" style="margin-top:3px">${f.analysis_engine === "groq" ? "Groq AI" : "Local fallback"}</div>
        </td>
        <td style="white-space:nowrap">
          <button class="btn btn-ghost btn-sm" onclick="openDetailModal(${f.id})">View</button>
          <button class="btn btn-danger-ghost btn-sm" onclick="confirmDeleteFeedback(${f.id}, '${esc(f.code)}')">Delete</button>
        </td>
      </tr>`
      )
      .join("");
  } catch (err) {
    showToast(`Failed to load feedback inbox: ${err.message}`, "err");
  }
}

function fillExampleFeedback() {
  document.getElementById("fbCustomer").value = "Meera Nair";
  document.getElementById("fbChannel").value = "Web Checkout";
  document.getElementById("fbText").value = "My payment failed twice on checkout with a timeout error and the loading spinner stayed stuck for over a minute.";
}

async function submitFeedbackForm(e) {
  e.preventDefault();
  const btn = document.getElementById("fbSubmitBtn");
  btn.disabled = true;
  btn.textContent = "Analyzing...";
  try {
    const res = await API.post("/api/feedback", {
      customer_name: document.getElementById("fbCustomer").value,
      channel: document.getElementById("fbChannel").value,
      feedback_date: document.getElementById("fbDate").value,
      text: document.getElementById("fbText").value,
    });
    document.getElementById("addFeedbackForm").reset();
    document.getElementById("fbDate").value = new Date().toISOString().slice(0, 10);
    const engineLabel = res.feedback.analysis_engine === "groq" ? "Groq AI" : "local fallback";
    showToast(`Saved ${res.feedback.code} (${res.feedback.sentiment}, ${res.feedback.severity}) via ${engineLabel}.`, "ok");
    await refreshCurrentSection();
  } catch (err) {
    showToast(err.message, "err");
  } finally {
    btn.disabled = false;
    btn.textContent = "Analyze & Save Feedback";
  }
}

function openAddFeedbackModal() {
  document.getElementById("addFeedbackModal").classList.remove("hidden");
}

function closeModal(id) {
  document.getElementById(id).classList.add("hidden");
}

async function submitQuickFeedback(e) {
  e.preventDefault();
  const btn = document.getElementById("modalFbSubmitBtn");
  btn.disabled = true;
  btn.textContent = "Analyzing...";
  try {
    const res = await API.post("/api/feedback", {
      customer_name: document.getElementById("modalFbCustomer").value,
      channel: document.getElementById("modalFbChannel").value,
      text: document.getElementById("modalFbText").value,
    });
    document.getElementById("modalFbText").value = "";
    document.getElementById("modalFbCustomer").value = "";
    closeModal("addFeedbackModal");
    showToast(`Saved ${res.feedback.code} (${res.feedback.sentiment})`, "ok");
    await refreshCurrentSection();
  } catch (err) {
    showToast(err.message, "err");
  } finally {
    btn.disabled = false;
    btn.textContent = "Analyze & Save";
  }
}

function updateCsvLabel() {
  const input = document.getElementById("csvFileInput");
  const label = document.getElementById("csvFileName");
  label.textContent = input.files.length ? `Selected: ${input.files[0].name}` : "Choose a .csv file (required column: feedback / text / comment)";
}

async function uploadCsvForm(e) {
  e.preventDefault();
  const fileInput = document.getElementById("csvFileInput");
  if (!fileInput.files.length) return showToast("Please select a CSV file.", "warn");
  const btn = document.getElementById("csvSubmitBtn");
  btn.disabled = true;
  btn.textContent = "Uploading & Analyzing...";
  try {
    const fd = new FormData();
    fd.append("file", fileInput.files[0]);
    fd.append("batch_name", document.getElementById("csvBatchName").value);
    fd.append("phase", document.getElementById("csvPhase").value);
    const res = await API.upload("/api/feedback/upload-csv", fd);
    document.getElementById("csvUploadForm").reset();
    updateCsvLabel();
    showToast(`Imported ${res.imported} row(s) (${res.skipped} skipped) into '${res.batch.name}'.`, "ok");
    await refreshCurrentSection();
  } catch (err) {
    showToast(err.message, "err");
  } finally {
    btn.disabled = false;
    btn.textContent = "Upload & Analyze Batch";
  }
}

function downloadSampleCsv() {
  const csv = [
    "date,customer_name,channel,feedback",
    '2026-12-12,Sample User 1,Web Checkout,"Payment failed twice on checkout with a timeout error."',
    '2026-12-13,Sample User 2,Mobile App,"The dashboard loads very slowly on mobile data."',
    '2026-12-14,Sample User 3,Web App,"Love the clean design and fast onboarding flow!"',
  ].join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "feedbackiq_template.csv";
  a.click();
}

async function openDetailModal(id) {
  try {
    const f = await API.get(`/api/feedback/${id}`);
    document.getElementById("detailTitle").textContent = `${f.code} — ${f.issue_theme}`;
    const kwHtml = (f.keywords || []).map((k) => `<span class="pill pill-indigo">${esc(k)}</span>`).join(" ") || `<span class="helper-text">None</span>`;
    document.getElementById("detailContent").innerHTML = `
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px">
        ${sentimentPill(f.sentiment)} ${severityPill(f.severity)} ${statusPill(f.analysis_engine === "groq" ? "Groq AI" : "Local Fallback")}
        ${f.is_demo ? `<span class="pill pill-demo">Demo Record</span>` : ""}
      </div>
      <div class="callout callout-soft"><strong>Original Feedback:</strong><br>${esc(f.text)}</div>
      <div class="detail-grid">
        <div class="detail-box"><span>Customer</span><strong>${esc(f.customer_name)}</strong></div>
        <div class="detail-box"><span>Channel</span><strong>${esc(f.channel)}</strong></div>
        <div class="detail-box"><span>Category</span><strong>${esc(f.category)}</strong></div>
        <div class="detail-box"><span>Emotion</span><strong>${esc(f.emotion)}</strong></div>
        <div class="detail-box"><span>Sentiment Score</span><strong>${f.sentiment_score.toFixed(2)}</strong></div>
        <div class="detail-box"><span>Date</span><strong>${esc(shortDate(f.feedback_date))}</strong></div>
        <div class="detail-box"><span>Model / Engine</span><strong>${esc(f.analysis_model || f.analysis_engine)}</strong></div>
        <div class="detail-box"><span>Hindsight Sync</span><strong>${esc(f.hindsight_status)}</strong></div>
      </div>
      <div class="list-item" style="margin-bottom:10px">
        <span class="list-item-title">Why this analysis?</span>
        <span class="list-item-desc">${esc(f.ai_reasoning)}</span>
      </div>
      <div class="list-item" style="margin-bottom:10px">
        <span class="list-item-title">Recommended Action</span>
        <span class="list-item-desc">${esc(f.recommendation)}</span>
      </div>
      <div style="margin-bottom:14px"><strong style="font-size:12px;color:var(--text-muted)">Keywords:</strong> ${kwHtml}</div>
      <div class="form-actions">
        <button class="btn btn-outline btn-sm" onclick="reanalyzeFeedback(${f.id})">Re-analyze with AI</button>
        <button class="btn btn-danger-ghost btn-sm" onclick="closeModal('detailModal'); confirmDeleteFeedback(${f.id}, '${esc(f.code)}')">Delete</button>
      </div>`;
    document.getElementById("detailModal").classList.remove("hidden");
  } catch (err) {
    showToast(err.message, "err");
  }
}

async function reanalyzeFeedback(id) {
  try {
    const res = await API.post(`/api/feedback/${id}/analyze`);
    showToast(`Re-analyzed ${res.feedback.code} via ${res.feedback.analysis_engine}.`, "ok");
    await openDetailModal(id);
    if (STATE.section === "inbox") loadInbox();
  } catch (err) {
    showToast(err.message, "err");
  }
}

async function confirmDeleteFeedback(id, code) {
  if (!window.confirm(`Delete feedback ${code}? This cannot be undone.`)) return;
  try {
    await API.del(`/api/feedback/${id}`);
    showToast(`Deleted ${code}.`, "ok");
    await refreshCurrentSection();
  } catch (err) {
    showToast(err.message, "err");
  }
}

// ---------------- SECTION 3: AI INSIGHTS ----------------
async function loadInsights() {
  try {
    const data = await API.get("/api/insights");
    renderInsightsView(data.snapshot, data.overview);
  } catch (err) {
    showToast(`Error loading insights: ${err.message}`, "err");
  }
}

async function generateInsights(switchAfter = false) {
  const btn = document.getElementById("generateInsightsBtn");
  if (btn) {
    btn.disabled = true;
    btn.textContent = "Synthesizing...";
  }
  try {
    const data = await API.post("/api/insights/generate");
    renderInsightsView(data.snapshot, data.overview);
    showToast(`Insights generated via ${data.snapshot.engine === "groq" ? "Groq AI" : "local fallback"}.`, "ok");
    if (switchAfter) navigateTo("insights");
    else if (STATE.section === "overview") loadOverview();
  } catch (err) {
    showToast(err.message, "err");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = `Generate Fresh AI Insights`;
    }
  }
}

function renderInsightsView(snapshot, overview) {
  const k = overview.kpis;
  const badge = document.getElementById("insightsEngineBadge");
  if (snapshot) {
    const isLive = snapshot.engine === "groq";
    badge.textContent = isLive ? `Groq Live (${snapshot.model})` : "Local Fallback (No Groq Key)";
    badge.className = `pill ${isLive ? "pill-green" : "pill-amber"}`;
    document.getElementById("insightsSummary").textContent = snapshot.executive_summary || "";

    const p = snapshot.payload || {};
    document.getElementById("insightsRisks").innerHTML = (p.emerging_risks || [])
      .map((r) => `<span class="pill pill-rose">⚠ ${esc(r)}</span>`)
      .join("");

    document.getElementById("insightsThemesGrid").innerHTML = (p.themes || []).length
      ? p.themes
          .map(
            (t) => `
        <div class="theme-card">
          <div class="list-item-top">
            <h4>${esc(t.theme)}</h4>
            ${severityPill(t.priority)}
          </div>
          <div class="helper-text" style="margin:0">${esc(t.sentiment || "")} ${t.category ? `· ${esc(t.category)}` : ""}</div>
          <p>${esc(t.why || "")}</p>
          <div style="display:flex;gap:5px;flex-wrap:wrap">${(t.example_codes || []).map((c) => `<span class="pill pill-indigo">${esc(c)}</span>`).join("")}</div>
        </div>`
          )
          .join("")
      : `<p class="helper-text">No themes yet. Add feedback and regenerate insights.</p>`;

    document.getElementById("insightsRecommendations").innerHTML = (p.recommendations || []).length
      ? p.recommendations
          .map(
            (rec) => `
        <div class="rec-card">
          <div class="list-item-top"><h4>${esc(rec.title)}</h4>${severityPill(rec.priority)}</div>
          <div class="helper-text" style="margin:0">${esc(rec.category || "")}</div>
          <p><strong>Why:</strong> ${esc(rec.rationale || "")}</p>
          <p><strong>Action:</strong> ${esc(rec.action || "")}</p>
        </div>`
          )
          .join("")
      : `<p class="helper-text">No recommendations generated yet.</p>`;
  } else {
    badge.textContent = "Not Generated";
    badge.className = "pill pill-slate";
  }

  // Sentiment bars
  document.getElementById("insightsSentimentBars").innerHTML = `
    <div class="bar-row"><div class="bar-row-top"><span>Positive</span><span>${k.positive_pct}% (${k.positive_count})</span></div><div class="bar-track"><div class="bar-fill" style="width:${k.positive_pct}%;background:#10b981"></div></div></div>
    <div class="bar-row"><div class="bar-row-top"><span>Negative</span><span>${k.negative_pct}% (${k.negative_count})</span></div><div class="bar-track"><div class="bar-fill" style="width:${k.negative_pct}%;background:#ef4444"></div></div></div>
    <div class="bar-row"><div class="bar-row-top"><span>Neutral</span><span>${k.neutral_pct}% (${k.neutral_count})</span></div><div class="bar-track"><div class="bar-fill" style="width:${k.neutral_pct}%;background:#94a3b8"></div></div></div>
  `;

  // Top complaints
  document.getElementById("insightsTopComplaints").innerHTML = overview.recurring_issues.length
    ? overview.recurring_issues
        .slice(0, 5)
        .map(
          (r) => `
      <div class="list-item">
        <div class="list-item-top"><span class="list-item-title">${esc(r.theme)}</span>${severityPill(r.severity)}</div>
        <div class="list-item-desc">${r.count} complaints · Examples: ${esc(r.example_codes.join(", "))}</div>
      </div>`
        )
        .join("")
    : `<div class="list-item"><div class="list-item-desc">No recurring complaints identified yet.</div></div>`;
}

// ---------------- SECTION 4: TREND ANALYSIS ----------------
function setTrendGranularity(gran) {
  STATE.granularity = gran;
  document.querySelectorAll("[data-gran]").forEach((b) => b.classList.toggle("active", b.dataset.gran === gran));
  document.getElementById("trendGranLabel").textContent = gran.charAt(0).toUpperCase() + gran.slice(1);
  loadTrends();
}

async function loadTrends() {
  try {
    const params = new URLSearchParams({
      granularity: STATE.granularity,
      category: document.getElementById("trendCategory").value,
      date_from: document.getElementById("trendFrom").value,
      date_to: document.getElementById("trendTo").value,
    });
    const data = await API.get(`/api/trends?${params}`);
    Charts.renderTrends(data);

    const comp = data.comparison;
    document.getElementById("trendCompBadge").textContent = comp.has_comparison ? `${comp.outcome}` : "Pending Data";
    document.getElementById("trendComparisonSummary").innerHTML = comp.has_comparison
      ? `<strong>${esc(comp.category)} (${esc(comp.outcome)}):</strong> ${esc(comp.summary)}<br><em>Next step:</em> ${esc(comp.recommendation)}`
      : esc(comp.message || "Add baseline and post-fix batches to compare improvement.");

    const tbody = document.getElementById("recurringTableBody");
    tbody.innerHTML = data.recurring_issues.length
      ? data.recurring_issues
          .map(
            (r) => `
        <tr>
          <td><strong>${esc(r.theme)}</strong></td>
          <td>${esc(r.category)}</td>
          <td><strong>${r.count}</strong></td>
          <td>${r.critical_count}</td>
          <td>${r.batches_affected}</td>
          <td>${r.avg_sentiment.toFixed(2)}</td>
          <td>${statusPill(r.status)}</td>
          <td class="td-clip">${esc(r.recommendation)}</td>
        </tr>`
          )
          .join("")
      : `<tr><td colspan="8" class="empty-cell">No recurring issues detected in this range.</td></tr>`;

    document.getElementById("trendEmergingGrid").innerHTML = data.emerging_issues.length
      ? data.emerging_issues
          .map(
            (e) => `
        <div class="theme-card">
          <div class="list-item-top"><h4>${esc(e.theme)}</h4><span class="pill pill-indigo">${esc(e.trend)}</span></div>
          <p>${esc(e.category)} · ${e.recent_count} recent vs ${e.previous_count} earlier report(s).</p>
        </div>`
          )
          .join("")
      : `<p class="helper-text">No newly emerging spikes detected.</p>`;
  } catch (err) {
    showToast(`Failed to load trends: ${err.message}`, "err");
  }
}

// ---------------- SECTION 5: AI ASSISTANT ----------------
function askPreset(text) {
  document.getElementById("assistantInput").value = text;
  document.getElementById("assistantSendBtn").click();
}

function appendChatMessage(role, text, metaHtml = "") {
  const wrap = document.getElementById("chatMessages");
  const msg = document.createElement("div");
  msg.className = `chat-msg ${role === "user" ? "msg-user" : "msg-assistant"}`;
  msg.innerHTML = `
    <div class="msg-avatar">${role === "user" ? "PM" : "IQ"}</div>
    <div class="msg-body">${esc(text)}${metaHtml ? `<div class="msg-meta">${metaHtml}</div>` : ""}</div>`;
  wrap.appendChild(msg);
  wrap.scrollTop = wrap.scrollHeight;
}

async function sendAssistantMessage(e) {
  e.preventDefault();
  const input = document.getElementById("assistantInput");
  const q = input.value.trim();
  if (!q) return;
  input.value = "";
  appendChatMessage("user", q);
  const btn = document.getElementById("assistantSendBtn");
  btn.disabled = true;
  btn.textContent = "Thinking...";
  try {
    const res = await API.post("/api/assistant/ask", { question: q });
    const badges = [
      statusPill(res.engine === "groq" ? "Groq AI" : "Local Fallback"),
      res.hindsight_recall ? statusPill(res.hindsight_recall.status === "live_hindsight" ? "Hindsight Recall Live" : "Local Memory Log") : "",
      ...(res.evidence_codes || []).map((c) => `<span class="pill pill-indigo">${esc(c)}</span>`),
    ].join("");
    appendChatMessage("assistant", res.answer, badges);
  } catch (err) {
    appendChatMessage("assistant", `Error: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "Ask AI";
  }
}

// ---------------- SECTION 6: PRODUCT DECISIONS ----------------
async function loadDecisions() {
  try {
    const data = await API.get("/api/decisions");
    document.getElementById("decisionCountTag").textContent = `${data.decisions.length} Decision(s)`;
    const tbody = document.getElementById("decisionsTableBody");
    if (!data.decisions.length) {
      tbody.innerHTML = `<tr><td colspan="9" class="empty-cell">No product decisions recorded yet. Record a decision above or run Step 2 in Memory &amp; Intelligence.</td></tr>`;
      return;
    }
    tbody.innerHTML = data.decisions
      .map(
        (d) => `
      <tr>
        <td class="td-code">${esc(d.code)}${d.is_demo ? '<br><span class="pill pill-demo">Demo</span>' : ""}</td>
        <td><strong>${esc(d.related_issue)}</strong><br><span class="helper-text">${esc(d.related_category)}</span></td>
        <td class="td-clip">${esc(d.solution_description)}</td>
        <td>${severityPill(d.priority)}</td>
        <td>
          <select onchange="updateDecisionStatus(${d.id}, this.value)" style="min-width:118px;padding:5px 7px;font-size:12px">
            ${["Proposed", "In progress", "Implemented", "Evaluated"].map((s) => `<option ${d.status === s ? "selected" : ""}>${s}</option>`).join("")}
          </select>
        </td>
        <td style="white-space:nowrap">${esc(shortDate(d.decision_date))}</td>
        <td>${statusPill(d.evaluation_status)}</td>
        <td>${statusPill(d.hindsight_status)}</td>
        <td style="white-space:nowrap">
          <button class="btn btn-outline btn-sm" onclick="evaluateDecision(${d.id})">Evaluate Impact</button>
          <button class="btn btn-danger-ghost btn-sm" onclick="deleteDecision(${d.id}, '${esc(d.code)}')">Delete</button>
        </td>
      </tr>`
      )
      .join("");
  } catch (err) {
    showToast(`Failed to load decisions: ${err.message}`, "err");
  }
}

async function submitDecisionForm(e) {
  e.preventDefault();
  const btn = document.getElementById("decSubmitBtn");
  btn.disabled = true;
  btn.textContent = "Saving...";
  try {
    const res = await API.post("/api/decisions", {
      related_issue: document.getElementById("decIssue").value,
      related_category: document.getElementById("decCategory").value,
      problem_description: document.getElementById("decProblem").value,
      solution_description: document.getElementById("decSolution").value,
      priority: document.getElementById("decPriority").value,
      status: document.getElementById("decStatus").value,
      decision_date: document.getElementById("decDate").value,
      notes: document.getElementById("decNotes").value,
    });
    document.getElementById("decisionForm").reset();
    document.getElementById("decDate").value = new Date().toISOString().slice(0, 10);
    showToast(`Decision ${res.decision.code} saved (Memory: ${res.decision.hindsight_status}).`, "ok");
    await refreshCurrentSection();
  } catch (err) {
    showToast(err.message, "err");
  } finally {
    btn.disabled = false;
    btn.textContent = "Record Decision & Retain Memory";
  }
}

async function updateDecisionStatus(id, status) {
  try {
    await API.patch(`/api/decisions/${id}`, { status });
    showToast(`Updated decision status to ${status}.`, "ok");
  } catch (err) {
    showToast(err.message, "err");
  }
}

async function evaluateDecision(id) {
  try {
    showToast("Evaluating decision against feedback history & Hindsight Reflect...");
    const res = await API.post(`/api/decisions/${id}/evaluate`);
    showToast(`Evaluation complete: ${res.evaluation.outcome}`, "ok");
    await loadDecisions();
  } catch (err) {
    showToast(err.message, "err");
  }
}

async function deleteDecision(id, code) {
  if (!window.confirm(`Delete decision ${code}?`)) return;
  try {
    await API.del(`/api/decisions/${id}`);
    showToast(`Deleted ${code}.`, "ok");
    await refreshCurrentSection();
  } catch (err) {
    showToast(err.message, "err");
  }
}

// ---------------- SECTION 7: MEMORY & INTELLIGENCE ----------------
async function loadMemory() {
  try {
    const data = await API.get("/api/memory/overview");
    const st = data.status;
    document.getElementById("memoryBannerText").textContent = st.message;
    document.getElementById("memRetainCount").textContent = st.counts.retain;
    document.getElementById("memRecallCount").textContent = st.counts.recall;
    document.getElementById("memReflectCount").textContent = st.counts.reflect;
    document.getElementById("memLiveCount").textContent = st.counts.live_events;

    Charts.renderComparisonChart("chartMemoryComparison", data.comparison);
    const comp = data.comparison;
    const outcomePill = document.getElementById("memCompOutcome");
    outcomePill.textContent = comp.has_comparison ? comp.outcome : "Waiting";
    outcomePill.className = `pill ${comp.has_comparison ? (comp.outcome === "Improved" ? "pill-green" : comp.outcome === "Worsened" ? "pill-red" : "pill-amber") : "pill-slate"}`;
    document.getElementById("memCompDetails").innerHTML = comp.has_comparison
      ? `<strong>${esc(comp.category)}:</strong> ${esc(comp.summary)}<br><strong>Recommendation:</strong> ${esc(comp.recommendation)}`
      : esc(comp.message || "Run Steps 1, 2, and 3 above to generate the before-and-after comparison.");

    document.getElementById("memLogCount").textContent = `${data.events.length} Event(s)`;
    const tbody = document.getElementById("memoryLogTableBody");
    tbody.innerHTML = data.events.length
      ? data.events
          .map(
            (ev) => `
        <tr>
          <td><span class="pill pill-indigo">${esc(ev.operation.toUpperCase())}</span></td>
          <td><strong>${esc(ev.title)}</strong></td>
          <td class="td-clip">${esc(ev.content.slice(0, 130))}${ev.content.length > 130 ? "…" : ""}</td>
          <td class="td-clip">${esc((ev.response_text || ev.error_message || "").slice(0, 150))}</td>
          <td>${statusPill(ev.status)}</td>
          <td><code>${esc(ev.bank_id)}</code></td>
          <td style="white-space:nowrap">${esc(shortDate(ev.created_at))}</td>
        </tr>`
          )
          .join("")
      : `<tr><td colspan="7" class="empty-cell">No memory events yet. Run the demo scenario or use the console above.</td></tr>`;
  } catch (err) {
    showToast(`Failed to load memory dashboard: ${err.message}`, "err");
  }
}

function setMemoryOp(op) {
  STATE.memoryOp = op;
  document.querySelectorAll("[data-op]").forEach((b) => b.classList.toggle("active", b.dataset.op === op));
  document.getElementById("memOpTitle").classList.toggle("hidden", op !== "retain");
  document.getElementById("memOpBtn").textContent = `Execute ${op.charAt(0).toUpperCase() + op.slice(1)}`;
}

async function runMemoryOperation(e) {
  e.preventDefault();
  const text = document.getElementById("memOpText").value.trim();
  const title = document.getElementById("memOpTitle").value.trim() || "Manual Memory Event";
  const output = document.getElementById("memOpOutput");
  output.textContent = `Running Hindsight ${STATE.memoryOp}...`;
  try {
    const body = STATE.memoryOp === "retain" ? { title, content: text } : { query: text };
    const res = await API.post(`/api/memory/${STATE.memoryOp}`, body);
    output.textContent = JSON.stringify(res, null, 2);
    showToast(`Hindsight ${STATE.memoryOp}: ${res.status}`, res.ok ? "ok" : "warn");
    await loadMemory();
  } catch (err) {
    output.textContent = `Error: ${err.message}`;
    showToast(err.message, "err");
  }
}

// ---------------- Guided Demo Actions ----------------
async function runDemoStep1() {
  try {
    const res = await API.post("/api/demo/load-batch1");
    showToast(res.message, "ok");
    await refreshCurrentSection();
  } catch (err) {
    showToast(err.message, "err");
  }
}

async function runDemoStep2() {
  try {
    const res = await API.post("/api/demo/record-decision");
    showToast(res.message, "ok");
    await refreshCurrentSection();
  } catch (err) {
    showToast(err.message, "err");
  }
}

async function runDemoStep3() {
  try {
    const res = await API.post("/api/demo/load-batch2-and-compare");
    showToast(res.message, "ok");
    await refreshCurrentSection();
  } catch (err) {
    showToast(err.message, "err");
  }
}

async function loadFullDemoWorkspace() {
  const btn = document.getElementById("sidebarDemoBtn");
  if (btn) {
    btn.disabled = true;
    btn.textContent = "Loading Demo...";
  }
  try {
    const res = await API.post("/api/demo/load-full");
    showToast(res.message, "ok");
    await refreshCurrentSection();
  } catch (err) {
    showToast(err.message, "err");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "Load Demo Workspace";
    }
  }
}

async function resetDemoData() {
  if (!window.confirm("Remove all clearly-labeled demo records? Real/manual/CSV records will be kept.")) return;
  try {
    const res = await API.post("/api/demo/reset");
    showToast(res.message, "ok");
    await refreshCurrentSection();
  } catch (err) {
    showToast(err.message, "err");
  }
}
