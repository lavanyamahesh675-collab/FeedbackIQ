# Building FeedbackIQ: Closing the Loop Between Customer Feedback, Product Decisions, and Persistent AI Memory

> **Transform scattered customer opinions into intelligent product decisions.**

- **Live Interactive Prototype (24/7, no API keys required):** https://lavanyamahesh675-collab.github.io/FeedbackIQ/
- **GitHub Repository:** https://github.com/lavanyamahesh675-collab/FeedbackIQ

---

## Why Most Feedback Dashboards Fall Short

Most sentiment analysis tools treat every feedback batch as a **cold start**. They summarize what customers are saying *today*, generate a pie chart, and stop there. Weeks later, the same checkout errors or login failures reappear—and the team struggles to recall which engineering fix shipped, whether customer sentiment actually improved, or if residual edge cases remain.

**FeedbackIQ** was built to solve that exact gap by pairing real-time AI analysis (**Groq API**) with persistent AI memory (**Hindsight Cloud: Retain · Recall · Reflect**) inside a clean, light-theme SaaS workspace.

---

## What FeedbackIQ Does (7 Dedicated Sections)

1. **Overview Dashboard** — 8 KPI cards and 7 interactive Chart.js visualizations covering sentiment distribution, volume over time, category breakdown, severity distribution, top recurring complaints, positive vs. negative trends, and baseline vs. post-fix improvement progress.
2. **Feedback Inbox** — Add feedback manually, upload CSV batches tagged by phase (`baseline`, `post_fix`, `general`), search, filter by sentiment/category/severity/date, sort, inspect explainable AI detail modals, re-analyze, and delete with confirmation.
3. **AI Insights** — Executive summaries, sentiment breakdown bars, explainable themes (*why* an issue was identified + supporting feedback IDs), emerging risks, and prioritized product recommendations.
4. **Trend Analysis** — Daily, weekly, and monthly aggregations, satisfaction %, category-wise trend lines, **Recurring Issue Detection** across batches, newly emerging spikes, and before-and-after improvement comparisons.
5. **AI Assistant** — Evidence-grounded Q&A answering product manager questions using verified workspace data, recorded decisions, and recalled historical context—citing exact IDs (`FB-001`, `DEC-001`) rather than inventing numbers.
6. **Product Decisions** — Full decision register (`Proposed` → `In progress` → `Implemented` → `Evaluated`) with one-click **Evaluate Impact** to compare post-fix feedback against baseline history.
7. **Memory & Intelligence** — Dedicated audit dashboard and interactive test console for **Retain**, **Recall**, and **Reflect**, plus the guided 3-step hackathon scenario.

---

## The End-to-End Memory Workflow: Payment Failures Scenario

FeedbackIQ ships with a clearly-labeled 28-record sample dataset illustrating how persistent memory changes product decision-making:

1. **Step 1 — Import Batch 1 (Baseline) & Retain:** Loads 16 baseline records containing **5 negative `Payments & Checkout` complaints** (Visa declines, UPI stuck in pending, HTTP 504 timeouts, and duplicate charges) along with login/OTP, dashboard speed, delivery, billing, support, feature requests, and positive feedback. The recurring payment issue pattern is retained.
2. **Step 2 — Record Product Decision (`DEC-001`):** Logs the chosen engineering fix for *Checkout Payment Failures* (idempotency keys, gateway failover with exponential backoff retries, updated timeout thresholds, and clearer checkout error states) and retains it in memory.
3. **Step 3 — Import Batch 2 (Post-Fix), Recall & Reflect:** Imports 12 follow-up records, recalls the earlier payment issue and decision, and compares outcomes:
   - Negative `Payments & Checkout` reports dropped from **5 to 2** (**Improved**).
   - Remaining edge cases (such as an international Amex retry failure, ongoing mobile OTP delays, and dashboard load times) are surfaced for the next sprint.

---

## Architecture & Locked Tech Stack

```text
Product Manager
   │
   ▼
Light-Theme SaaS UI (HTML5 · CSS3 · Vanilla JS · Chart.js 4)
   │
   ▼
Python Flask REST API (app.py · Gunicorn)
   ├── SQLite Database (SQLAlchemy models: Product, FeedbackBatch,
   │                    Feedback, ProductDecision, DecisionEvaluation,
   │                    MemoryEvent, AIInsightSnapshot)
   ├── Groq API (groq SDK — llama-3.3-70b-versatile)
   └── Hindsight Cloud (hindsight-client 1.3.3 — retain, recall, reflect)
```

---

## Honest Fallback & Zero-Key Accessibility

- **Live Browser Edition (GitHub Pages):** Runs completely free 24/7 with zero API keys using `localStorage` persistence and transparent rule-based heuristics so judges can interact with every chart, filter, CSV upload, AI Assistant prompt, decision workflow, and local memory log immediately.
- **Full Flask Production Backend:** Connects directly to the real **Groq API** and **Hindsight Cloud** once `GROQ_API_KEY` and `HINDSIGHT_API_KEY` are supplied via environment variables (never hardcoded or committed). When keys are absent, responses explicitly label themselves `local_fallback` or `local_only`—never fabricating live cloud results.

---

## Verification & Quality Checks

- **Automated Backend QA (`pytest`):** 6/6 tests passing across health/status, feedback CRUD & validation, CSV upload validation, analytics, recurring issues, AI insights, AI Assistant, decision evaluation, and the 3-step demo workflow.
- **Static & DOM Checks:** `node --check` passes across all JS modules; zero missing DOM/chart IDs; zero hardcoded secrets.
- **Deployment Ready:** Includes `render.yaml`, `Procfile`, `vercel.json`, `.env.example`, `.gitignore`, and live GitHub Pages (`docs/`).

---

## Explore FeedbackIQ

- **Try the Live App:** https://lavanyamahesh675-collab.github.io/FeedbackIQ/
- **View the Source Code:** https://github.com/lavanyamahesh675-collab/FeedbackIQ
