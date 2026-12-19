"""Automated QA suite for FeedbackIQ Flask backend & REST APIs."""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app
from models import Feedback, FeedbackBatch, MemoryEvent, ProductDecision, db


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "test_feedbackiq.db"
    test_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file.as_posix()}",
        }
    )
    with test_app.app_context():
        db.create_all()
        yield test_app.test_client()
        db.session.remove()
        db.drop_all()


def test_index_and_health(client):
    r = client.get("/")
    assert r.status_code == 200
    assert b"FeedbackIQ" in r.data

    h = client.get("/api/health")
    assert h.status_code == 200
    data = h.get_json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert "groq" in data["services"]
    assert "hindsight" in data["services"]


def test_status_honesty(client):
    r = client.get("/api/status")
    assert r.status_code == 200
    data = r.get_json()
    assert len(data["categories"]) >= 8
    assert data["groq"]["mode"] in ("live_groq", "not_configured")
    assert data["hindsight"]["mode"] in ("live_hindsight", "not_configured")


def test_feedback_crud_and_validation(client):
    # Validation
    bad = client.post("/api/feedback", json={"text": "hi"})
    assert bad.status_code == 400

    # Create
    create = client.post(
        "/api/feedback",
        json={
            "customer_name": "QA Tester",
            "channel": "Web Checkout",
            "text": "My payment failed twice at checkout with a timeout error and I am very frustrated.",
        },
    )
    assert create.status_code == 201
    fb = create.get_json()["feedback"]
    assert fb["code"].startswith("FB-")
    assert fb["sentiment"] == "Negative"
    assert fb["category"] == "Payments & Checkout"
    assert fb["severity"] in ("Critical", "High")
    assert fb["analysis_engine"] in ("groq", "local_fallback")

    # Search & filter
    lst = client.get("/api/feedback?search=payment&sentiment=Negative")
    assert lst.status_code == 200
    assert lst.get_json()["total"] == 1

    # Detail
    det = client.get(f"/api/feedback/{fb['id']}")
    assert det.status_code == 200
    assert det.get_json()["code"] == fb["code"]

    # Delete
    dele = client.delete(f"/api/feedback/{fb['id']}")
    assert dele.status_code == 200
    assert client.get(f"/api/feedback/{fb['id']}").status_code == 404


def test_csv_upload_and_validation(client):
    # Invalid extension
    r_bad = client.post(
        "/api/feedback/upload-csv",
        data={"file": (io.BytesIO(b"hello"), "notes.txt")},
        content_type="multipart/form-data",
    )
    assert r_bad.status_code == 400

    # Missing feedback column
    r_cols = client.post(
        "/api/feedback/upload-csv",
        data={"file": (io.BytesIO(b"id,name\n1,Alice\n"), "bad.csv")},
        content_type="multipart/form-data",
    )
    assert r_cols.status_code == 400

    # Valid CSV
    csv_bytes = (
        "date,customer_name,channel,feedback\n"
        "2026-12-10,Alice,Web Checkout,Payment failed at checkout with error 504.\n"
        "2026-12-11,Bob,Web App,Love the clean interface and fast onboarding!\n"
    ).encode("utf-8")
    r_ok = client.post(
        "/api/feedback/upload-csv",
        data={"file": (io.BytesIO(csv_bytes), "test_batch.csv"), "phase": "baseline", "batch_name": "QA CSV Batch"},
        content_type="multipart/form-data",
    )
    assert r_ok.status_code == 201
    res = r_ok.get_json()
    assert res["imported"] == 2
    assert res["batch"]["phase"] == "baseline"


def test_full_demo_workflow_and_historical_comparison(client):
    # Step 1: Batch 1
    r1 = client.post("/api/demo/load-batch1")
    assert r1.status_code == 201
    assert r1.get_json()["payment_failures"] >= 3

    # Step 2: Decision
    r2 = client.post("/api/demo/record-decision")
    assert r2.status_code == 201
    dec_id = r2.get_json()["decision"]["id"]

    # Step 3: Batch 2 + Recall + Compare + Reflect
    r3 = client.post("/api/demo/load-batch2-and-compare")
    assert r3.status_code == 200
    comp = r3.get_json()["comparison"]
    assert comp["has_comparison"] is True
    assert comp["category"] == "Payments & Checkout"
    assert comp["after_count"] < comp["before_count"]
    assert comp["outcome"] in ("Improved", "Partially Improved")

    # Overview KPIs & charts
    ov = client.get("/api/dashboard/overview").get_json()
    assert ov["kpis"]["total_feedback"] == 28
    assert ov["kpis"]["demo_records"] == 28
    assert ov["kpis"]["product_decisions"] == 1
    assert ov["charts"]["improvement_progress"]["has_data"] is True

    # Trends
    tr = client.get("/api/trends?granularity=weekly").get_json()
    assert tr["granularity"] == "weekly"
    assert len(tr["series"]) >= 1

    # Insights
    ins = client.post("/api/insights/generate").get_json()
    assert ins["snapshot"]["feedback_count"] == 28

    # Assistant
    ask = client.post("/api/assistant/ask", json={"question": "Did the previous payment improvement work?"})
    assert ask.status_code == 200
    assert "answer" in ask.get_json()

    # Decision evaluation endpoint
    ev = client.post(f"/api/decisions/{dec_id}/evaluate")
    assert ev.status_code == 200
    assert ev.get_json()["evaluation"]["outcome"] in ("Improved", "Partially Improved")

    # Memory dashboard audit trail
    mem = client.get("/api/memory/overview").get_json()
    assert mem["status"]["counts"]["retain"] >= 2
    assert mem["status"]["counts"]["recall"] >= 1
    assert mem["status"]["counts"]["reflect"] >= 1

    # Reset demo keeps schema healthy
    reset = client.post("/api/demo/reset")
    assert reset.status_code == 200
    ov2 = client.get("/api/dashboard/overview").get_json()
    assert ov2["kpis"]["total_feedback"] == 0


def test_memory_manual_endpoints(client):
    r_ret = client.post("/api/memory/retain", json={"title": "Test Note", "content": "Checkout latency spiked."})
    assert r_ret.status_code == 200
    assert r_ret.get_json()["status"] in ("live_hindsight", "local_only", "error")

    r_rec = client.post("/api/memory/recall", json={"query": "checkout latency"})
    assert r_rec.status_code == 200

    r_ref = client.post("/api/memory/reflect", json={"query": "Summarize checkout risks."})
    assert r_ref.status_code == 200
