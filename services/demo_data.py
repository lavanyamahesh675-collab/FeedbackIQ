"""Clearly-labeled realistic demo datasets for FeedbackIQ hackathon demonstrations.

Batch 1 (baseline): Heavy checkout payment failures + login, performance, delivery, support, billing, feature requests, and positive feedback.
Batch 2 (post_fix): Post-improvement feedback showing fewer payment failures, remaining edge cases, positive reactions, and emerging issues.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone


def _days_ago(days: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days)


def get_batch1_records() -> list[dict]:
    """Initial baseline feedback batch (16 clearly-labeled demo entries)."""
    return [
        {
            "customer_name": "Demo Customer — Aarav S.",
            "channel": "Web Checkout",
            "feedback_date": _days_ago(14),
            "text": "My payment failed three times at checkout using my Visa card and I kept getting a generic timeout error.",
        },
        {
            "customer_name": "Demo Customer — Priya M.",
            "channel": "Mobile App",
            "feedback_date": _days_ago(13),
            "text": "Payment failed again on UPI checkout. Money was deducted temporarily and the order stayed stuck in pending.",
        },
        {
            "customer_name": "Demo Customer — Daniel K.",
            "channel": "Web Checkout",
            "feedback_date": _days_ago(12),
            "text": "Checkout crashed right after submitting payment and I was charged twice! Worst billing experience ever.",
        },
        {
            "customer_name": "Demo Customer — Sneha R.",
            "channel": "Email",
            "feedback_date": _days_ago(12),
            "text": "Payment gateway declined my valid debit card twice before finally working on the third try.",
        },
        {
            "customer_name": "Demo Customer — Rohan T.",
            "channel": "Mobile App",
            "feedback_date": _days_ago(11),
            "text": "Credit card payment keeps throwing HTTP 504 timeout during evening peak hours.",
        },
        {
            "customer_name": "Demo Customer — Meera N.",
            "channel": "Web App",
            "feedback_date": _days_ago(11),
            "text": "The dashboard takes over 8 seconds to load and feels very slow whenever I switch analytics tabs.",
        },
        {
            "customer_name": "Demo Customer — Kabir V.",
            "channel": "Mobile App",
            "feedback_date": _days_ago(10),
            "text": "OTP login codes take 4 minutes to arrive and by the time I enter them the session has expired.",
        },
        {
            "customer_name": "Demo Customer — Ananya D.",
            "channel": "Support Chat",
            "feedback_date": _days_ago(10),
            "text": "Customer support took 26 hours to reply to my urgent ticket and gave an unhelpful copy-paste response.",
        },
        {
            "customer_name": "Demo Customer — Vikram B.",
            "channel": "Email",
            "feedback_date": _days_ago(9),
            "text": "My order delivery was delayed by 3 days with no proactive tracking update from the courier.",
        },
        {
            "customer_name": "Demo Customer — Sarah L.",
            "channel": "Web App",
            "feedback_date": _days_ago(9),
            "text": "Subscription renewal billed me before sending any reminder email and finding the invoice was confusing.",
        },
        {
            "customer_name": "Demo Customer — Arjun P.",
            "channel": "Mobile App",
            "feedback_date": _days_ago(8),
            "text": "Login keeps locking me out after a password reset and I cannot sign in from Safari.",
        },
        {
            "customer_name": "Demo Customer — Divya G.",
            "channel": "Web App",
            "feedback_date": _days_ago(8),
            "text": "Reports page lags and freezes when exporting more than 500 records.",
        },
        {
            "customer_name": "Demo Customer — Lucas W.",
            "channel": "Feature Portal",
            "feedback_date": _days_ago(7),
            "text": "Would love a scheduled weekly CSV export and Slack integration so our product team stays updated automatically.",
        },
        {
            "customer_name": "Demo Customer — Neha C.",
            "channel": "Web App",
            "feedback_date": _days_ago(7),
            "text": "Love the new onboarding checklist! Setup was smooth, intuitive, and took less than five minutes.",
        },
        {
            "customer_name": "Demo Customer — Ethan J.",
            "channel": "Mobile App",
            "feedback_date": _days_ago(6),
            "text": "The mobile layout looks clean and easy to navigate, great job by the design team.",
        },
        {
            "customer_name": "Demo Customer — Pooja H.",
            "channel": "Feature Portal",
            "feedback_date": _days_ago(6),
            "text": "Please add role-based permissions so analysts can view insights without editing product decisions.",
        },
    ]


def get_batch2_records() -> list[dict]:
    """Post-fix follow-up feedback batch (12 clearly-labeled demo entries)."""
    return [
        {
            "customer_name": "Demo Customer — Karan S.",
            "channel": "Web Checkout",
            "feedback_date": _days_ago(4),
            "text": "Checkout payment succeeded on the very first try and felt much faster and smoother than last week!",
        },
        {
            "customer_name": "Demo Customer — Maya P.",
            "channel": "Mobile App",
            "feedback_date": _days_ago(4),
            "text": "Happy to see UPI payments working reliably now without getting stuck in pending status.",
        },
        {
            "customer_name": "Demo Customer — Noah R.",
            "channel": "Web Checkout",
            "feedback_date": _days_ago(3),
            "text": "Card checkout is much better now — instant confirmation receipt and zero timeout errors.",
        },
        {
            "customer_name": "Demo Customer — Ishita K.",
            "channel": "Web Checkout",
            "feedback_date": _days_ago(3),
            "text": "One minor payment failure happened on an international Amex card during retry, had to switch cards.",
        },
        {
            "customer_name": "Demo Customer — Omar F.",
            "channel": "Web App",
            "feedback_date": _days_ago(2),
            "text": "The dashboard is still slow on mobile data when loading historical charts for the full month.",
        },
        {
            "customer_name": "Demo Customer — Tara M.",
            "channel": "Web App",
            "feedback_date": _days_ago(2),
            "text": "Reports still freeze occasionally when filtering large datasets; performance needs more optimization.",
        },
        {
            "customer_name": "Demo Customer — Siddharth L.",
            "channel": "Mobile App",
            "feedback_date": _days_ago(2),
            "text": "Delivery arrived right on time today and tracking notifications were super helpful.",
        },
        {
            "customer_name": "Demo Customer — Elena G.",
            "channel": "Support Chat",
            "feedback_date": _days_ago(1),
            "text": "Support resolved my billing question in 15 minutes today — really friendly and helpful team!",
        },
        {
            "customer_name": "Demo Customer — Rahul D.",
            "channel": "Mobile App",
            "feedback_date": _days_ago(1),
            "text": "Login failed twice on Android after the latest update and OTP verification kept timing out.",
        },
        {
            "customer_name": "Demo Customer — Chloe B.",
            "channel": "Feature Portal",
            "feedback_date": _days_ago(1),
            "text": "Would love an automated weekly digest email summarizing top negative trends and product decisions.",
        },
        {
            "customer_name": "Demo Customer — Harsh A.",
            "channel": "Web Checkout",
            "feedback_date": _days_ago(0),
            "text": "Seamless payment and instant invoice download. Great improvement since last week.",
        },
        {
            "customer_name": "Demo Customer — Zoya N.",
            "channel": "Mobile App",
            "feedback_date": _days_ago(0),
            "text": "OTP login still takes too long on my phone, definitely needs fixing before the next release.",
        },
    ]


def get_demo_decision() -> dict:
    return {
        "related_issue": "Checkout Payment Failures",
        "related_category": "Payments & Checkout",
        "problem_description": "Recurring critical payment failures, HTTP 504 timeouts during peak hours, and duplicate charge complaints were detected in Batch 1 (5 negative checkout reports).",
        "solution_description": "Implemented idempotency keys, automatic gateway failover with exponential backoff retry, upgraded checkout timeout thresholds, and clearer user-facing error states.",
        "priority": "Critical",
        "status": "Implemented",
        "notes": "Demo decision linked to Payments & Checkout before evaluating Batch 2 feedback.",
    }
