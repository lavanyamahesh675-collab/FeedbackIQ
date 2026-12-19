"""Real SQLite-backed analytics, chart datasets, trends, recurring issues & before/after comparisons."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from models import Feedback, FeedbackBatch, MemoryEvent, ProductDecision


def _safe_pct(part: int, total: int) -> float:
    return round((part / total) * 100.0, 1) if total > 0 else 0.0


def _bucket_key(dt: datetime, granularity: str) -> str:
    if granularity == "monthly":
        return dt.strftime("%Y-%m")
    if granularity == "weekly":
        iso_year, iso_week, _ = dt.isocalendar()
        return f"{iso_year}-W{iso_week:02d}"
    return dt.strftime("%Y-%m-%d")


def compute_overview(
    *,
    category: str | None = None,
    sentiment: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    query = Feedback.query
    if category and category != "All":
        query = query.filter(Feedback.category == category)
    if sentiment and sentiment != "All":
        query = query.filter(Feedback.sentiment == sentiment)
    if date_from:
        try:
            query = query.filter(Feedback.feedback_date >= datetime.fromisoformat(date_from))
        except ValueError:
            pass
    if date_to:
        try:
            query = query.filter(Feedback.feedback_date <= datetime.fromisoformat(date_to) + timedelta(days=1))
        except ValueError:
            pass

    items = query.order_by(Feedback.feedback_date.asc()).all()
    decisions = ProductDecision.query.order_by(ProductDecision.decision_date.desc()).all()
    memory_events = MemoryEvent.query.order_by(MemoryEvent.created_at.desc()).limit(10).all()

    total = len(items)
    pos = sum(1 for i in items if i.sentiment == "Positive")
    neg = sum(1 for i in items if i.sentiment == "Negative")
    neu = sum(1 for i in items if i.sentiment == "Neutral")
    critical = sum(1 for i in items if i.severity == "Critical")
    demo_count = sum(1 for i in items if i.is_demo)
    real_count = total - demo_count
    avg_sentiment = round(sum(float(i.sentiment_score or 0.0) for i in items) / total, 2) if total else 0.0

    # Recurring complaints (themes with >= 2 negative items)
    theme_groups: dict[str, list[Feedback]] = defaultdict(list)
    for item in items:
        if item.sentiment == "Negative":
            theme_groups[item.issue_theme or item.category].append(item)

    recurring = []
    for theme, group in theme_groups.items():
        if len(group) >= 2:
            dates = sorted(g.feedback_date for g in group if g.feedback_date)
            batches = {g.batch_id for g in group if g.batch_id is not None}
            crit_in_group = sum(1 for g in group if g.severity == "Critical")
            avg_sc = round(sum(float(g.sentiment_score or 0.0) for g in group) / len(group), 2)
            recurring.append(
                {
                    "theme": theme,
                    "category": group[0].category,
                    "count": len(group),
                    "critical_count": crit_in_group,
                    "batches_affected": len(batches),
                    "avg_sentiment": avg_sc,
                    "severity": "Critical" if crit_in_group > 0 else ("High" if len(group) >= 3 else "Medium"),
                    "first_seen": dates[0].strftime("%Y-%m-%d") if dates else "",
                    "last_seen": dates[-1].strftime("%Y-%m-%d") if dates else "",
                    "recommendation": group[0].recommendation or f"Investigate recurring complaints in {group[0].category}.",
                    "example_codes": [g.code for g in group[:3]],
                    "status": "Escalating" if len(batches) >= 2 else "Recurring",
                }
            )
    recurring.sort(key=lambda r: (r["critical_count"], r["count"]), reverse=True)

    # Emerging issues: negative items concentrated in the most recent 7 days of data
    emerging = []
    if items:
        max_dt = max(i.feedback_date for i in items if i.feedback_date)
        cutoff = max_dt - timedelta(days=7)
        recent_neg = Counter(i.issue_theme or i.category for i in items if i.sentiment == "Negative" and i.feedback_date >= cutoff)
        older_neg = Counter(i.issue_theme or i.category for i in items if i.sentiment == "Negative" and i.feedback_date < cutoff)
        for theme, recent_cnt in recent_neg.most_common(5):
            prev_cnt = older_neg.get(theme, 0)
            if prev_cnt == 0 or recent_cnt > prev_cnt:
                cat = next((i.category for i in items if (i.issue_theme or i.category) == theme), "General")
                emerging.append(
                    {
                        "theme": theme,
                        "category": cat,
                        "recent_count": recent_cnt,
                        "previous_count": prev_cnt,
                        "trend": "New" if prev_cnt == 0 else f"+{recent_cnt - prev_cnt}",
                    }
                )

    # Charts
    cat_counter = Counter(i.category for i in items)
    top_categories = [{"category": k, "count": v} for k, v in cat_counter.most_common()]

    sev_order = ["Critical", "High", "Medium", "Low"]
    sev_counter = Counter(i.severity for i in items)
    severity_dist = [{"severity": s, "count": sev_counter.get(s, 0)} for s in sev_order]

    daily_map: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "positive": 0, "negative": 0, "neutral": 0})
    for i in items:
        key = i.feedback_date.strftime("%Y-%m-%d")
        daily_map[key]["total"] += 1
        daily_map[key][i.sentiment.lower()] += 1
    timeline = [
        {"date": d, **daily_map[d]}
        for d in sorted(daily_map.keys())
    ]

    # Product improvement progress (before/after across batches or decisions)
    improvement_progress = compute_improvement_progress()

    recent_feedback = [i.to_dict() for i in sorted(items, key=lambda x: x.feedback_date, reverse=True)[:8]]

    recommended_actions = []
    for r in recurring[:4]:
        recommended_actions.append(
            {
                "title": r["theme"],
                "category": r["category"],
                "priority": r["severity"],
                "reason": f"{r['count']} negative reports across {max(1, r['batches_affected'])} batch(es).",
                "action": r["recommendation"],
            }
        )

    return {
        "kpis": {
            "total_feedback": total,
            "positive_count": pos,
            "negative_count": neg,
            "neutral_count": neu,
            "positive_pct": _safe_pct(pos, total),
            "negative_pct": _safe_pct(neg, total),
            "neutral_pct": _safe_pct(neu, total),
            "critical_issues": critical,
            "recurring_complaints": len(recurring),
            "emerging_issues": len(emerging),
            "product_decisions": len(decisions),
            "avg_sentiment": avg_sentiment,
            "demo_records": demo_count,
            "real_records": real_count,
        },
        "charts": {
            "sentiment_distribution": {
                "labels": ["Positive", "Negative", "Neutral"],
                "values": [pos, neg, neu],
            },
            "volume_over_time": {
                "labels": [t["date"] for t in timeline],
                "total": [t["total"] for t in timeline],
                "positive": [t["positive"] for t in timeline],
                "negative": [t["negative"] for t in timeline],
                "neutral": [t["neutral"] for t in timeline],
            },
            "by_category": {
                "labels": [c["category"] for c in top_categories],
                "values": [c["count"] for c in top_categories],
            },
            "severity_distribution": {
                "labels": [s["severity"] for s in severity_dist],
                "values": [s["count"] for s in severity_dist],
            },
            "top_recurring": {
                "labels": [r["theme"] for r in recurring[:6]],
                "values": [r["count"] for r in recurring[:6]],
            },
            "improvement_progress": improvement_progress,
        },
        "top_categories": top_categories,
        "recurring_issues": recurring,
        "emerging_issues": emerging,
        "recommended_actions": recommended_actions,
        "recent_feedback": recent_feedback,
        "recent_decisions": [d.to_dict() for d in decisions[:5]],
        "recent_memory_events": [e.to_dict() for e in memory_events],
    }


def compute_improvement_progress() -> dict[str, Any]:
    """Compare baseline vs post_fix batches for negative % and avg sentiment."""
    baseline_items = (
        Feedback.query.join(FeedbackBatch, Feedback.batch_id == FeedbackBatch.id)
        .filter(FeedbackBatch.phase == "baseline")
        .all()
    )
    postfix_items = (
        Feedback.query.join(FeedbackBatch, Feedback.batch_id == FeedbackBatch.id)
        .filter(FeedbackBatch.phase == "post_fix")
        .all()
    )

    if not baseline_items and not postfix_items:
        return {"has_data": False, "labels": [], "baseline_neg_pct": [], "postfix_neg_pct": [], "baseline_sentiment": 0, "postfix_sentiment": 0}

    cats = sorted({i.category for i in baseline_items + postfix_items})
    base_neg = []
    post_neg = []
    for cat in cats:
        b = [i for i in baseline_items if i.category == cat]
        p = [i for i in postfix_items if i.category == cat]
        base_neg.append(_safe_pct(sum(1 for i in b if i.sentiment == "Negative"), len(b)) if b else 0.0)
        post_neg.append(_safe_pct(sum(1 for i in p if i.sentiment == "Negative"), len(p)) if p else 0.0)

    b_avg = round(sum(float(i.sentiment_score or 0.0) for i in baseline_items) / len(baseline_items), 2) if baseline_items else 0.0
    p_avg = round(sum(float(i.sentiment_score or 0.0) for i in postfix_items) / len(postfix_items), 2) if postfix_items else 0.0

    return {
        "has_data": bool(baseline_items and postfix_items),
        "labels": cats,
        "baseline_neg_pct": base_neg,
        "postfix_neg_pct": post_neg,
        "baseline_sentiment": b_avg,
        "postfix_sentiment": p_avg,
        "baseline_total": len(baseline_items),
        "postfix_total": len(postfix_items),
    }


def compute_trends(
    *,
    granularity: str = "daily",
    category: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    if granularity not in ("daily", "weekly", "monthly"):
        granularity = "daily"

    query = Feedback.query
    if category and category != "All":
        query = query.filter(Feedback.category == category)
    if date_from:
        try:
            query = query.filter(Feedback.feedback_date >= datetime.fromisoformat(date_from))
        except ValueError:
            pass
    if date_to:
        try:
            query = query.filter(Feedback.feedback_date <= datetime.fromisoformat(date_to) + timedelta(days=1))
        except ValueError:
            pass

    items = query.order_by(Feedback.feedback_date.asc()).all()

    buckets: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"total": 0, "positive": 0, "negative": 0, "neutral": 0, "score_sum": 0.0}
    )
    cat_trend: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for i in items:
        b = _bucket_key(i.feedback_date, granularity)
        buckets[b]["total"] += 1
        buckets[b][i.sentiment.lower()] += 1
        buckets[b]["score_sum"] += float(i.sentiment_score or 0.0)
        cat_trend[i.category][b] += 1

    sorted_keys = sorted(buckets.keys())
    series = []
    for k in sorted_keys:
        data = buckets[k]
        total = data["total"]
        series.append(
            {
                "period": k,
                "total": total,
                "positive": data["positive"],
                "negative": data["negative"],
                "neutral": data["neutral"],
                "avg_sentiment": round(data["score_sum"] / total, 2) if total else 0.0,
                "satisfaction_pct": _safe_pct(data["positive"], total),
            }
        )

    overview = compute_overview(category=category, date_from=date_from, date_to=date_to)
    comparison = compare_category_batches(category if category and category != "All" else "Payments & Checkout")

    return {
        "granularity": granularity,
        "periods": sorted_keys,
        "series": series,
        "category_trends": {
            cat: [counts.get(k, 0) for k in sorted_keys]
            for cat, counts in sorted(cat_trend.items(), key=lambda kv: sum(kv[1].values()), reverse=True)[:6]
        },
        "recurring_issues": overview["recurring_issues"],
        "emerging_issues": overview["emerging_issues"],
        "comparison": comparison,
    }


def compare_category_batches(category: str = "Payments & Checkout") -> dict[str, Any]:
    """Structured before-and-after comparison for a category across baseline vs post_fix batches."""
    baseline = (
        Feedback.query.join(FeedbackBatch, Feedback.batch_id == FeedbackBatch.id)
        .filter(FeedbackBatch.phase == "baseline", Feedback.category == category)
        .all()
    )
    postfix = (
        Feedback.query.join(FeedbackBatch, Feedback.batch_id == FeedbackBatch.id)
        .filter(FeedbackBatch.phase == "post_fix", Feedback.category == category)
        .all()
    )

    # Fallback: split chronologically if explicit baseline/post_fix batches don't exist
    mode = "batch_phase"
    if not baseline or not postfix:
        all_cat = Feedback.query.filter_by(category=category).order_by(Feedback.feedback_date.asc()).all()
        if len(all_cat) >= 4:
            mid = len(all_cat) // 2
            baseline = all_cat[:mid]
            postfix = all_cat[mid:]
            mode = "chronological_split"
        else:
            return {
                "has_comparison": False,
                "category": category,
                "mode": "insufficient_data",
                "message": f"Import both a baseline batch and a post-fix batch (or at least 4 records) for '{category}' to run a before/after comparison.",
            }

    b_total = len(baseline)
    p_total = len(postfix)
    b_neg = sum(1 for i in baseline if i.sentiment == "Negative")
    p_neg = sum(1 for i in postfix if i.sentiment == "Negative")
    b_pos = sum(1 for i in baseline if i.sentiment == "Positive")
    p_pos = sum(1 for i in postfix if i.sentiment == "Positive")
    b_crit = sum(1 for i in baseline if i.severity == "Critical")
    p_crit = sum(1 for i in postfix if i.severity == "Critical")

    b_neg_pct = _safe_pct(b_neg, b_total)
    p_neg_pct = _safe_pct(p_neg, p_total)
    b_avg = round(sum(float(i.sentiment_score or 0.0) for i in baseline) / b_total, 2) if b_total else 0.0
    p_avg = round(sum(float(i.sentiment_score or 0.0) for i in postfix) / p_total, 2) if p_total else 0.0

    delta_count = p_neg - b_neg
    delta_pct = round(((p_neg - b_neg) / b_neg) * 100.0, 1) if b_neg > 0 else (100.0 if p_neg > 0 else 0.0)
    sentiment_delta = round(p_avg - b_avg, 2)

    if p_neg == 0 and b_neg > 0:
        outcome = "Improved"
    elif p_neg_pct < b_neg_pct - 10 or (p_neg < b_neg and sentiment_delta > 0.15):
        outcome = "Improved"
    elif p_neg_pct < b_neg_pct or sentiment_delta > 0.05:
        outcome = "Partially Improved"
    elif p_neg_pct > b_neg_pct + 10 or sentiment_delta < -0.15:
        outcome = "Worsened"
    else:
        outcome = "Unchanged"

    if outcome == "Improved":
        rec = f"The improvement in {category} appears effective, though {p_neg} negative mention(s) remain. Keep monitoring weekly telemetry and resolve residual edge cases."
    elif outcome == "Partially Improved":
        rec = f"{category} shows modest progress ({b_neg} -> {p_neg} negative reports). Continue iteration and check remaining critical/high-severity feedback."
    elif outcome == "Worsened":
        rec = f"Complaints in {category} increased ({b_neg} -> {p_neg} negative reports). Escalate root-cause investigation immediately."
    else:
        rec = f"No meaningful shift detected yet for {category}. Gather more post-fix feedback before closing the decision."

    return {
        "has_comparison": True,
        "category": category,
        "mode": mode,
        "before_total": b_total,
        "after_total": p_total,
        "before_count": b_neg,
        "after_count": p_neg,
        "before_positive": b_pos,
        "after_positive": p_pos,
        "before_critical": b_crit,
        "after_critical": p_crit,
        "before_negative_pct": b_neg_pct,
        "after_negative_pct": p_neg_pct,
        "before_avg_sentiment": b_avg,
        "after_avg_sentiment": p_avg,
        "delta_count": delta_count,
        "delta_pct": delta_pct,
        "sentiment_delta": sentiment_delta,
        "outcome": outcome,
        "summary": (
            f"Negative reports in {category} changed from {b_neg}/{b_total} ({b_neg_pct}%) to "
            f"{p_neg}/{p_total} ({p_neg_pct}%), while average sentiment shifted from {b_avg} to {p_avg} ({outcome})."
        ),
        "recommendation": rec,
        "before_examples": [i.to_dict() for i in baseline[:4]],
        "after_examples": [i.to_dict() for i in postfix[:4]],
    }
