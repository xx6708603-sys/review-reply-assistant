"""Batch processing, statistics and report export.

Reviews can be imported from CSV (flexible headers), processed in one
pass (classify -> draft -> alert -> quality check), and summarised
into distributions, alert rates and response-time suggestions that
export as Markdown, JSON or CSV.
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field
from pathlib import Path

from .alerts import Alert, evaluate_alert
from .classifier import Classification, Review, classify_review
from .generator import Merchant, generate_reply
from .quality import QualityResult, check_reply

_ID_HEADERS = ("id", "review_id", "编号")
_TEXT_HEADERS = ("text", "content", "review", "评论", "内容")
_RATING_HEADERS = ("rating", "stars", "score", "星级", "评分")
_PLATFORM_HEADERS = ("platform", "平台", "来源")


@dataclass(frozen=True)
class ProcessedReview:
    """One review after the full processing pipeline."""

    review: Review
    classification: Classification
    reply: str
    alert: Alert | None
    quality: QualityResult


@dataclass(frozen=True)
class BatchResult:
    """Processed batch plus its aggregate statistics."""

    items: tuple[ProcessedReview, ...]
    stats: dict = field(default_factory=dict)


def _pick(row: dict, headers: tuple[str, ...]) -> str:
    for header in headers:
        value = row.get(header)
        if value is not None and str(value).strip() != "":
            return str(value).strip()
    return ""


def parse_rating(value: str) -> int | None:
    """Parse a rating cell; returns ``None`` when blank or invalid."""
    text = (value or "").strip()
    if not text:
        return None
    try:
        rating = int(float(text))
    except ValueError:
        return None
    return rating if 1 <= rating <= 5 else None


def load_reviews_csv(source: str | Path) -> list[Review]:
    """Load reviews from a CSV file path or a CSV text string.

    Recognised headers (any one per field): id/review_id/编号,
    text/content/review/评论/内容, rating/stars/score/星级/评分,
    platform/平台/来源. Rows without review text are skipped. A
    missing id falls back to ``row-<n>``.
    """
    if isinstance(source, Path):
        text = source.read_text(encoding="utf-8-sig")
    elif isinstance(source, str) and "\n" not in source and Path(source).exists():
        text = Path(source).read_text(encoding="utf-8-sig")
    else:
        text = str(source)
    reader = csv.DictReader(io.StringIO(text))
    reviews: list[Review] = []
    for index, row in enumerate(reader, start=1):
        body = _pick(row, _TEXT_HEADERS)
        if not body:
            continue
        review_id = _pick(row, _ID_HEADERS) or f"row-{index}"
        rating = parse_rating(_pick(row, _RATING_HEADERS))
        platform = _pick(row, _PLATFORM_HEADERS)
        reviews.append(
            Review(review_id=review_id, text=body, rating=rating, platform=platform)
        )
    return reviews


def compute_stats(items: list[ProcessedReview] | tuple[ProcessedReview, ...]) -> dict:
    """Compute aggregate statistics for processed reviews.

    Includes total count, sentiment and topic distributions, alert and
    escalation counts and rates, quality pass rate, average reply
    length, and response-time suggestions (escalations within 2 hours,
    other alerts within 24 hours, routine replies within 48 hours).
    """
    total = len(items)
    sentiment_distribution: dict[str, int] = {"positive": 0, "neutral": 0, "negative": 0}
    topic_distribution: dict[str, int] = {}
    alert_count = 0
    escalation_count = 0
    quality_pass = 0
    needs_human = 0
    reply_length_sum = 0
    for item in items:
        sentiment_distribution[item.classification.sentiment] += 1
        topic_distribution[item.classification.topic] = (
            topic_distribution.get(item.classification.topic, 0) + 1
        )
        if item.alert is not None:
            alert_count += 1
            if item.alert.level == "escalation":
                escalation_count += 1
        if item.quality.passed:
            quality_pass += 1
        if item.quality.needs_human:
            needs_human += 1
        reply_length_sum += len(item.reply)

    def rate(count: int) -> float:
        return round(count / total, 4) if total else 0.0

    return {
        "total": total,
        "sentiment_distribution": sentiment_distribution,
        "topic_distribution": dict(sorted(topic_distribution.items())),
        "alert_count": alert_count,
        "alert_rate": rate(alert_count),
        "escalation_count": escalation_count,
        "escalation_rate": rate(escalation_count),
        "quality_pass_count": quality_pass,
        "quality_pass_rate": rate(quality_pass),
        "needs_human_count": needs_human,
        "average_reply_length": round(reply_length_sum / total, 2) if total else 0.0,
        "response_suggestions": {
            "escalation_hours": 2,
            "warning_hours": 24,
            "routine_hours": 48,
            "summary": (
                "升级预警2小时内由专人处理，普通预警24小时内回复，"
                "常规好评48小时内回复即可。"
            ),
        },
    }


def process_batch(
    reviews: list[Review],
    merchant: Merchant,
    tone: str = "friendly",
) -> BatchResult:
    """Run the full pipeline over a batch of reviews."""
    items: list[ProcessedReview] = []
    for review in reviews:
        classification = classify_review(review)
        reply = generate_reply(classification, merchant, tone=tone)
        alert = evaluate_alert(review, classification)
        quality = check_reply(reply)
        items.append(
            ProcessedReview(
                review=review,
                classification=classification,
                reply=reply,
                alert=alert,
                quality=quality,
            )
        )
    return BatchResult(items=tuple(items), stats=compute_stats(items))


def render_report(stats: dict, fmt: str = "markdown") -> str:
    """Render batch statistics as Markdown, JSON or CSV text."""
    fmt_key = fmt.strip().lower()
    if fmt_key == "json":
        return json.dumps(stats, ensure_ascii=False, indent=2, sort_keys=True)
    if fmt_key == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["metric", "value"])
        for key in (
            "total", "alert_count", "alert_rate", "escalation_count",
            "escalation_rate", "quality_pass_count", "quality_pass_rate",
            "needs_human_count", "average_reply_length",
        ):
            writer.writerow([key, stats.get(key, "")])
        for name, count in stats.get("sentiment_distribution", {}).items():
            writer.writerow([f"sentiment:{name}", count])
        for name, count in stats.get("topic_distribution", {}).items():
            writer.writerow([f"topic:{name}", count])
        return buffer.getvalue()
    if fmt_key == "markdown":
        sentiment = stats.get("sentiment_distribution", {})
        lines = [
            "# 评论回复运营报表",
            "",
            f"- 评论总数：{stats.get('total', 0)}",
            f"- 情感分布：positive={sentiment.get('positive', 0)} "
            f"neutral={sentiment.get('neutral', 0)} negative={sentiment.get('negative', 0)}",
            "- 主题分布："
            + ", ".join(
                f"{name}={count}"
                for name, count in stats.get("topic_distribution", {}).items()
            ),
            f"- 预警数：{stats.get('alert_count', 0)}（预警率 {stats.get('alert_rate', 0)}）",
            f"- 升级预警数：{stats.get('escalation_count', 0)}",
            f"- 回复质检通过：{stats.get('quality_pass_count', 0)}"
            f"（通过率 {stats.get('quality_pass_rate', 0)}）",
            f"- 需人工处理：{stats.get('needs_human_count', 0)}",
            f"- 平均回复长度：{stats.get('average_reply_length', 0)} 字",
            f"- 响应建议：{stats.get('response_suggestions', {}).get('summary', '')}",
        ]
        return "\n".join(lines) + "\n"
    raise ValueError(f"unknown report format {fmt!r}; expected markdown, json or csv")


def export_report(stats: dict, path: str | Path, fmt: str = "markdown") -> Path:
    """Write a rendered report to *path* and return the path."""
    target = Path(path)
    target.write_text(render_report(stats, fmt=fmt), encoding="utf-8")
    return target


def export_processed_csv(items: list[ProcessedReview] | tuple[ProcessedReview, ...],
                         path: str | Path) -> Path:
    """Export per-review processing results to a CSV file."""
    target = Path(path)
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["review_id", "rating", "sentiment", "topic", "alert_level",
             "quality_passed", "needs_human", "reply"]
        )
        for item in items:
            writer.writerow(
                [
                    item.review.review_id,
                    item.review.rating if item.review.rating is not None else "",
                    item.classification.sentiment,
                    item.classification.topic,
                    item.alert.level if item.alert else "",
                    item.quality.passed,
                    item.quality.needs_human,
                    item.reply,
                ]
            )
    return target
