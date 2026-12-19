"""FeedbackIQ — Flask backend and REST API.

Transform scattered customer opinions into intelligent product decisions
with Groq AI analysis and Hindsight Cloud persistent memory (Retain, Recall, Reflect).
"""

from __future__ import annotations

import csv
import io
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any

from flask import Flask, jsonify, render_template, request
from sqlalchemy import or_

from config import Config
from models import (
    AIInsightSnapshot,
    DecisionEvaluation,
    Feedback,
    FeedbackBatch,
    MemoryEvent,
    Product,
    ProductDecision,
    db,
)
from services.analytics_service import (
    compare_category_batches,
    compute_overview,
    compute_trends,
)
from services.demo_data import (
    get_batch1_records,
    get_batch2_records,
    get_demo_decision,
)
from services.groq_service import VALID_CATEGORIES, get_groq_service
from services.hindsight_service import get_hindsight_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def _parse_date(raw: str | None) -> datetime:
    if not raw:
        return datetime.now(timezone.utc)
    cleaned = str(raw).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(cleaned[:19], fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    try:
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return datetime.now(timezone.utc)


def _next_code(model_cls, prefix: str) -> str:
    last = model_cls.query.order_by(model_cls.id.desc()).first()
    seq = (last.id + 1) if last else 1
    while model_cls.query.filter_by(code=f"{prefix}-{seq:03d}").first() is not None:
        seq += 1
    return f"{prefix}-{seq:03d}"


def _get_or_create_default_product() -> Product:
    product = Product.query.order_by(Product.id.asc()).first()
    if not product:
        product = Product(
            name="FeedbackIQ Core App",
            description="Primary SaaS product monitored by FeedbackIQ.",
        )
        db.session.add(product)
        db.session.commit()
    return product


def _apply_analysis(fb: Feedback, result: dict[str, Any]) -> None:
    fb.sentiment = result["sentiment"]
    fb.sentiment_score = result["sentiment_score"]
    fb.category = result["category"]
    fb.issue_theme = result["issue_theme"]
    fb.severity = result["severity"]
    fb.emotion = result["emotion"]
    fb.keywords_json = json.dumps(result.get("keywords", []))
    fb.ai_summary = result["ai_summary"]
    fb.ai_reasoning = result["ai_reasoning"]
    fb.recommendation = result["recommendation"]
    fb.analysis_engine = result["engine"]
    fb.analysis_model = result.get("model", "")
    fb.analysis_error = result.get("error", "")
    fb.analysis_status = "analyzed"


def _create_and_analyze_feedback(
    *,
    product: Product,
    text: str,
    customer_name: str = "Anonymous",
    channel: str = "Web App",
    source_type: str = "manual",
    is_demo: bool = False,
    feedback_date: datetime | None = None,
    batch_id: int | None = None,
    use_ai: bool = True,
    historical_context: str = "",
) -> Feedback:
    fb = Feedback(
        code=_next_code(Feedback, "FB"),
        product_id=product.id,
        batch_id=batch_id,
        text=text.strip(),
        customer_name=(customer_name or "Anonymous").strip()[:120],
        channel=(channel or "Web App").strip()[:60],
        source_type=source_type,
        is_demo=is_demo,
        feedback_date=feedback_date or datetime.now(timezone.utc),
        analysis_status="pending",
    )
    db.session.add(fb)
    db.session.commit()

    if use_ai:
        groq = get_groq_service()
        analysis = groq.analyze_feedback(fb.text, historical_context=historical_context)
        _apply_analysis(fb, analysis)
        db.session.commit()

    return fb


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    db.init_app(app)

    with app.app_context():
        db.create_all()
        _get_or_create_default_product()

    # Security headers
    @app.after_request
    def _security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    # Error handlers (JSON for API routes)
    @app.errorhandler(404)
    def _not_found(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Endpoint or resource not found"}), 404
        return render_template("index.html"), 200

    @app.errorhandler(413)
    def _too_large(err):
        return jsonify({"error": "Uploaded file exceeds maximum allowed size."}), 413

    @app.errorhandler(500)
    def _server_error(err):
        logger.exception("Unhandled server error: %s", err)
        if request.path.startswith("/api/"):
            return jsonify({"error": "Internal server error occurred."}), 500
        return jsonify({"error": "Internal server error"}), 500

    # ------------------------------------------------------------------
    # Frontend route
    # ------------------------------------------------------------------
    @app.route("/")
    def index():
        return render_template("index.html")

    # ------------------------------------------------------------------
    # Health & Service Status
    # ------------------------------------------------------------------
    @app.route("/api/health")
    def health():
        try:
            fb_count = Feedback.query.count()
            db_ok = True
        except Exception as exc:
            logger.error("DB health check failed: %s", exc)
            fb_count = 0
            db_ok = False
        return jsonify(
            {
                "status": "ok" if db_ok else "degraded",
                "app": "FeedbackIQ",
                "database": "connected" if db_ok else "error",
                "feedback_count": fb_count,
                "services": {
                    "groq": get_groq_service().get_status(),
                    "hindsight": get_hindsight_service().get_status(),
                },
            }
        ), (200 if db_ok else 500)

    @app.route("/api/status")
    def status():
        groq_status = get_groq_service().get_status()
        hindsight_status = get_hindsight_service().get_status()
        return jsonify(
            {
                "groq": groq_status,
                "hindsight": hindsight_status,
                "categories": VALID_CATEGORIES,
                "counts": {
                    "feedback": Feedback.query.count(),
                    "demo_feedback": Feedback.query.filter_by(is_demo=True).count(),
                    "batches": FeedbackBatch.query.count(),
                    "decisions": ProductDecision.query.count(),
                    "memory_events": MemoryEvent.query.count(),
                },
            }
        )

    # ------------------------------------------------------------------
    # Overview & Trends Analytics
    # ------------------------------------------------------------------
    @app.route("/api/dashboard/overview")
    def dashboard_overview():
        data = compute_overview(
            category=request.args.get("category"),
            sentiment=request.args.get("sentiment"),
            date_from=request.args.get("date_from"),
            date_to=request.args.get("date_to"),
        )
        return jsonify(data)

    @app.route("/api/trends")
    def trends():
        granularity = request.args.get("granularity", "daily").lower()
        data = compute_trends(
            granularity=granularity,
            category=request.args.get("category"),
            date_from=request.args.get("date_from"),
            date_to=request.args.get("date_to"),
        )
        return jsonify(data)

    @app.route("/api/comparison")
    def comparison():
        category = request.args.get("category", "Payments & Checkout")
        return jsonify(compare_category_batches(category))

    # ------------------------------------------------------------------
    # Feedback Management & CSV Upload
    # ------------------------------------------------------------------
    @app.route("/api/batches")
    def list_batches():
        batches = FeedbackBatch.query.order_by(FeedbackBatch.created_at.desc()).all()
        return jsonify({"batches": [b.to_dict() for b in batches]})

    @app.route("/api/feedback", methods=["GET"])
    def list_feedback():
        query = Feedback.query

        search = (request.args.get("search") or "").strip()
        if search:
            like = f"%{search}%"
            query = query.filter(
                or_(
                    Feedback.text.ilike(like),
                    Feedback.code.ilike(like),
                    Feedback.customer_name.ilike(like),
                    Feedback.issue_theme.ilike(like),
                    Feedback.category.ilike(like),
                )
            )

        sentiment = request.args.get("sentiment")
        if sentiment and sentiment != "All":
            query = query.filter(Feedback.sentiment == sentiment)

        category = request.args.get("category")
        if category and category != "All":
            query = query.filter(Feedback.category == category)

        severity = request.args.get("severity")
        if severity and severity != "All":
            query = query.filter(Feedback.severity == severity)

        batch_id = request.args.get("batch_id")
        if batch_id and batch_id.isdigit():
            query = query.filter(Feedback.batch_id == int(batch_id))

        date_from = request.args.get("date_from")
        if date_from:
            query = query.filter(Feedback.feedback_date >= _parse_date(date_from))

        date_to = request.args.get("date_to")
        if date_to:
            end_dt = _parse_date(date_to)
            end_dt = end_dt.replace(hour=23, minute=59, second=59)
            query = query.filter(Feedback.feedback_date <= end_dt)

        sort_by = request.args.get("sort_by", "date")
        sort_dir = request.args.get("sort_dir", "desc").lower()
        sort_map = {
            "date": Feedback.feedback_date,
            "score": Feedback.sentiment_score,
            "severity": Feedback.severity,
            "sentiment": Feedback.sentiment,
            "category": Feedback.category,
            "code": Feedback.code,
        }
        col = sort_map.get(sort_by, Feedback.feedback_date)
        query = query.order_by(col.asc() if sort_dir == "asc" else col.desc())

        items = query.all()
        return jsonify({"feedback": [i.to_dict() for i in items], "total": len(items)})

    @app.route("/api/feedback/<int:fb_id>", methods=["GET"])
    def get_feedback_detail(fb_id: int):
        fb = db.session.get(Feedback, fb_id)
        if not fb:
            return jsonify({"error": "Feedback not found"}), 404
        return jsonify(fb.to_dict())

    @app.route("/api/feedback", methods=["POST"])
    def create_feedback():
        payload = request.get_json(silent=True) or {}
        text = str(payload.get("text") or "").strip()
        if len(text) < 5:
            return jsonify({"error": "Please enter at least 5 characters of customer feedback."}), 400
        if len(text) > 4000:
            return jsonify({"error": "Feedback text must be 4000 characters or fewer."}), 400

        product = _get_or_create_default_product()
        hindsight = get_hindsight_service()

        # Recall historical context when Hindsight is configured
        hist_context = ""
        recall_result = None
        if hindsight.is_configured:
            recall_result = hindsight.recall(
                query=f"Relevant historical complaints or decisions for: {text[:180]}",
                title="Pre-analysis Recall",
                category="feedback_analysis",
            )
            if recall_result.get("memories"):
                hist_context = "\n".join(m["text"] for m in recall_result["memories"][:4])

        fb = _create_and_analyze_feedback(
            product=product,
            text=text,
            customer_name=str(payload.get("customer_name") or "Anonymous"),
            channel=str(payload.get("channel") or "Web App"),
            source_type="manual",
            is_demo=bool(payload.get("is_demo", False)),
            feedback_date=_parse_date(payload.get("feedback_date")),
            use_ai=True,
            historical_context=hist_context,
        )

        # Retain critical/high negative feedback in Hindsight
        retain_result = None
        if fb.sentiment == "Negative" and fb.severity in ("Critical", "High"):
            retain_result = hindsight.retain(
                title=f"Issue {fb.code}: {fb.issue_theme}",
                category="customer_complaint",
                content=(
                    f"Customer complaint [{fb.code}] ({fb.feedback_date.strftime('%Y-%m-%d')}) | "
                    f"Category: {fb.category} | Severity: {fb.severity} | Emotion: {fb.emotion} | "
                    f"Summary: {fb.ai_summary} | Raw: {fb.text}"
                ),
                metadata={"code": fb.code, "category": fb.category, "severity": fb.severity},
            )
            fb.retained_in_hindsight = bool(retain_result.get("ok"))
            fb.hindsight_status = retain_result.get("status", "local_only")
            db.session.commit()

        return jsonify(
            {
                "feedback": fb.to_dict(),
                "hindsight_recall": recall_result,
                "hindsight_retain": retain_result,
            }
        ), 201

    @app.route("/api/feedback/<int:fb_id>/analyze", methods=["POST"])
    def reanalyze_feedback(fb_id: int):
        fb = db.session.get(Feedback, fb_id)
        if not fb:
            return jsonify({"error": "Feedback not found"}), 404
        analysis = get_groq_service().analyze_feedback(fb.text)
        _apply_analysis(fb, analysis)
        db.session.commit()
        return jsonify({"feedback": fb.to_dict()})

    @app.route("/api/feedback/<int:fb_id>", methods=["DELETE"])
    def delete_feedback(fb_id: int):
        fb = db.session.get(Feedback, fb_id)
        if not fb:
            return jsonify({"error": "Feedback not found"}), 404
        db.session.delete(fb)
        db.session.commit()
        return jsonify({"deleted": True, "id": fb_id})

    @app.route("/api/feedback/upload-csv", methods=["POST"])
    def upload_csv():
        if "file" not in request.files:
            return jsonify({"error": "No CSV file uploaded."}), 400
        file = request.files["file"]
        filename = (file.filename or "").strip()
        if not filename.lower().endswith(".csv"):
            return jsonify({"error": "Invalid file type. Please upload a .csv file."}), 400

        try:
            raw_bytes = file.read()
            decoded = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                decoded = raw_bytes.decode("latin-1")
            except Exception:
                return jsonify({"error": "Could not decode CSV file. Please save it as UTF-8."}), 400

        reader = csv.DictReader(io.StringIO(decoded))
        if not reader.fieldnames:
            return jsonify({"error": "CSV file appears empty or missing a header row."}), 400

        # Flexible column detection
        lower_map = {h.strip().lower(): h for h in reader.fieldnames if h}
        text_col = next(
            (lower_map[c] for c in ("feedback", "text", "comment", "review", "message", "customer_feedback", "description") if c in lower_map),
            None,
        )
        if not text_col:
            return jsonify(
                {
                    "error": "CSV must contain a feedback text column (e.g. 'feedback', 'text', 'comment', or 'review').",
                    "found_columns": list(reader.fieldnames),
                }
            ), 400

        name_col = next((lower_map[c] for c in ("customer_name", "customer", "user", "name", "author") if c in lower_map), None)
        channel_col = next((lower_map[c] for c in ("channel", "source", "platform") if c in lower_map), None)
        date_col = next((lower_map[c] for c in ("date", "feedback_date", "created_at", "timestamp") if c in lower_map), None)

        batch_name = (request.form.get("batch_name") or filename.rsplit(".", 1)[0]).strip()[:160]
        phase = (request.form.get("phase") or "general").strip()
        if phase not in ("baseline", "post_fix", "general"):
            phase = "general"

        product = _get_or_create_default_product()
        batch = FeedbackBatch(
            product_id=product.id,
            name=batch_name,
            source="csv",
            phase=phase,
            is_demo=False,
            description=f"Uploaded via CSV ({filename})",
        )
        db.session.add(batch)
        db.session.commit()

        rows_to_insert = []
        skipped = 0
        for row in reader:
            txt = str(row.get(text_col) or "").strip()
            if len(txt) < 4:
                skipped += 1
                continue
            rows_to_insert.append(
                {
                    "text": txt[:4000],
                    "customer_name": str(row.get(name_col) or "CSV Import").strip()[:120] if name_col else "CSV Import",
                    "channel": str(row.get(channel_col) or "CSV Upload").strip()[:60] if channel_col else "CSV Upload",
                    "feedback_date": _parse_date(row.get(date_col)) if date_col else datetime.now(timezone.utc),
                }
            )
            if len(rows_to_insert) >= 100:
                break

        if not rows_to_insert:
            db.session.delete(batch)
            db.session.commit()
            return jsonify({"error": "No valid feedback rows were found in the CSV file."}), 400

        groq = get_groq_service()
        created = []
        # Prevent excessive latency on large CSVs when calling live Groq
        live_ai_limit = 25 if groq.is_configured else 100
        for idx, r in enumerate(rows_to_insert):
            fb = _create_and_analyze_feedback(
                product=product,
                text=r["text"],
                customer_name=r["customer_name"],
                channel=r["channel"],
                source_type="csv",
                is_demo=False,
                feedback_date=r["feedback_date"],
                batch_id=batch.id,
                use_ai=(idx < live_ai_limit),
            )
            if idx >= live_ai_limit:
                fallback = groq._local_analyze(fb.text, error="Deferred live Groq call for batch > 25 rows; click Re-analyze for Groq.")
                _apply_analysis(fb, fallback)
                db.session.commit()
            created.append(fb)

        # Retain batch summary in Hindsight
        neg_cnt = sum(1 for f in created if f.sentiment == "Negative")
        crit_cnt = sum(1 for f in created if f.severity == "Critical")
        hindsight = get_hindsight_service()
        retain_res = hindsight.retain(
            title=f"CSV Batch: {batch.name}",
            category="batch_summary",
            content=(
                f"Uploaded feedback batch '{batch.name}' (phase: {phase}) with {len(created)} items. "
                f"Negative: {neg_cnt}, Critical: {crit_cnt}. "
                f"Top issue themes: {', '.join({f.issue_theme for f in created if f.sentiment == 'Negative'}) or 'none'}."
            ),
            metadata={"batch_id": batch.id, "phase": phase, "count": len(created)},
        )

        return jsonify(
            {
                "batch": batch.to_dict(),
                "imported": len(created),
                "skipped": skipped,
                "hindsight_retain": retain_res,
            }
        ), 201

    # ------------------------------------------------------------------
    # AI Insights
    # ------------------------------------------------------------------
    @app.route("/api/insights", methods=["GET"])
    def get_insights():
        latest = AIInsightSnapshot.query.order_by(AIInsightSnapshot.created_at.desc()).first()
        overview = compute_overview()
        if not latest:
            return jsonify({"snapshot": None, "overview": overview})
        return jsonify({"snapshot": latest.to_dict(), "overview": overview})

    @app.route("/api/insights/generate", methods=["POST"])
    def generate_insights():
        overview = compute_overview()
        items = [f.to_dict() for f in Feedback.query.order_by(Feedback.feedback_date.desc()).limit(40).all()]
        stats_payload = {
            **overview["kpis"],
            "top_categories": overview["top_categories"][:6],
            "recurring_issues": overview["recurring_issues"][:5],
        }
        result = get_groq_service().generate_insights(stats_payload, items)
        snap = AIInsightSnapshot(
            engine=result["engine"],
            model=result.get("model", ""),
            executive_summary=result.get("executive_summary", ""),
            payload_json=json.dumps(result),
            feedback_count=len(items),
            error_message=result.get("error", ""),
        )
        db.session.add(snap)
        db.session.commit()
        return jsonify({"snapshot": snap.to_dict(), "overview": overview})

    # ------------------------------------------------------------------
    # AI Assistant Chat
    # ------------------------------------------------------------------
    @app.route("/api/assistant/ask", methods=["POST"])
    def assistant_ask():
        payload = request.get_json(silent=True) or {}
        question = str(payload.get("question") or "").strip()
        if not question:
            return jsonify({"error": "Please enter a question for the AI Assistant."}), 400

        overview = compute_overview()
        q_lower = question.lower()
        all_fb = Feedback.query.order_by(Feedback.feedback_date.desc()).all()

        # Simple relevance scoring to select strongest SQLite evidence rows
        words = [w for w in q_lower.replace("?", "").split() if len(w) >= 4]
        scored = []
        for fb in all_fb:
            blob = f"{fb.text} {fb.category} {fb.issue_theme} {fb.sentiment} {fb.severity}".lower()
            score = sum(1 for w in words if w in blob)
            if fb.sentiment == "Negative" and any(k in q_lower for k in ("complain", "unhappy", "issue", "problem", "fail", "priorit")):
                score += 1
            scored.append((score, fb))
        scored.sort(key=lambda pair: (pair[0], pair[1].feedback_date), reverse=True)
        matching = [fb.to_dict() for _, fb in scored[:12]]

        decisions = [d.to_dict() for d in ProductDecision.query.order_by(ProductDecision.decision_date.desc()).all()]
        comp_cat = "Payments & Checkout" if "payment" in q_lower else (overview["top_categories"][0]["category"] if overview["top_categories"] else "Payments & Checkout")
        comp = compare_category_batches(comp_cat)

        # Recall historical context from Hindsight Cloud
        hindsight = get_hindsight_service()
        recall_res = hindsight.recall(
            query=question,
            title=f"Assistant Recall: {question[:70]}",
            category="ai_assistant",
        )

        stats_context = {
            **overview["kpis"],
            "top_categories": overview["top_categories"][:6],
            "recurring_issues": overview["recurring_issues"][:5],
        }
        answer = get_groq_service().answer_question(
            question=question,
            stats_context=stats_context,
            matching_feedback=matching,
            decisions_context=decisions,
            hindsight_memories=recall_res.get("memories", []),
            comparison_context=comp,
        )
        return jsonify(
            {
                **answer,
                "hindsight_recall": recall_res,
                "comparison": comp if comp.get("has_comparison") else None,
                "supporting_feedback": matching[:5],
            }
        )

    # ------------------------------------------------------------------
    # Product Decisions & Evaluations
    # ------------------------------------------------------------------
    @app.route("/api/decisions", methods=["GET"])
    def list_decisions():
        decisions = ProductDecision.query.order_by(ProductDecision.decision_date.desc()).all()
        return jsonify({"decisions": [d.to_dict() for d in decisions]})

    @app.route("/api/decisions", methods=["POST"])
    def create_decision():
        payload = request.get_json(silent=True) or {}
        related_issue = str(payload.get("related_issue") or "").strip()
        problem = str(payload.get("problem_description") or "").strip()
        solution = str(payload.get("solution_description") or "").strip()

        if not related_issue or not problem or not solution:
            return jsonify({"error": "Related issue, problem description, and solution are required."}), 400

        product = _get_or_create_default_product()
        decision = ProductDecision(
            code=_next_code(ProductDecision, "DEC"),
            product_id=product.id,
            related_issue=related_issue[:140],
            related_category=str(payload.get("related_category") or "Payments & Checkout").strip()[:80],
            problem_description=problem,
            solution_description=solution,
            priority=str(payload.get("priority") or "High").title(),
            status=str(payload.get("status") or "Proposed"),
            notes=str(payload.get("notes") or "").strip(),
            decision_date=_parse_date(payload.get("decision_date")),
            is_demo=bool(payload.get("is_demo", False)),
        )
        db.session.add(decision)
        db.session.commit()

        # Store decision in Hindsight Cloud
        hindsight = get_hindsight_service()
        retain_res = hindsight.retain(
            title=f"Decision {decision.code}: {decision.related_issue}",
            category="product_decision",
            content=(
                f"Product Decision [{decision.code}] ({decision.decision_date.strftime('%Y-%m-%d')}) | "
                f"Issue: {decision.related_issue} ({decision.related_category}) | "
                f"Priority: {decision.priority} | Status: {decision.status} | "
                f"Problem: {decision.problem_description} | Solution: {decision.solution_description} | "
                f"Notes: {decision.notes}"
            ),
            metadata={"code": decision.code, "category": decision.related_category, "status": decision.status},
        )
        decision.retained_in_hindsight = bool(retain_res.get("ok"))
        decision.hindsight_status = retain_res.get("status", "local_only")
        db.session.commit()

        return jsonify({"decision": decision.to_dict(), "hindsight_retain": retain_res}), 201

    @app.route("/api/decisions/<int:dec_id>", methods=["PATCH"])
    def update_decision(dec_id: int):
        dec = db.session.get(ProductDecision, dec_id)
        if not dec:
            return jsonify({"error": "Decision not found"}), 404
        payload = request.get_json(silent=True) or {}
        for field in ("status", "priority", "notes", "evaluation_status", "solution_description"):
            if field in payload:
                setattr(dec, field, str(payload[field]).strip())
        db.session.commit()
        return jsonify({"decision": dec.to_dict()})

    @app.route("/api/decisions/<int:dec_id>", methods=["DELETE"])
    def delete_decision(dec_id: int):
        dec = db.session.get(ProductDecision, dec_id)
        if not dec:
            return jsonify({"error": "Decision not found"}), 404
        db.session.delete(dec)
        db.session.commit()
        return jsonify({"deleted": True, "id": dec_id})

    @app.route("/api/decisions/<int:dec_id>/evaluate", methods=["POST"])
    def evaluate_decision(dec_id: int):
        dec = db.session.get(ProductDecision, dec_id)
        if not dec:
            return jsonify({"error": "Decision not found"}), 404

        comp = compare_category_batches(dec.related_category)
        hindsight = get_hindsight_service()

        reflect_query = (
            f"Evaluate product decision [{dec.code}] for '{dec.related_issue}' ({dec.related_category}). "
            f"Solution taken: {dec.solution_description}. "
            f"SQLite comparison: {comp.get('summary') or comp.get('message')}. "
            "Did complaints decrease, did customer satisfaction improve, is the issue still recurring, and what should we do next?"
        )
        reflect_res = hindsight.reflect(
            query=reflect_query,
            title=f"Evaluation Reflect: {dec.code}",
            category="decision_evaluation",
            metadata={"decision_code": dec.code, "category": dec.related_category},
        )

        outcome = comp.get("outcome", "Insufficient Data") if comp.get("has_comparison") else "Insufficient Data"
        summary_text = reflect_res.get("text") if reflect_res.get("ok") and reflect_res.get("text") else comp.get("summary", comp.get("message", ""))
        rec_text = comp.get("recommendation", "Continue gathering post-fix customer feedback.")

        evaluation = DecisionEvaluation(
            decision_id=dec.id,
            before_count=comp.get("before_count", 0),
            after_count=comp.get("after_count", 0),
            before_negative_pct=comp.get("before_negative_pct", 0.0),
            after_negative_pct=comp.get("after_negative_pct", 0.0),
            before_avg_sentiment=comp.get("before_avg_sentiment", 0.0),
            after_avg_sentiment=comp.get("after_avg_sentiment", 0.0),
            outcome=outcome,
            summary=summary_text,
            recommendation=rec_text,
            memory_engine="hindsight_cloud" if reflect_res.get("ok") else "local_fallback",
        )
        db.session.add(evaluation)
        dec.evaluation_status = outcome
        if comp.get("has_comparison"):
            dec.status = "Evaluated"
        db.session.commit()

        # Also retain the evaluation outcome
        hindsight.retain(
            title=f"Outcome {dec.code}: {outcome}",
            category="improvement_outcome",
            content=f"Evaluation for [{dec.code}] ({dec.related_issue}): Outcome={outcome}. {summary_text}",
            metadata={"decision_code": dec.code, "outcome": outcome},
        )

        return jsonify(
            {
                "decision": dec.to_dict(),
                "evaluation": evaluation.to_dict(),
                "comparison": comp,
                "hindsight_reflect": reflect_res,
            }
        )

    # ------------------------------------------------------------------
    # Hindsight Memory & Intelligence Endpoints
    # ------------------------------------------------------------------
    @app.route("/api/memory/overview")
    def memory_overview():
        status = get_hindsight_service().get_status()
        events = MemoryEvent.query.order_by(MemoryEvent.created_at.desc()).limit(60).all()
        decisions = ProductDecision.query.order_by(ProductDecision.decision_date.desc()).all()
        evaluations = DecisionEvaluation.query.order_by(DecisionEvaluation.created_at.desc()).limit(10).all()
        return jsonify(
            {
                "status": status,
                "events": [e.to_dict() for e in events],
                "stored_decisions": [d.to_dict() for d in decisions],
                "evaluations": [ev.to_dict() for ev in evaluations],
                "comparison": compare_category_batches("Payments & Checkout"),
            }
        )

    @app.route("/api/memory/retain", methods=["POST"])
    def memory_retain():
        payload = request.get_json(silent=True) or {}
        content = str(payload.get("content") or "").strip()
        title = str(payload.get("title") or "Manual Memory Note").strip()
        if not content:
            return jsonify({"error": "Memory content is required."}), 400
        res = get_hindsight_service().retain(
            content=content,
            title=title,
            category=str(payload.get("category") or "manual_note"),
        )
        return jsonify(res)

    @app.route("/api/memory/recall", methods=["POST"])
    def memory_recall():
        payload = request.get_json(silent=True) or {}
        query = str(payload.get("query") or "").strip()
        if not query:
            return jsonify({"error": "Recall query is required."}), 400
        res = get_hindsight_service().recall(query=query, category="manual_recall")
        return jsonify(res)

    @app.route("/api/memory/reflect", methods=["POST"])
    def memory_reflect():
        payload = request.get_json(silent=True) or {}
        query = str(payload.get("query") or "").strip()
        if not query:
            return jsonify({"error": "Reflect prompt is required."}), 400
        res = get_hindsight_service().reflect(query=query, category="manual_reflect")
        return jsonify(res)

    # ------------------------------------------------------------------
    # Guided Demo Workflow (100% clearly labeled as demo data)
    # ------------------------------------------------------------------
    @app.route("/api/demo/load-batch1", methods=["POST"])
    def demo_load_batch1():
        product = _get_or_create_default_product()
        existing = FeedbackBatch.query.filter_by(name="Demo Batch 1 — Baseline Complaints").first()
        if existing:
            return jsonify({"message": "Demo Batch 1 is already loaded.", "batch": existing.to_dict(), "already_loaded": True})

        batch = FeedbackBatch(
            product_id=product.id,
            name="Demo Batch 1 — Baseline Complaints",
            source="demo",
            phase="baseline",
            is_demo=True,
            description="DEMO DATA: Initial batch with recurring payment failures, login issues, slow speed, delivery delays, support tickets, feature requests, and positive feedback.",
        )
        db.session.add(batch)
        db.session.commit()

        groq = get_groq_service()
        created = []
        for idx, rec in enumerate(get_batch1_records()):
            # Use Groq on top representative items when configured, or local fallback otherwise
            fb = _create_and_analyze_feedback(
                product=product,
                text=rec["text"],
                customer_name=rec["customer_name"],
                channel=rec["channel"],
                source_type="demo",
                is_demo=True,
                feedback_date=rec["feedback_date"],
                batch_id=batch.id,
                use_ai=(groq.is_configured and idx < 8),
            )
            if not (groq.is_configured and idx < 8):
                _apply_analysis(fb, groq._local_analyze(fb.text, error="Demo batch fast mode (GROQ_API_KEY not set)" if not groq.is_configured else "Fast demo indexing; click Re-analyze for Groq."))
                db.session.commit()
            created.append(fb)

        pay_neg = [f for f in created if f.category == "Payments & Checkout" and f.sentiment == "Negative"]
        retain_res = get_hindsight_service().retain(
            title="Demo Batch 1: Recurring Payment Failures",
            category="recurring_issue",
            content=(
                f"[DEMO DATA] Baseline feedback batch identified {len(pay_neg)} negative Payments & Checkout reports "
                f"out of {len(created)} total items. Key issues: Visa/debit declines, UPI pending timeouts, HTTP 504 errors, "
                f"and duplicate charge complaints. Codes: {', '.join(f.code for f in pay_neg)}."
            ),
            metadata={"batch_id": batch.id, "phase": "baseline", "is_demo": True, "payment_failures": len(pay_neg)},
        )
        for f in pay_neg:
            f.retained_in_hindsight = bool(retain_res.get("ok"))
            f.hindsight_status = retain_res.get("status", "local_only")
        db.session.commit()

        return jsonify(
            {
                "message": f"Loaded {len(created)} clearly-labeled DEMO records in Batch 1 (detected {len(pay_neg)} payment failures).",
                "batch": batch.to_dict(),
                "payment_failures": len(pay_neg),
                "hindsight_retain": retain_res,
            }
        ), 201

    @app.route("/api/demo/record-decision", methods=["POST"])
    def demo_record_decision():
        existing = ProductDecision.query.filter_by(related_issue="Checkout Payment Failures", is_demo=True).first()
        if existing:
            return jsonify({"message": "Demo payment decision is already recorded.", "decision": existing.to_dict(), "already_loaded": True})
        data = get_demo_decision()
        product = _get_or_create_default_product()
        dec = ProductDecision(
            code=_next_code(ProductDecision, "DEC"),
            product_id=product.id,
            related_issue=data["related_issue"],
            related_category=data["related_category"],
            problem_description=data["problem_description"],
            solution_description=data["solution_description"],
            priority=data["priority"],
            status=data["status"],
            notes=data["notes"],
            is_demo=True,
        )
        db.session.add(dec)
        db.session.commit()

        retain_res = get_hindsight_service().retain(
            title=f"Decision {dec.code}: {dec.related_issue}",
            category="product_decision",
            content=(
                f"[DEMO DATA] Product Decision [{dec.code}] implemented for Checkout Payment Failures: "
                f"{dec.solution_description}"
            ),
            metadata={"decision_code": dec.code, "is_demo": True},
        )
        dec.retained_in_hindsight = bool(retain_res.get("ok"))
        dec.hindsight_status = retain_res.get("status", "local_only")
        db.session.commit()
        return jsonify({"message": "Recorded demo payment improvement decision.", "decision": dec.to_dict(), "hindsight_retain": retain_res}), 201

    @app.route("/api/demo/load-batch2-and-compare", methods=["POST"])
    def demo_load_batch2_and_compare():
        product = _get_or_create_default_product()
        hindsight = get_hindsight_service()
        groq = get_groq_service()

        existing = FeedbackBatch.query.filter_by(name="Demo Batch 2 — Post-Fix Follow-Up").first()
        if not existing:
            batch = FeedbackBatch(
                product_id=product.id,
                name="Demo Batch 2 — Post-Fix Follow-Up",
                source="demo",
                phase="post_fix",
                is_demo=True,
                description="DEMO DATA: Post-fix feedback batch after payment gateway retry and idempotency rollout.",
            )
            db.session.add(batch)
            db.session.commit()

            for idx, rec in enumerate(get_batch2_records()):
                fb = _create_and_analyze_feedback(
                    product=product,
                    text=rec["text"],
                    customer_name=rec["customer_name"],
                    channel=rec["channel"],
                    source_type="demo",
                    is_demo=True,
                    feedback_date=rec["feedback_date"],
                    batch_id=batch.id,
                    use_ai=(groq.is_configured and idx < 6),
                )
                if not (groq.is_configured and idx < 6):
                    _apply_analysis(fb, groq._local_analyze(fb.text, error="Demo batch fast mode" if not groq.is_configured else "Fast demo indexing"))
                    db.session.commit()
        else:
            batch = existing

        # Recall historical payment issue & decision from Hindsight Cloud
        recall_res = hindsight.recall(
            query="Previous checkout payment failures and implemented payment processing decision",
            title="Batch 2 Recall: Payment Failures & Decision",
            category="historical_comparison",
        )

        # Compute actual before/after comparison from SQLite
        comp = compare_category_batches("Payments & Checkout")

        # Reflect on whether the decision worked
        reflect_res = hindsight.reflect(
            query=(
                f"Compare Payments & Checkout feedback before vs after our payment improvement decision. "
                f"Baseline negative: {comp.get('before_count', 0)}/{comp.get('before_total', 0)}. "
                f"Post-fix negative: {comp.get('after_count', 0)}/{comp.get('after_total', 0)}. "
                f"Sentiment shift: {comp.get('before_avg_sentiment', 0)} -> {comp.get('after_avg_sentiment', 0)}. "
                "Did the decision improve customer satisfaction and what residual issues need attention?"
            ),
            title="Batch 2 Reflect: Payment Improvement Impact",
            category="improvement_evaluation",
        )

        # Link evaluation to the demo decision if it exists
        dec = ProductDecision.query.filter_by(related_issue="Checkout Payment Failures").order_by(ProductDecision.id.desc()).first()
        if dec and comp.get("has_comparison"):
            ev = DecisionEvaluation(
                decision_id=dec.id,
                before_count=comp["before_count"],
                after_count=comp["after_count"],
                before_negative_pct=comp["before_negative_pct"],
                after_negative_pct=comp["after_negative_pct"],
                before_avg_sentiment=comp["before_avg_sentiment"],
                after_avg_sentiment=comp["after_avg_sentiment"],
                outcome=comp["outcome"],
                summary=reflect_res.get("text") if reflect_res.get("ok") and reflect_res.get("text") else comp["summary"],
                recommendation=comp["recommendation"],
                memory_engine="hindsight_cloud" if reflect_res.get("ok") else "local_fallback",
            )
            db.session.add(ev)
            dec.evaluation_status = comp["outcome"]
            dec.status = "Evaluated"
            db.session.commit()

        return jsonify(
            {
                "message": "Batch 2 processed and historical comparison completed.",
                "batch": batch.to_dict(),
                "comparison": comp,
                "hindsight_recall": recall_res,
                "hindsight_reflect": reflect_res,
            }
        )

    @app.route("/api/demo/load-full", methods=["POST"])
    def demo_load_full():
        r1 = demo_load_batch1()
        r2 = demo_record_decision()
        r3 = demo_load_batch2_and_compare()
        comp = compare_category_batches("Payments & Checkout")
        return jsonify(
            {
                "message": "Full clearly-labeled demo workspace loaded (Batch 1 -> Decision -> Batch 2 -> Comparison).",
                "comparison": comp,
                "batch1_status": r1[1] if isinstance(r1, tuple) else 200,
                "decision_status": r2[1] if isinstance(r2, tuple) else 200,
                "batch2_status": 200 if not isinstance(r3, tuple) else r3[1],
            }
        )

    @app.route("/api/demo/reset", methods=["POST"])
    def demo_reset():
        DecisionEvaluation.query.delete()
        Feedback.query.filter_by(is_demo=True).delete()
        ProductDecision.query.filter_by(is_demo=True).delete()
        FeedbackBatch.query.filter_by(is_demo=True).delete()
        db.session.commit()
        return jsonify({"message": "Demo records cleared. Any manually added or CSV-uploaded records were preserved."})

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=Config.DEBUG)
