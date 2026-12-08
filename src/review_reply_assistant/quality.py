"""Reply quality checks: banned words, overpromises, length, sensitivity.

Every draft should pass :func:`check_reply` before a human sends it.
Banned words (review-buying, off-platform payment bait, abuse) and
overpromise wording ("保证", "绝对", "100%" and friends) fail the
check. Replies touching medical or legal topics are flagged
``needs_human`` so staff handle them personally instead of sending a
template.
"""

from __future__ import annotations

from dataclasses import dataclass, field

BANNED_WORDS: tuple[str, ...] = (
    "好评返现", "刷单", "刷好评", "私下转账", "加微信转账", "删评",
    "改好评", "五星返现", "傻逼", "滚蛋", "爱买不买",
    "fake review", "pay for review",
)

OVERPROMISE_WORDS: tuple[str, ...] = (
    "保证", "绝对", "100%", "百分百", "百分之百", "永不", "彻底解决",
    "包治", "无副作用", "guarantee", "guaranteed", "absolutely",
    "100 percent", "never again",
)

SENSITIVE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "medical": (
        "医院", "医生", "治疗", "药物", "过敏", "食物中毒", "就医",
        "hospital", "doctor", "medical", "allergy", "allergic",
    ),
    "legal": (
        "法律", "律师", "诉讼", "法院", "起诉", "赔偿协议",
        "legal", "lawsuit", "court", "lawyer",
    ),
}


@dataclass(frozen=True)
class QualityResult:
    """Outcome of checking one reply draft."""

    passed: bool
    issues: tuple[str, ...] = field(default_factory=tuple)
    needs_human: bool = False
    length: int = 0


def _find_words(text: str, words: tuple[str, ...]) -> list[str]:
    lowered = (text or "").lower()
    return [w for w in words if w.lower() in lowered]


def check_reply(
    text: str,
    banned_words: tuple[str, ...] = BANNED_WORDS,
    overpromise_words: tuple[str, ...] = OVERPROMISE_WORDS,
    sensitive_keywords: dict[str, tuple[str, ...]] = SENSITIVE_KEYWORDS,
    min_length: int = 8,
    max_length: int = 300,
) -> QualityResult:
    """Check one reply draft.

    Returns a :class:`QualityResult`. ``passed`` is true only when
    there are no issues at all. Sensitive medical/legal content adds
    an issue and sets ``needs_human`` so the reply is routed to staff.
    Length is measured in characters after stripping whitespace.
    """
    body = (text or "").strip()
    length = len(body)
    issues: list[str] = []

    banned_hits = _find_words(body, banned_words)
    if banned_hits:
        issues.append("banned_word:" + ",".join(banned_hits))

    overpromise_hits = _find_words(body, overpromise_words)
    if overpromise_hits:
        issues.append("overpromise:" + ",".join(overpromise_hits))

    if length < min_length:
        issues.append(f"too_short:{length}<{min_length}")
    if length > max_length:
        issues.append(f"too_long:{length}>{max_length}")

    needs_human = False
    for category, keywords in sensitive_keywords.items():
        hits = _find_words(body, tuple(keywords))
        if hits:
            needs_human = True
            issues.append(f"sensitive_topic:{category}:" + ",".join(hits))

    return QualityResult(
        passed=not issues,
        issues=tuple(issues),
        needs_human=needs_human,
        length=length,
    )
