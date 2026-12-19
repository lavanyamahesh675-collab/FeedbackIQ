# FeedbackIQ

> **Transform scattered customer opinions into intelligent product decisions.**

**Live 24/7 Free Website (Zero API Keys Required):** https://lavanyamahesh675-collab.github.io/FeedbackIQ/  
**GitHub Repository:** https://github.com/lavanyamahesh675-collab/FeedbackIQ

**FeedbackIQ** does not just analyze what customers are saying today. It **remembers** what happened yesterday, connects **product decisions** with historical feedback via **Hindsight Cloud**, and helps teams evaluate whether their improvements actually worked.

---

## Problem Statement

Most feedback tools treat every survey or support ticket in isolation — a cold start every time a new batch arrives. Teams repeatedly rediscover the same bugs, lose track of which engineering fixes were shipped, and struggle to prove whether customer sentiment actually improved after a release.

## Solution

FeedbackIQ pairs **real-time Groq AI analysis** with **Hindsight Cloud persistent memory (`Retain · Recall · Reflect`)** inside a clean, light-theme SaaS workspace powered by **Python Flask**, **SQLite**, **Vanilla JavaScript**, and **Chart.js**.

---

## Architecture

```mermaid
flowchart LR
    U["Product Manager"] --> UI["Light-Theme SaaS UI (HTML/CSS/JS + Chart.js)"]
    UI --> API["Flask REST API (app.py)"]
    API --> DB[("SQLite Database")]
    API --> GROQ["Groq API (llama-3.3-70b-versatile)"]
    API --> HS["Hindsight Cloud (Retain · Recall · Reflect)"]
    HS -->|"Historical issues & decisions"| GROQ
    GROQ -->|"Structured sentiment, themes & answers"| UI
    HS -->|"Persistent memory audit & evaluations"| UI
```

---

## Key Features (7 Dedicated Sections)

1. **Overview Dashboard** — 8 KPI cards, 7 interactive Chart.js visualizations (sentiment distribution, volume over time, feedback by category, severity distribution, top recurring complaints, positive vs negative trends, before-and-after improvement progress), recent feedback table, emerging trends, decisions, memory activity, and recommended actions.
2. **Feedback Inbox** — Add feedback manually, bulk upload CSV batches (with phase tagging: `baseline`, `post_fix`, `general`), search, filter (sentiment, category, severity, date), sort, inspect AI reasoning details modal, re-analyze, and delete with confirmation.
3. **AI Insights** — Groq-powered executive summary, sentiment breakdown, explainable key themes (*why* identified + supporting feedback IDs), emerging risks, and prioritized product recommendations.
4. **Trend Analysis** — Daily/Weekly/Monthly trends, satisfaction %, category-wise volume lines, **Recurring Issue Detection** table, newly emerging spikes, and **Before-and-After Improvement Comparison**.
5. **AI Assistant** — Evidence-grounded Q&A combining SQLite feedback, recorded decisions, and recalled Hindsight memories with citations and suggested PM prompts.
6. **Product Decisions** — Full CRUD decision register linked to Hindsight memory, status workflow (`Proposed`, `In progress`, `Implemented`, `Evaluated`), and one-click **Evaluate Impact**.
7. **Memory & Intelligence** — Dedicated Hindsight Cloud dashboard showing live status, Retain/Recall/Reflect counts, interactive console, 3-step hackathon demo scenario, before-and-after comparison chart, and full memory audit log.

---

## Technology Stack

- **Frontend:** HTML5, CSS3, Vanilla JavaScript, Chart.js 4
- **Backend:** Python, Flask, Flask-SQLAlchemy, Gunicorn, REST APIs
- **AI Engine:** Groq API (`groq` SDK, default `llama-3.3-70b-versatile`)
- **Persistent AI Memory:** Hindsight Cloud (`hindsight-client` SDK — `retain`, `recall`, `reflect`)
- **Database:** SQLite (configurable path for Render persistent disks)
- **Deployment:** Render (`render.yaml` + `Procfile`)

> **Honest Fallback Policy:** If `GROQ_API_KEY` or `HINDSIGHT_API_KEY` is not set, FeedbackIQ clearly displays a warning banner and labels fallback operations as `local_fallback` or `local_only`. It never fabricates live AI or Hindsight Cloud responses.

---

## How Hindsight Cloud Is Used (`Retain · Recall · Reflect`)

- **Retain** — Stores critical/high negative customer complaints, recurring issues, CSV batch summaries, product decisions, and evaluation outcomes inside your Hindsight Cloud bank (`HINDSIGHT_BANK_ID`).
- **Recall** — Automatically retrieves relevant historical complaints and prior product decisions when new feedback is analyzed, when Batch 2 is compared, and when the AI Assistant answers questions.
- **Reflect** — Synthesizes before-and-after history to answer whether a product decision reduced complaints, improved customer satisfaction, or requires further action.

---

## Hackathon Demo Workflow (3-Step Scenario)

Click **Load Demo Workspace** in the sidebar (or run each step individually in **Memory & Intelligence**):

