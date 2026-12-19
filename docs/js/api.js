/* FeedbackIQ (GitHub Pages Edition) — API adapter routed to LocalBackend */

const API = {
  get(url) {
    return LocalBackend.handle(url, "GET");
  },
  post(url, body = {}) {
    return LocalBackend.handle(url, "POST", body);
  },
  patch(url, body = {}) {
    return LocalBackend.handle(url, "PATCH", body);
  },
  del(url) {
    return LocalBackend.handle(url, "DELETE");
  },
  upload(url, formData) {
    return LocalBackend.handle(url, "POST", formData);
  },
};

function esc(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function showToast(message, type = "info") {
  const wrap = document.getElementById("toastContainer");
  if (!wrap) return;
  const el = document.createElement("div");
  el.className = `toast ${type === "ok" ? "toast-ok" : type === "err" ? "toast-err" : type === "warn" ? "toast-warn" : ""}`;
  el.textContent = message;
  wrap.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transition = "opacity 0.25s ease";
    setTimeout(() => el.remove(), 260);
  }, 4200);
}

function sentimentPill(sentiment) {
  const s = (sentiment || "Neutral").toLowerCase();
  if (s === "positive") return `<span class="pill pill-green">Positive</span>`;
  if (s === "negative") return `<span class="pill pill-red">Negative</span>`;
  return `<span class="pill pill-slate">Neutral</span>`;
}

function severityPill(severity) {
  const s = (severity || "Low").toLowerCase();
  if (s === "critical") return `<span class="pill pill-rose">Critical</span>`;
  if (s === "high") return `<span class="pill pill-amber">High</span>`;
  if (s === "medium") return `<span class="pill pill-indigo">Medium</span>`;
  return `<span class="pill pill-slate">Low</span>`;
}

function statusPill(status) {
  const s = (status || "").toLowerCase();
  if (s === "live_hindsight" || s === "analyzed" || s === "improved" || s === "evaluated") {
    return `<span class="pill pill-green">${esc(status.replace(/_/g, " "))}</span>`;
  }
  if (s === "error" || s === "worsened") {
    return `<span class="pill pill-red">${esc(status.replace(/_/g, " "))}</span>`;
  }
  if (s === "local_only" || s === "partially improved" || s === "in progress") {
    return `<span class="pill pill-amber">${esc(status.replace(/_/g, " "))}</span>`;
  }
  return `<span class="pill pill-indigo">${esc((status || "pending").replace(/_/g, " "))}</span>`;
}

function shortDate(iso) {
  if (!iso) return "—";
  return String(iso).slice(0, 10);
}
