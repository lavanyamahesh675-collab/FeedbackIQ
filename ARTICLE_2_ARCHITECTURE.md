# Engineering FeedbackIQ: Honest AI Fallbacks, Retain-Recall-Reflect Memory, and Zero-Framework SaaS Architecture

> **A technical deep dive into building a stateful feedback intelligence platform with Python Flask, Groq AI, Hindsight Cloud, SQLite, and Vanilla JavaScript.**

- **Live Prototype (24/7):** https://lavanyamahesh675-collab.github.io/FeedbackIQ/
- **First Article (Product Walkthrough):** https://lavanyamahesh675-collab.github.io/FeedbackIQ/article.html
- **GitHub Repository:** https://github.com/lavanyamahesh675-collab/FeedbackIQ

---

## 1. Why No React, No Vector DB Boilerplate, and No Fake AI

When building hackathon prototypes, it is tempting to reach for heavy frontend frameworks, mock AI responses behind hardcoded dictionaries, or wire up a brittle vector store from scratch. For **FeedbackIQ**, we made three deliberate engineering choices:

1. **Keep the stack lean and inspectable:** Python + Flask + SQLAlchemy + SQLite on the backend; HTML5 + CSS3 + Vanilla JS + Chart.js 4 on the frontend.
2. **Delegate long-term semantic & temporal memory to Hindsight Cloud:** Instead of rebuilding RAG pipelines, `services/hindsight_service.py` wraps the real `hindsight-client==1.3.3` SDK around three verbs—**Retain**, **Recall**, and **Reflect**.
3. **Adopt a strict Honest Fallback Policy:** If `GROQ_API_KEY` or `HINDSIGHT_API_KEY` is missing or rate-limited, the app stays completely usable *without ever pretending a fallback result came from Groq or Hindsight Cloud*.

---

## 2. How the Memory Audit Trail Works (`MemoryEvent`)

One common mistake in AI-memory apps is treating memory writes as invisible side effects. In FeedbackIQ, every `retain`, `recall`, and `reflect` call writes a structured audit record into SQLite (`MemoryEvent` in `models.py`):

- `operation`: `retain` | `recall` | `reflect`
- `status`: `live_hindsight` | `local_only` | `error`
- `bank_id`: real Hindsight bank ID when synced live, or `local-audit-log` when unconfigured
- `title`, `content`, `response_text`, `error_message`, `metadata_json`

This makes persistent memory **verifiable** inside the UI—judges can immediately see whether an operation reached Hindsight Cloud or stayed local.

### Matching the Real `hindsight-client 1.3.3` Signature
During QA, we inspected the installed SDK directly rather than guessing arguments:
- `Hindsight(base_url=..., api_key=..., timeout=30.0)`
- `client.retain(bank_id=..., content=..., context=..., metadata=str_meta, tags=["feedbackiq", category])`
- `client.recall(bank_id=..., query=...)`
- `client.reflect(bank_id=..., query=...)`

A REST fallback targeting `/v1/default/banks/{bank_id}/memories/{retain|recall|reflect}` handles environments where the SDK client fails to initialize.

---

## 3. Dual-Engine AI Analysis (`services/groq_service.py`)

FeedbackIQ uses Groq's `llama-3.3-70b-versatile` model with JSON mode (`response_format={"type": "json_object"}`) to classify every piece of feedback into:

- Sentiment (`Positive` / `Negative` / `Neutral`) and score (`-1.0` to `+1.0`)
- Category (9 normalized buckets including `Payments & Checkout`, `Authentication & Login`, `Performance & Speed`, etc.)
- Issue theme, severity (`Critical` / `High` / `Medium` / `Low`), emotion, keywords
- Explainable reasoning (`ai_reasoning`) and an actionable product recommendation

Every returned dictionary includes `engine` (`"groq"` or `"local_fallback"`) and `model`, persisted directly on the `Feedback` row so users always know the exact provenance of every label.

---

## 4. Measuring Whether Product Fixes Actually Worked

Most dashboards stop at sentiment counts. `services/analytics_service.py` adds a deterministic **Before-and-After Comparison** engine (`compare_category_batches`) that pairs `baseline` and `post_fix` CSV/demo batches (or falls back to a chronological split when >= 4 records exist):

- Computes negative report counts, negative %, critical counts, and average sentiment delta
- Classifies the outcome (`Improved`, `Partially Improved`, `Unchanged`, `Worsened`, or `Insufficient Data`)
- Feeds the verified SQLite numbers into **Hindsight Reflect** when evaluating a `ProductDecision` (`POST /api/decisions/<id>/evaluate`)

In the built-in 28-record demo dataset (`Payments & Checkout`), negative complaints drop from **5 to 2** after `DEC-001`, automatically transitioning the decision status to **Evaluated** (`Improved`).

---

## 5. Two Deployment Modes From One Codebase

1. **Full Production Backend (Render / Vercel / Local Flask):** Uses `app.py`, SQLite (or Render persistent disk via `SQLITE_PATH=/var/data/feedbackiq.db`), Gunicorn (`Procfile` / `render.yaml`), live Groq AI, and live Hindsight Cloud.
2. **Zero-API-Key Public Edition (GitHub Pages in `docs/`):** Reuses the exact same `styles.css`, `charts.js`, and 7-section UI, backed by `docs/js/local-backend.js` (`localStorage` + browser heuristics) so anyone can evaluate the full prototype 24/7 with zero login or API keys.

---

## 6. Verification Checklist

- **Pytest suite (`tests/test_app.py`):** 6/6 tests passing covering health/status, honest engine labeling, feedback CRUD + validation, CSV upload validation, full 3-step demo workflow, trend aggregations, insights, AI Assistant, and decision evaluation.
- **Frontend checks:** `node --check` passes across all JS modules; zero missing DOM/chart IDs; HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`) enabled.
- **Security:** `.env` excluded via `.gitignore`, placeholder-only `.env.example`, and zero hardcoded API keys.

---

## Links

- **Live Prototype:** https://lavanyamahesh675-collab.github.io/FeedbackIQ/
- **Product Walkthrough Article:** https://lavanyamahesh675-collab.github.io/FeedbackIQ/article.html
- **GitHub Source Code:** https://github.com/lavanyamahesh675-collab/FeedbackIQ