1. **Step 1 — Batch 1 & Retain:** Loads 16 clearly-labeled demo records containing recurring checkout payment failures (Visa/UPI/504 timeouts/duplicate charges) plus login, performance, delivery, billing, support, feature requests, and positive feedback. Retains the recurring payment issue in Hindsight.
2. **Step 2 — Record Decision:** Logs `DEC-001` (*Checkout Payment Failures* — idempotency keys + gateway failover retries) and retains it in Hindsight.
3. **Step 3 — Batch 2, Recall & Reflect:** Imports 12 post-fix demo records, recalls the prior payment failures & decision, compares negative counts and sentiment shift, reflects on impact, and displays the before-and-after graph and recommendation.

Sample CSV files are also included in `sample_data/`:
- `sample_data/batch1_initial_feedback.csv`
- `sample_data/batch2_post_fix_feedback.csv`

---

## Local Setup & Installation

```bash
# 1. Clone the repository
git clone https://github.com/lavanyamahesh675-collab/FeedbackIQ.git
cd FeedbackIQ

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment variables
cp .env.example .env
# Edit .env and add your real GROQ_API_KEY and HINDSIGHT_API_KEY

# 4. Run the application
python app.py
```

Open `http://localhost:5000`.

### Run Automated Tests

```bash
pytest -v
```

---

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `FLASK_ENV` | `development` or `production` | `production` |
| `SECRET_KEY` | Flask session secret | Auto-generated if omitted |
| `SQLITE_PATH` | Path to SQLite database file | `feedbackiq.db` |
| `GROQ_API_KEY` | Groq Cloud API key | *(required for live AI)* |
| `GROQ_MODEL` | Groq chat model ID | `llama-3.3-70b-versatile` |
| `HINDSIGHT_API_KEY` | Hindsight Cloud API key | *(required for live memory)* |
| `HINDSIGHT_BASE_URL` | Hindsight Cloud API URL | `https://api.hindsight.vectorize.io` |
| `HINDSIGHT_BANK_ID` | Hindsight memory bank ID | `feedbackiq-product-memory` |

---

## REST API Overview

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Health check (DB + service config status) |
| `GET` | `/api/status` | Live Groq & Hindsight config status + counts |
| `GET` | `/api/dashboard/overview` | All KPIs, 7 chart datasets, recent lists |
| `GET` | `/api/trends` | Daily/weekly/monthly trends & recurring issues |
| `GET` | `/api/comparison` | Before-and-after batch comparison for a category |
| `GET/POST` | `/api/feedback` | List/filter feedback or add & analyze new entry |
| `GET/DELETE` | `/api/feedback/<id>` | Inspect detail or delete record |
| `POST` | `/api/feedback/<id>/analyze` | Re-run AI analysis on one item |
| `POST` | `/api/feedback/upload-csv` | Bulk upload & analyze CSV batch |
| `GET` | `/api/insights` | Fetch latest AI insight snapshot |
| `POST` | `/api/insights/generate` | Generate fresh insights via Groq |
| `POST` | `/api/assistant/ask` | Data-grounded AI Assistant Q&A with Recall |
| `GET/POST` | `/api/decisions` | List or record product decisions (Retains in Hindsight) |
| `PATCH/DELETE` | `/api/decisions/<id>` | Update status or delete decision |
| `POST` | `/api/decisions/<id>/evaluate` | Run before/after comparison & Hindsight Reflect |
| `GET` | `/api/memory/overview` | Memory dashboard KPIs, comparison, and audit log |
| `POST` | `/api/memory/retain` | Direct Hindsight Retain |
| `POST` | `/api/memory/recall` | Direct Hindsight Recall |
| `POST` | `/api/memory/reflect` | Direct Hindsight Reflect |
| `POST` | `/api/demo/load-full` | Load full 3-step clearly-labeled demo workspace |
| `POST` | `/api/demo/reset` | Remove demo records (preserves real data) |

---

## Render Deployment

1. Push this repository to GitHub under `lavanyamahesh675-collab/FeedbackIQ`.
2. In **Render Dashboard**, click **New → Blueprint** (or **New → Web Service**) and connect the repository.
3. Render automatically reads `render.yaml`:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120 "app:app"`
   - **Health Check:** `/api/health`
4. Add secret environment variables in the Render dashboard: `GROQ_API_KEY` and `HINDSIGHT_API_KEY`.
5. **SQLite Persistence Note:** Render Free tier uses an ephemeral filesystem across deploys/restarts. For persistent SQLite storage across deploys, upgrade to a paid plan, attach a Render Disk at `/var/data` (commented template is included in `render.yaml`), and set `SQLITE_PATH=/var/data/feedbackiq.db`. Hindsight Cloud memories remain persistent independently of the local disk.

---

## Security Practices

- Zero hardcoded API keys or credentials.
- `.env` is excluded via `.gitignore`; only placeholder-filled `.env.example` is committed.
- CSV upload validates file extension, encoding, required headers, and row size limits (`MAX_CONTENT_LENGTH_MB`).
- Safe HTML escaping in the Vanilla JS frontend and HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).

## Future Improvements

- Multi-product workspace switcher & user authentication (RBAC).
- Scheduled Slack/email digests of emerging negative trends.
- Direct webhook connectors for Intercom, Zendesk, and App Store reviews.
- Automated weekly Hindsight Reflect briefs.
