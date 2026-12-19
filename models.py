"""SQLAlchemy database models for FeedbackIQ."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


class Product(db.Model):
    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    description = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    batches = db.relationship("FeedbackBatch", backref="product", lazy=True, cascade="all, delete-orphan")
    feedbacks = db.relationship("Feedback", backref="product", lazy=True, cascade="all, delete-orphan")
    decisions = db.relationship("ProductDecision", backref="product", lazy=True, cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "created_at": _iso(self.created_at),
        }


class FeedbackBatch(db.Model):
    __tablename__ = "feedback_batches"

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    name = db.Column(db.String(160), nullable=False)
    source = db.Column(db.String(40), default="manual")  # manual | csv | demo
    phase = db.Column(db.String(40), default="general")  # baseline | post_fix | general
    is_demo = db.Column(db.Boolean, default=False, nullable=False)
    description = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    feedbacks = db.relationship("Feedback", backref="batch", lazy=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "product_id": self.product_id,
            "name": self.name,
            "source": self.source,
            "phase": self.phase,
            "is_demo": self.is_demo,
            "description": self.description,
            "feedback_count": len(self.feedbacks),
            "created_at": _iso(self.created_at),
        }


class Feedback(db.Model):
    __tablename__ = "feedback"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    batch_id = db.Column(db.Integer, db.ForeignKey("feedback_batches.id"), nullable=True)

    text = db.Column(db.Text, nullable=False)
    customer_name = db.Column(db.String(120), default="Anonymous")
    channel = db.Column(db.String(60), default="Web App")
    source_type = db.Column(db.String(30), default="manual")  # manual | csv | demo
    is_demo = db.Column(db.Boolean, default=False, nullable=False)
    feedback_date = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)

    # AI analysis fields
    analysis_status = db.Column(db.String(30), default="pending", nullable=False)  # pending | analyzed | error
    analysis_engine = db.Column(db.String(60), default="none")  # groq | local_fallback | none
    analysis_model = db.Column(db.String(80), default="")
    sentiment = db.Column(db.String(20), default="Neutral", index=True)  # Positive | Negative | Neutral
    sentiment_score = db.Column(db.Float, default=0.0)  # -1.0 to +1.0
    category = db.Column(db.String(80), default="General", index=True)
    issue_theme = db.Column(db.String(140), default="General Feedback")
    severity = db.Column(db.String(20), default="Low", index=True)  # Critical | High | Medium | Low
    emotion = db.Column(db.String(40), default="Neutral")
    keywords_json = db.Column(db.Text, default="[]")
    ai_summary = db.Column(db.Text, default="")
    ai_reasoning = db.Column(db.Text, default="")
    recommendation = db.Column(db.Text, default="")
    analysis_error = db.Column(db.Text, default="")

    # Hindsight link
    retained_in_hindsight = db.Column(db.Boolean, default=False, nullable=False)
    hindsight_status = db.Column(db.String(40), default="not_sent")  # synced | local_only | error | not_sent

    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    @property
    def keywords(self) -> list[str]:
        try:
            data = json.loads(self.keywords_json or "[]")
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "product_id": self.product_id,
            "batch_id": self.batch_id,
            "batch_name": self.batch.name if self.batch else None,
            "batch_phase": self.batch.phase if self.batch else "general",
            "text": self.text,
            "customer_name": self.customer_name,
            "channel": self.channel,
            "source_type": self.source_type,
            "is_demo": self.is_demo,
            "feedback_date": _iso(self.feedback_date),
            "analysis_status": self.analysis_status,
            "analysis_engine": self.analysis_engine,
            "analysis_model": self.analysis_model,
            "sentiment": self.sentiment,
            "sentiment_score": round(float(self.sentiment_score or 0.0), 2),
            "category": self.category,
            "issue_theme": self.issue_theme,
            "severity": self.severity,
            "emotion": self.emotion,
            "keywords": self.keywords,
            "ai_summary": self.ai_summary,
            "ai_reasoning": self.ai_reasoning,
            "recommendation": self.recommendation,
            "analysis_error": self.analysis_error,
            "retained_in_hindsight": self.retained_in_hindsight,
            "hindsight_status": self.hindsight_status,
            "created_at": _iso(self.created_at),
            "updated_at": _iso(self.updated_at),
        }


class ProductDecision(db.Model):
    __tablename__ = "product_decisions"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    related_issue = db.Column(db.String(140), nullable=False)
    related_category = db.Column(db.String(80), nullable=False, default="General")
    problem_description = db.Column(db.Text, nullable=False)
    solution_description = db.Column(db.Text, nullable=False)
    priority = db.Column(db.String(20), default="High", nullable=False)  # Critical | High | Medium | Low
    status = db.Column(db.String(30), default="Proposed", nullable=False)  # Proposed | In progress | Implemented | Evaluated
    evaluation_status = db.Column(db.String(40), default="Pending Evaluation", nullable=False)
    notes = db.Column(db.Text, default="")
    decision_date = db.Column(db.DateTime, default=utcnow, nullable=False)
    is_demo = db.Column(db.Boolean, default=False, nullable=False)

    retained_in_hindsight = db.Column(db.Boolean, default=False, nullable=False)
    hindsight_status = db.Column(db.String(40), default="not_sent")

    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    evaluations = db.relationship("DecisionEvaluation", backref="decision", lazy=True, cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        latest_eval = self.evaluations[-1].to_dict() if self.evaluations else None
        return {
            "id": self.id,
            "code": self.code,
            "product_id": self.product_id,
            "related_issue": self.related_issue,
            "related_category": self.related_category,
            "problem_description": self.problem_description,
            "solution_description": self.solution_description,
            "priority": self.priority,
            "status": self.status,
            "evaluation_status": self.evaluation_status,
            "notes": self.notes,
            "decision_date": _iso(self.decision_date),
            "is_demo": self.is_demo,
            "retained_in_hindsight": self.retained_in_hindsight,
            "hindsight_status": self.hindsight_status,
            "latest_evaluation": latest_eval,
            "created_at": _iso(self.created_at),
            "updated_at": _iso(self.updated_at),
        }


class DecisionEvaluation(db.Model):
    __tablename__ = "decision_evaluations"

    id = db.Column(db.Integer, primary_key=True)
    decision_id = db.Column(db.Integer, db.ForeignKey("product_decisions.id"), nullable=False)
    before_count = db.Column(db.Integer, default=0)
    after_count = db.Column(db.Integer, default=0)
    before_negative_pct = db.Column(db.Float, default=0.0)
    after_negative_pct = db.Column(db.Float, default=0.0)
    before_avg_sentiment = db.Column(db.Float, default=0.0)
    after_avg_sentiment = db.Column(db.Float, default=0.0)
    outcome = db.Column(db.String(40), default="Insufficient Data")  # Improved | Partially Improved | Worsened | Unchanged | Insufficient Data
    summary = db.Column(db.Text, default="")
    recommendation = db.Column(db.Text, default="")
    memory_engine = db.Column(db.String(60), default="local_fallback")  # hindsight_cloud | local_fallback
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "decision_id": self.decision_id,
            "before_count": self.before_count,
            "after_count": self.after_count,
            "before_negative_pct": round(float(self.before_negative_pct or 0.0), 1),
            "after_negative_pct": round(float(self.after_negative_pct or 0.0), 1),
            "before_avg_sentiment": round(float(self.before_avg_sentiment or 0.0), 2),
            "after_avg_sentiment": round(float(self.after_avg_sentiment or 0.0), 2),
            "outcome": self.outcome,
            "summary": self.summary,
            "recommendation": self.recommendation,
            "memory_engine": self.memory_engine,
            "created_at": _iso(self.created_at),
        }


class MemoryEvent(db.Model):
    """Audit trail of Retain, Recall, and Reflect calls against Hindsight Cloud."""

    __tablename__ = "memory_events"

    id = db.Column(db.Integer, primary_key=True)
    operation = db.Column(db.String(20), nullable=False, index=True)  # retain | recall | reflect
    category = db.Column(db.String(60), default="general")
    title = db.Column(db.String(180), nullable=False)
    content = db.Column(db.Text, nullable=False)
    response_text = db.Column(db.Text, default="")
    status = db.Column(db.String(30), nullable=False)  # live_hindsight | local_only | error
    bank_id = db.Column(db.String(120), default="")
    error_message = db.Column(db.Text, default="")
    metadata_json = db.Column(db.Text, default="{}")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)

    @property
    def metadata_dict(self) -> dict:
        try:
            data = json.loads(self.metadata_json or "{}")
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "operation": self.operation,
            "category": self.category,
            "title": self.title,
            "content": self.content,
            "response_text": self.response_text,
            "status": self.status,
            "bank_id": self.bank_id,
            "error_message": self.error_message,
            "metadata": self.metadata_dict,
            "created_at": _iso(self.created_at),
        }


class AIInsightSnapshot(db.Model):
    __tablename__ = "ai_insight_snapshots"

    id = db.Column(db.Integer, primary_key=True)
    engine = db.Column(db.String(40), nullable=False)  # groq | local_fallback
    model = db.Column(db.String(80), default="")
    executive_summary = db.Column(db.Text, default="")
    payload_json = db.Column(db.Text, default="{}")
    feedback_count = db.Column(db.Integer, default=0)
    error_message = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self) -> dict:
        try:
            payload = json.loads(self.payload_json or "{}")
        except Exception:
            payload = {}
        return {
            "id": self.id,
            "engine": self.engine,
            "model": self.model,
            "executive_summary": self.executive_summary,
            "payload": payload,
            "feedback_count": self.feedback_count,
            "error_message": self.error_message,
            "created_at": _iso(self.created_at),
        }
