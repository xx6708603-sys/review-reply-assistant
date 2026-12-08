"""Rule + dictionary based sentiment and topic classification.

Zero-dependency, deterministic classification for Chinese and English
customer reviews. Sentiment is scored by counting positive and negative
dictionary hits (negative phrases are matched first and masked so that
``不好`` is not also counted as the positive word ``好``), with an
optional star-rating adjustment. Topics are scored the same way and the
highest-scoring topic wins; ties break by dictionary order so results
are stable across runs.
"""

from __future__ import annotations

from dataclasses import dataclass, field

POSITIVE_WORDS: tuple[str, ...] = (
    "好吃", "美味", "满意", "喜欢", "推荐", "棒", "优秀", "出色", "新鲜",
    "实惠", "划算", "热情", "周到", "干净", "舒适", "快速", "及时", "好",
    "赞", "超值", "惊喜", "回购", "五星", "满分",
    "delicious", "excellent", "great", "good", "love", "loved", "perfect",
    "amazing", "fresh", "friendly", "fast", "recommend", "satisfied",
    "tasty", "wonderful", "best",
)

NEGATIVE_WORDS: tuple[str, ...] = (
    "不好", "不满意", "差评", "难吃", "失望", "糟糕", "太慢", "很慢",
    "破损", "损坏", "脏", "贵", "坑", "骗", "投诉", "退款", "变质",
    "过期", "冷了", "凉了", "不新鲜", "不舒服", "态度差", "敷衍", "漏发", "少发", "错发",
    "差", "慢", "烂", "恶心", "愤怒", "生气", "再也不",
    "terrible", "bad", "awful", "horrible", "slow", "dirty", "broken",
    "disappointed", "worst", "expensive", "rude", "cold", "stale",
    "complaint", "refund",
)

DEFAULT_TOPICS: dict[str, tuple[str, ...]] = {
    "logistics": (
        "物流", "快递", "配送", "发货", "到货", "运输", "包裹", "送餐",
        "外卖", "骑手", "delivery", "shipping", "courier", "arrived",
    ),
    "quality": (
        "质量", "破损", "损坏", "做工", "材质", "变质", "过期", "新鲜",
        "quality", "broken", "damaged", "material", "stale",
    ),
    "price": (
        "价格", "价钱", "贵", "便宜", "实惠", "划算", "性价比", "收费",
        "price", "expensive", "cheap", "value", "cost",
    ),
    "service": (
        "服务", "态度", "客服", "热情", "敷衍", "店员", "服务员", "老板",
        "service", "staff", "rude", "friendly",
    ),
    "taste": (
        "口味", "好吃", "难吃", "味道", "美味", "口感", "咸", "辣", "甜",
        "taste", "delicious", "tasty", "flavor", "flavour",
    ),
    "environment": (
        "环境", "干净", "脏", "装修", "氛围", "卫生", "座位", "排队",
        "environment", "clean", "dirty", "atmosphere",
    ),
}

TOPIC_LABELS: dict[str, str] = {
    "logistics": "物流配送",
    "quality": "产品质量",
    "price": "价格",
    "service": "服务态度",
    "taste": "口味",
    "environment": "环境卫生",
    "other": "其他",
}


@dataclass(frozen=True)
class Classification:
    """Result of classifying one review."""

    sentiment: str  # "positive" | "neutral" | "negative"
    sentiment_score: int
    topic: str
    topic_scores: dict[str, int] = field(default_factory=dict)
    positive_hits: tuple[str, ...] = ()
    negative_hits: tuple[str, ...] = ()
    topic_hits: tuple[str, ...] = ()


@dataclass(frozen=True)
class Review:
    """One customer review."""

    review_id: str
    text: str
    rating: int | None = None
    platform: str = ""


def _count_hits(text: str, words: tuple[str, ...]) -> tuple[int, list[str], str]:
    """Count word hits in *text*, returning (count, hits, masked_text).

    Longer words are matched first and their spans are blanked out in
    the masked text so shorter words inside them are not double counted.
    """
    masked = text
    hits: list[str] = []
    for word in sorted(words, key=len, reverse=True):
        if not word:
            continue
        start = 0
        while True:
            idx = masked.find(word, start)
            if idx < 0:
                break
            hits.append(word)
            masked = masked[:idx] + " " * len(word) + masked[idx + len(word):]
            start = idx + len(word)
    return len(hits), hits, masked


def classify(
    text: str,
    rating: int | None = None,
    topics: dict[str, tuple[str, ...]] | None = None,
) -> Classification:
    """Classify one review text into sentiment and topic.

    Args:
        text: Review body (Chinese, English, or mixed).
        rating: Optional star rating 1-5. Ratings >= 4 add +1 to the
            sentiment score, ratings <= 2 add -1.
        topics: Optional custom topic dictionary replacing the default
            topic set. Keys are topic names, values are keyword tuples.

    Returns:
        A :class:`Classification`. Empty text classifies as neutral /
        other with score 0 (rating adjustment still applies).
    """
    if rating is not None and not 1 <= rating <= 5:
        raise ValueError(f"rating must be between 1 and 5, got {rating}")
    lowered = (text or "").lower()
    neg_count, neg_hits, masked = _count_hits(lowered, NEGATIVE_WORDS)
    pos_count, pos_hits, _ = _count_hits(masked, POSITIVE_WORDS)
    score = pos_count - neg_count
    if rating is not None:
        if rating >= 4:
            score += 1
        elif rating <= 2:
            score -= 1
    if score > 0:
        sentiment = "positive"
    elif score < 0:
        sentiment = "negative"
    else:
        sentiment = "neutral"

    topic_dict = topics if topics is not None else DEFAULT_TOPICS
    topic_scores: dict[str, int] = {}
    best_topic = "other"
    best_hits: list[str] = []
    best_score = 0
    for topic_name, keywords in topic_dict.items():
        count, hits, _ = _count_hits(lowered, tuple(keywords))
        topic_scores[topic_name] = count
        if count > best_score:
            best_score = count
            best_topic = topic_name
            best_hits = hits
    return Classification(
        sentiment=sentiment,
        sentiment_score=score,
        topic=best_topic,
        topic_scores=topic_scores,
        positive_hits=tuple(pos_hits),
        negative_hits=tuple(neg_hits),
        topic_hits=tuple(best_hits),
    )


def classify_review(
    review: Review,
    topics: dict[str, tuple[str, ...]] | None = None,
) -> Classification:
    """Classify a :class:`Review` object."""
    return classify(review.text, rating=review.rating, topics=topics)
