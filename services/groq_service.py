"""Real Groq API integration for FeedbackIQ with honest fallback labeling.

Uses the official `groq` Python SDK when GROQ_API_KEY is configured.
If GROQ_API_KEY is missing or an API error/rate limit occurs, returns a clearly
labeled 'local_fallback' result so the app remains usable without ever claiming
a fallback result came from Groq.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from config import Config

logger = logging.getLogger(__name__)

VALID_CATEGORIES = [
    "Payments & Checkout",
    "Performance & Speed",
    "Authentication & Login",
    "Customer Support",
    "Delivery & Fulfillment",
    "Subscription & Billing",
    "Feature Requests",
    "User Experience",
    "General",
]

VALID_SEVERITIES = ["Critical", "High", "Medium", "Low"]
VALID_SENTIMENTS = ["Positive", "Negative", "Neutral"]


def _extract_json(raw: str) -> dict[str, Any]:
    """Safely extract JSON object from model output."""
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(0))
                return data if isinstance(data, dict) else {}
            except json.JSONDecodeError:
                return {}
    return {}


class GroqService:
    """Wrapper around Groq Chat Completions API."""

    def __init__(self) -> None:
        self.api_key = Config.GROQ_API_KEY
        self.model = Config.GROQ_MODEL
        self._client = None
        if self.api_key:
            try:
                from groq import Groq  # type: ignore

                self._client = Groq(api_key=self.api_key)
            except Exception as exc:
                logger.warning("Failed to initialize Groq SDK client: %s", exc)
                self._client = None

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self._client is not None)

    def get_status(self) -> dict[str, Any]:
        return {
            "configured": self.is_configured,
            "model": self.model,
            "mode": "live_groq" if self.is_configured else "not_configured",
            "message": (
                f"Groq API configured with model '{self.model}'."
                if self.is_configured
                else "GROQ_API_KEY is not configured. Analyses use transparent local rule-based fallback and are clearly labeled."
            ),
        }

    # ------------------------------------------------------------------
    # Single Feedback Analysis
    # ------------------------------------------------------------------
    def analyze_feedback(self, text: str, historical_context: str = "") -> dict[str, Any]:
        cleaned = (text or "").strip()
        if not cleaned:
            return self._local_analyze("No feedback text provided.", error="Empty feedback text")

        if not self.is_configured:
            return self._local_analyze(cleaned, error="GROQ_API_KEY not configured")

        system_prompt = (
            "You are FeedbackIQ, an expert product feedback intelligence analyst. "
            "Analyze the customer feedback and return ONLY valid JSON with these exact keys:\n"
            '{"sentiment": "Positive|Negative|Neutral", '
            '"sentiment_score": float between -1.0 and 1.0, '
            f'"category": one of {VALID_CATEGORIES}, '
            '"issue_theme": concise 2-5 word theme name, '
            '"severity": "Critical|High|Medium|Low", '
            '"emotion": one word such as Frustrated, Angry, Disappointed, Confused, Neutral, Satisfied, Delighted, '
            '"keywords": array of 3-5 lowercase keywords, '
            '"ai_summary": 1 concise sentence summary, '
            '"ai_reasoning": 1-2 sentences explaining why this sentiment, category, and severity were chosen, '
            '"recommendation": 1 actionable product recommendation}. '
            "Never invent metrics or facts not present in the feedback."
        )
        user_prompt = f"Customer feedback:\n\"\"\"{cleaned}\"\"\""
        if historical_context:
            user_prompt += f"\n\nHistorical memory context:\n{historical_context[:1500]}"

        try:
            completion = self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.15,
                max_tokens=500,
                response_format={"type": "json_object"},
            )
            content = completion.choices[0].message.content or "{}"
            parsed = _extract_json(content)
            return self._normalize_analysis(parsed, engine="groq", model=self.model, text=cleaned)
        except Exception as exc:
            err = str(exc)
            logger.warning("Groq feedback analysis failed: %s", err)
            return self._local_analyze(cleaned, error=f"Groq API error: {err}")

    def _normalize_analysis(self, data: dict[str, Any], *, engine: str, model: str, text: str) -> dict[str, Any]:
        sentiment = str(data.get("sentiment", "Neutral")).title()
        if sentiment not in VALID_SENTIMENTS:
            sentiment = "Neutral"

        try:
            score = float(data.get("sentiment_score", 0.0))
        except (TypeError, ValueError):
            score = 0.0
        score = max(-1.0, min(1.0, round(score, 2)))

        category = str(data.get("category", "General")).strip()
        if category not in VALID_CATEGORIES:
            category = self._guess_category(text)

        severity = str(data.get("severity", "Medium")).title()
        if severity not in VALID_SEVERITIES:
            severity = "Low" if sentiment == "Positive" else "Medium"

        keywords = data.get("keywords", [])
        if not isinstance(keywords, list):
            keywords = []
        keywords = [str(k).strip().lower() for k in keywords if str(k).strip()][:6]

        return {
            "sentiment": sentiment,
            "sentiment_score": score,
            "category": category,
            "issue_theme": str(data.get("issue_theme") or category).strip()[:140],
            "severity": severity,
            "emotion": str(data.get("emotion") or "Neutral").strip().title()[:40],
            "keywords": keywords,
            "ai_summary": str(data.get("ai_summary") or text[:180]).strip(),
            "ai_reasoning": str(data.get("ai_reasoning") or "Classified from customer feedback content.").strip(),
            "recommendation": str(data.get("recommendation") or "Review feedback with the owning product squad.").strip(),
            "engine": engine,
            "model": model,
            "error": "",
        }

    # ------------------------------------------------------------------
    # Portfolio AI Insights Synthesis
    # ------------------------------------------------------------------
    def generate_insights(self, stats_payload: dict[str, Any], sample_feedbacks: list[dict[str, Any]]) -> dict[str, Any]:
        if not sample_feedbacks:
            return {
                "engine": "local_fallback",
                "model": "none",
                "executive_summary": "No customer feedback is available yet. Add feedback, upload a CSV, or load the demo workspace to generate insights.",
                "themes": [],
                "recommendations": [],
                "emerging_risks": [],
                "error": "No feedback data available",
            }

        if not self.is_configured:
            return self._local_insights(stats_payload, sample_feedbacks, error="GROQ_API_KEY not configured")

        compact_rows = [
            f"[{f['code']}] ({f['sentiment']}, {f['severity']}, {f['category']}): {f['text'][:220]}"
            for f in sample_feedbacks[:35]
        ]
        prompt = (
            "You are FeedbackIQ, a senior product intelligence AI. "
            "Based ONLY on the verified SQLite statistics and feedback examples below, return valid JSON with keys:\n"
            '{"executive_summary": "2-3 sentence summary using only provided numbers", '
            '"themes": [{"theme": str, "sentiment": str, "priority": "Critical|High|Medium|Low", "why": str, "example_codes": [str]}], '
            '"recommendations": [{"title": str, "category": str, "priority": "Critical|High|Medium|Low", "rationale": str, "action": str}], '
            '"emerging_risks": [str]}. '
            "Do NOT invent numbers.\n\n"
            f"VERIFIED STATS:\n{json.dumps(stats_payload)}\n\n"
            "FEEDBACK SAMPLES:\n" + "\n".join(compact_rows)
        )
        try:
            completion = self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "Return concise, evidence-grounded product intelligence strictly as JSON."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
                max_tokens=1100,
                response_format={"type": "json_object"},
            )
            parsed = _extract_json(completion.choices[0].message.content or "{}")
            return {
                "engine": "groq",
                "model": self.model,
                "executive_summary": str(parsed.get("executive_summary") or "").strip(),
                "themes": parsed.get("themes", []) if isinstance(parsed.get("themes"), list) else [],
                "recommendations": parsed.get("recommendations", []) if isinstance(parsed.get("recommendations"), list) else [],
                "emerging_risks": parsed.get("emerging_risks", []) if isinstance(parsed.get("emerging_risks"), list) else [],
                "error": "",
            }
        except Exception as exc:
            err = str(exc)
            logger.warning("Groq insights synthesis failed: %s", err)
            return self._local_insights(stats_payload, sample_feedbacks, error=f"Groq API error: {err}")

    # ------------------------------------------------------------------
    # AI Assistant Q&A
    # ------------------------------------------------------------------
    def answer_question(
        self,
        *,
        question: str,
        stats_context: dict[str, Any],
        matching_feedback: list[dict[str, Any]],
        decisions_context: list[dict[str, Any]],
        hindsight_memories: list[dict[str, Any]],
        comparison_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if not self.is_configured:
            return self._local_assistant_answer(
                question=question,
                stats_context=stats_context,
                matching_feedback=matching_feedback,
                decisions_context=decisions_context,
                hindsight_memories=hindsight_memories,
                comparison_context=comparison_context,
                error="GROQ_API_KEY not configured",
            )

        evidence = {
            "kpi_stats": stats_context,
            "decisions": decisions_context[:8],
            "before_after_comparison": comparison_context or {},
            "hindsight_recalled_memories": hindsight_memories[:8],
            "relevant_feedback": [
                {
                    "code": f["code"],
                    "date": (f.get("feedback_date") or "")[:10],
                    "sentiment": f["sentiment"],
                    "severity": f["severity"],
                    "category": f["category"],
                    "batch_phase": f.get("batch_phase", "general"),
                    "text": f["text"][:260],
                }
                for f in matching_feedback[:14]
            ],
        }

        system_prompt = (
            "You are FeedbackIQ's Product Intelligence Assistant. Answer the product manager's question "
            "clearly, honestly, and concisely using ONLY the supplied verified data, recorded decisions, "
            "and Hindsight memories. Cite specific feedback codes (e.g., FB-001) or decision codes (e.g., DEC-001) "
            "when relevant. NEVER invent statistics. If data is insufficient, say so clearly. "
            "Structure your reply with: Direct Answer, Supporting Evidence, and Recommended Next Steps."
        )
        try:
            completion = self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Question: {question}\n\nVerified Context:\n{json.dumps(evidence)}"},
                ],
                temperature=0.25,
                max_tokens=850,
            )
            answer = (completion.choices[0].message.content or "").strip()
            return {
                "answer": answer,
                "engine": "groq",
                "model": self.model,
                "evidence_codes": [f["code"] for f in matching_feedback[:6]],
                "error": "",
            }
        except Exception as exc:
            err = str(exc)
            logger.warning("Groq assistant failed: %s", err)
            return self._local_assistant_answer(
                question=question,
                stats_context=stats_context,
                matching_feedback=matching_feedback,
                decisions_context=decisions_context,
                hindsight_memories=hindsight_memories,
                comparison_context=comparison_context,
                error=f"Groq API error: {err}",
            )

    # ------------------------------------------------------------------
    # Transparent local rule-based fallback (honestly labeled!)
    # ------------------------------------------------------------------
    def _guess_category(self, text: str) -> str:
        t = text.lower()
        rules = [
            ("Payments & Checkout", ["payment", "checkout", "card", "stripe", "upi", "transaction", "declined", "refund", "failed charge", "pay "]),
            ("Authentication & Login", ["login", "log in", "sign in", "password", "otp", "2fa", "locked out", "auth", "logout", "session"]),
            ("Performance & Speed", ["slow", "lag", "freeze", "crash", "loading", "timeout", "latency", "performance", "hang", "buffering"]),
            ("Delivery & Fulfillment", ["delivery", "shipping", "late", "delayed", "package", "order arrived", "tracking", "courier"]),
            ("Subscription & Billing", ["subscription", "invoice", "billing", "charged twice", "renewal", "cancel plan", "pricing", "plan"]),
            ("Customer Support", ["support", "ticket", "agent", "chat", "response time", "customer service", "unhelpful", "no reply"]),
            ("Feature Requests", ["feature", "would love", "please add", "wish", "dark mode", "export", "request", "integration", "roadmap"]),
            ("User Experience", ["ui", "ux", "interface", "design", "confusing", "navigation", "clean", "easy to use", "intuitive", "love the app"]),
        ]
        for cat, kws in rules:
            if any(k in t for k in kws):
                return cat
        return "General"

    def _local_analyze(self, text: str, error: str = "") -> dict[str, Any]:
        t = text.lower()
        neg_words = [
            "fail", "failed", "failure", "error", "broken", "crash", "slow", "delay", "delayed",
            "late", "terrible", "awful", "worst", "bad", "poor", "charged twice", "timeout",
            "declined", "stuck", "cannot", "can't", "unable", "locked", "unhelpful", "disappointed",
            "frustrated", "angry", "bug", "issue", "problem", "missing", "freeze",
        ]
        pos_words = [
            "love", "great", "awesome", "amazing", "fast", "smooth", "helpful", "excellent",
            "resolved", "fixed", "improved", "seamless", "easy", "intuitive", "reliable",
            "happy", "satisfied", "thank", "wonderful", "perfect", "much better",
        ]
        neg_hits = sum(1 for w in neg_words if w in t)
        pos_hits = sum(1 for w in pos_words if w in t)

        if pos_hits > neg_hits:
            sentiment = "Positive"
            score = min(0.95, 0.45 + 0.12 * pos_hits)
            emotion = "Delighted" if pos_hits >= 2 else "Satisfied"
            severity = "Low"
        elif neg_hits > pos_hits:
            sentiment = "Negative"
            score = max(-0.95, -0.45 - 0.12 * neg_hits)
            if any(w in t for w in ["charged twice", "payment fail", "failed", "crash", "locked out", "cannot login", "timeout", "declined"]):
                severity = "Critical"
                emotion = "Angry" if any(w in t for w in ["worst", "terrible", "twice", "awful"]) else "Frustrated"
            elif any(w in t for w in ["slow", "delay", "delayed", "poor", "unhelpful", "error", "broken"]):
                severity = "High"
                emotion = "Frustrated"
            else:
                severity = "Medium"
                emotion = "Disappointed"
        else:
            sentiment = "Neutral"
            score = 0.05 if "would love" in t or "feature" in t else 0.0
            emotion = "Hopeful" if "would love" in t or "please add" in t else "Neutral"
            severity = "Low"

        category = self._guess_category(text)
        theme_map = {
            "Payments & Checkout": "Checkout Payment Failures" if sentiment == "Negative" else "Smooth Checkout Experience",
            "Authentication & Login": "Login & OTP Issues" if sentiment == "Negative" else "Reliable Login Flow",
            "Performance & Speed": "Slow Application Performance" if sentiment == "Negative" else "Fast App Performance",
            "Delivery & Fulfillment": "Delivery Delays" if sentiment == "Negative" else "On-Time Delivery",
            "Subscription & Billing": "Billing & Renewal Issues" if sentiment == "Negative" else "Clear Billing Experience",
            "Customer Support": "Slow Customer Support" if sentiment == "Negative" else "Helpful Customer Support",
            "Feature Requests": "Customer Feature Request",
            "User Experience": "Usability Friction" if sentiment == "Negative" else "Positive UX Feedback",
            "General": "General Customer Feedback",
        }
        rec_map = {
            "Payments & Checkout": "Audit payment gateway retry logic, idempotency keys, and checkout error messaging." if sentiment == "Negative" else "Maintain current checkout reliability and monitor gateway success rates.",
            "Authentication & Login": "Investigate OTP delivery latency, session expiry, and add clear recovery links." if sentiment == "Negative" else "Keep login streamlined and monitor auth success telemetry.",
            "Performance & Speed": "Profile slow API endpoints, add caching, and optimize frontend asset payloads." if sentiment == "Negative" else "Continue performance budget tracking on core workflows.",
            "Delivery & Fulfillment": "Coordinate with logistics partners on SLA alerts and proactive delay notifications." if sentiment == "Negative" else "Preserve fulfillment SLAs and highlight fast delivery in onboarding.",
            "Subscription & Billing": "Add duplicate-charge safeguards, clearer renewal reminders, and self-serve invoices." if sentiment == "Negative" else "Keep transparent billing reminders active.",
            "Customer Support": "Reduce first-response SLA with automated triage and priority routing for critical issues." if sentiment == "Negative" else "Share positive support patterns in team playbooks.",
            "Feature Requests": "Log request in product backlog, estimate demand volume, and evaluate roadmap fit.",
            "User Experience": "Run targeted usability review on reported screen and simplify confusing steps." if sentiment == "Negative" else "Reinforce this UX pattern across adjacent product flows.",
            "General": "Monitor incoming feedback for emerging patterns.",
        }

        stop = {"the", "and", "was", "for", "with", "that", "this", "have", "from", "very", "my", "are", "but", "not", "you", "your", "when", "after", "has"}
        tokens = [w for w in re.findall(r"[a-z]{4,}", t) if w not in stop]
        keywords = list(dict.fromkeys(tokens))[:5]

        return {
            "sentiment": sentiment,
            "sentiment_score": round(score, 2),
            "category": category,
            "issue_theme": theme_map.get(category, category),
            "severity": severity,
            "emotion": emotion,
            "keywords": keywords,
            "ai_summary": text[:160].strip() + ("..." if len(text) > 160 else ""),
            "ai_reasoning": (
                f"Local rule-based analysis (fallback — Groq unavailable: {error or 'no key'}). "
                f"Detected {neg_hits} negative and {pos_hits} positive indicator(s); mapped to '{category}' with {severity} severity."
            ),
            "recommendation": rec_map.get(category, "Review feedback with the owning team."),
            "engine": "local_fallback",
            "model": "rule-based-fallback",
            "error": error,
        }

    def _local_insights(self, stats_payload: dict[str, Any], sample_feedbacks: list[dict[str, Any]], error: str = "") -> dict[str, Any]:
        total = stats_payload.get("total_feedback", len(sample_feedbacks))
        neg_pct = stats_payload.get("negative_pct", 0)
        pos_pct = stats_payload.get("positive_pct", 0)
        critical = stats_payload.get("critical_issues", 0)
        top_cats = stats_payload.get("top_categories", [])

        themes = []
        recommendations = []
        by_cat: dict[str, list[dict[str, Any]]] = {}
        for f in sample_feedbacks:
            by_cat.setdefault(f["category"], []).append(f)

        for cat, items in sorted(by_cat.items(), key=lambda kv: len(kv[1]), reverse=True)[:5]:
            neg_items = [i for i in items if i["sentiment"] == "Negative"]
            crit_items = [i for i in items if i["severity"] == "Critical"]
            priority = "Critical" if crit_items else ("High" if len(neg_items) >= 2 else ("Medium" if neg_items else "Low"))
            dominant = "Negative" if len(neg_items) > len(items) / 2 else ("Positive" if sum(1 for i in items if i["sentiment"] == "Positive") > len(items) / 2 else "Mixed")
            themes.append(
                {
                    "theme": items[0].get("issue_theme") or cat,
                    "category": cat,
                    "sentiment": dominant,
                    "priority": priority,
                    "count": len(items),
                    "why": f"{len(neg_items)} negative and {len(crit_items)} critical record(s) out of {len(items)} total in '{cat}'.",
                    "example_codes": [i["code"] for i in items[:3]],
                }
            )
            if neg_items:
                recommendations.append(
                    {
                        "title": f"Resolve recurring friction in {cat}",
                        "category": cat,
                        "priority": priority,
                        "rationale": f"Driven by {len(neg_items)} negative customer report(s) ({len(crit_items)} critical).",
                        "action": neg_items[0].get("recommendation") or f"Prioritize engineering review for {cat}.",
                    }
                )

        top_cat_name = top_cats[0]["category"] if top_cats else "General"
        summary = (
            f"Across {total} feedback items, {neg_pct}% are negative and {pos_pct}% are positive, with {critical} critical issue(s) flagged. "
            f"'{top_cat_name}' accounts for the highest volume of customer opinions. "
            "Note: This summary was generated by the transparent local fallback because GROQ_API_KEY is not active."
        )
        emerging_risks = [
            f"{t['category']}: {t['count']} item(s) flagged at {t['priority']} priority."
            for t in themes
            if t["priority"] in ("Critical", "High")
        ]
        return {
            "engine": "local_fallback",
            "model": "rule-based-fallback",
            "executive_summary": summary,
            "themes": themes,
            "recommendations": recommendations,
            "emerging_risks": emerging_risks,
            "error": error,
        }

    def _local_assistant_answer(
        self,
        *,
        question: str,
        stats_context: dict[str, Any],
        matching_feedback: list[dict[str, Any]],
        decisions_context: list[dict[str, Any]],
        hindsight_memories: list[dict[str, Any]],
        comparison_context: dict[str, Any] | None = None,
        error: str = "",
    ) -> dict[str, Any]:
        total = stats_context.get("total_feedback", 0)
        if total == 0:
            return {
                "answer": "There is insufficient feedback data yet to answer this question. Add feedback, upload a CSV, or click 'Load Demo Workspace' to analyze realistic customer batches.",
                "engine": "local_fallback",
                "model": "rule-based-fallback",
                "evidence_codes": [],
                "error": error,
            }

        q = question.lower()
        top_cats = stats_context.get("top_categories", [])
        top_issues = stats_context.get("recurring_issues", [])
        lines = [
            f"**Mode Notice:** Generated using local data-grounded fallback ({error or 'GROQ_API_KEY not configured'}). All figures below come strictly from SQLite.",
            "",
        ]

        if ("before" in q or "after" in q or "improve" in q or "work" in q or "compare" in q or "payment" in q) and comparison_context and comparison_context.get("has_comparison"):
            c = comparison_context
            lines.append("### Direct Answer")
            lines.append(
                f"For **{c['category']}**, negative complaints changed from **{c['before_count']}** (baseline) to **{c['after_count']}** (post-fix), "
                f"a change of **{c['delta_pct']}%**. Average sentiment moved from **{c['before_avg_sentiment']}** to **{c['after_avg_sentiment']}** ({c['outcome']})."
            )
        else:
            top_list = ", ".join(f"{i['theme']} ({i['count']} reports)" for i in top_issues[:3]) or "no recurring issues yet"
            lines.append("### Direct Answer")
            lines.append(
                f"Out of **{total}** feedback items, **{stats_context.get('negative_pct', 0)}%** are negative, **{stats_context.get('positive_pct', 0)}%** are positive, "
                f"and **{stats_context.get('neutral_pct', 0)}%** are neutral (**{stats_context.get('critical_issues', 0)}** critical). "
                f"Top recurring themes: {top_list}."
            )

        lines.append("")
        lines.append("### Supporting Evidence")
        if matching_feedback:
            for item in matching_feedback[:4]:
                lines.append(f"- **[{item['code']}]** ({item['sentiment']}, {item['severity']}, {item['category']}): {item['text'][:140]}")
        else:
            lines.append("- No direct keyword matches found; summary reflects the overall workspace dataset.")

        if decisions_context:
            lines.append("")
            lines.append("### Recorded Product Decisions")
            for dec in decisions_context[:3]:
                lines.append(f"- **[{dec['code']}]** {dec['related_issue']} — *{dec['status']}* ({dec['evaluation_status']})")

        if hindsight_memories:
            lines.append("")
            lines.append("### Recalled Hindsight Memories")
            for m in hindsight_memories[:3]:
                lines.append(f"- [{m.get('type', 'memory')}] {m.get('text', '')[:160]}")

        lines.append("")
        lines.append("### Recommended Next Steps")
        if top_issues:
            lines.append(f"1. Prioritize **{top_issues[0]['theme']}** ({top_issues[0]['category']}) — {top_issues[0]['recommendation']}")
        if top_cats:
            lines.append(f"2. Monitor weekly sentiment trends in **{top_cats[0]['category']}** and link remediation decisions to Hindsight memory.")
        lines.append("3. Configure `GROQ_API_KEY` for deep natural-language synthesis and `HINDSIGHT_API_KEY` for live cloud memory recall.")

        return {
            "answer": "\n".join(lines),
            "engine": "local_fallback",
            "model": "rule-based-fallback",
            "evidence_codes": [f["code"] for f in matching_feedback[:6]],
            "error": error,
        }


_groq_singleton: GroqService | None = None


def get_groq_service() -> GroqService:
    global _groq_singleton
    if _groq_singleton is None:
        _groq_singleton = GroqService()
    return _groq_singleton
