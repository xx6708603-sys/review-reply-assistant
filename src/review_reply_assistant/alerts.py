"""Negative-review alerts and escalation rules.

A review raises a ``warning`` alert when its star rating is 1-2 or its
sentiment is negative. It is escalated to ``escalation`` when it
contains high-risk keywords (complaints, refunds, food-safety issues
and similar), because those reviews need a human owner quickly.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .classifier import Classification, Review, classify_review

ESCALATION_KEYWORDS: tuple[str, ...] = (
    "投诉", "退款", "食品安全", "食物中毒", "吃坏肚子", "报警", "律师",
    "曝光", "起诉", "315", "消费者协会", "工商局", "卫生局",
    "complaint", "refund", "food poisoning", "lawsuit", "lawyer",
    "report you",
)


@dataclass(frozen=True)
class Alert:
    """One alert raised for a review."""

    review_id: str
    level: str  # "warning" | "escalation"
    reasons: tuple[str, ...] = field(default_factory=tuple)
    sentiment: str = "neutral"
    topic: str = "other"
    rating: int | None = None
    excerpt: str = ""


def find_escalation_keywords(
    text: str,
    keywords: tuple[str, ...] = ESCALATION_KEYWORDS,
) -> tuple[str, ...]:
    """Return the escalation keywords present in *text* (in list order)."""
    lowered = (text or "").lower()
    return tuple(kw for kw in keywords if kw.lower() in lowered)


def evaluate_alert(
    review: Review,
    classification: Classification | None = None,
    escalation_keywords: tuple[str, ...] = ESCALATION_KEYWORDS,
) -> Alert | None:
    """Evaluate one review and return an alert, or ``None`` if calm.

    Escalation keywords take precedence: any hit produces an
    ``escalation`` alert even when the rating and sentiment are fine.
    """
    cls = classification if classification is not None else classify_review(review)
    reasons: list[str] = []
    hits = find_escalation_keywords(review.text, escalation_keywords)
    if hits:
        reasons.append("escalation_keyword:" + ",".join(hits))
    if review.rating is not None and review.rating <= 2:
        reasons.append(f"low_rating:{review.rating}")
    if cls.sentiment == "negative":
        reasons.append("negative_sentiment")
    if not reasons:
        return None
    level = "escalation" if hits else "warning"
    excerpt = (review.text or "").strip()[:60]
    return Alert(
        review_id=review.review_id,
        level=level,
        reasons=tuple(reasons),
        sentiment=cls.sentiment,
        topic=cls.topic,
        rating=review.rating,
        excerpt=excerpt,
    )


def build_alert_list(
    reviews: list[Review],
    escalation_keywords: tuple[str, ...] = ESCALATION_KEYWORDS,
) -> list[Alert]:
    """Build the alert list for a batch of reviews.

    Escalations come first, then warnings; within each level the
    original review order is preserved.
    """
    alerts: list[Alert] = []
    for review in reviews:
        alert = evaluate_alert(review, escalation_keywords=escalation_keywords)
        if alert is not None:
            alerts.append(alert)
    alerts.sort(key=lambda a: 0 if a.level == "escalation" else 1)
    return alerts


def format_alert_list(alerts: list[Alert]) -> str:
    """Render an alert list as plain text, one alert per line."""
    if not alerts:
        return "暂无预警。"
    lines = []
    for alert in alerts:
        rating = alert.rating if alert.rating is not None else "-"
        lines.append(
            f"[{alert.level}] {alert.review_id} rating={rating} "
            f"sentiment={alert.sentiment} topic={alert.topic} "
            f"reasons={';'.join(alert.reasons)} excerpt={alert.excerpt}"
        )
    return "\n".join(lines)
