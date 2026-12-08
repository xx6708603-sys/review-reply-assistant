"""Reply draft generation from sentiment x topic templates.

Drafts are composed deterministically from an opening (by tone and
sentiment), a topic acknowledgement line, and a closing (by tone and
sentiment). Merchant details (shop name, contact, compensation policy)
are injected through ``{shop_name}``, ``{contact}`` and
``{compensation}`` variables. Templates deliberately avoid overpromise
wording such as "保证" or "100%"; the quality module double-checks
every draft anyway.
"""

from __future__ import annotations

from dataclasses import dataclass

from .classifier import TOPIC_LABELS, Classification

TONES = ("formal", "friendly", "concise")

_TONE_ALIASES = {
    "formal": "formal",
    "正式": "formal",
    "friendly": "friendly",
    "亲切": "friendly",
    "concise": "concise",
    "简洁": "concise",
}


@dataclass(frozen=True)
class Merchant:
    """Merchant information injected into reply drafts."""

    name: str
    contact: str = ""
    compensation_policy: str = ""


_OPENINGS: dict[str, dict[str, str]] = {
    "formal": {
        "positive": "尊敬的顾客，感谢您对{shop_name}的支持与认可。",
        "neutral": "尊敬的顾客，感谢您抽出时间留下宝贵意见。",
        "negative": "尊敬的顾客，非常抱歉给您带来不愉快的体验，我们深表歉意。",
    },
    "friendly": {
        "positive": "亲，看到您的好评我们太开心啦，谢谢您喜欢{shop_name}！",
        "neutral": "亲，感谢您的反馈，您的每一条意见我们都会认真看哦。",
        "negative": "亲，真的很抱歉这次让您失望了，先跟您说声对不起。",
    },
    "concise": {
        "positive": "感谢您的好评！",
        "neutral": "感谢您的反馈。",
        "negative": "非常抱歉给您带来不便。",
    },
}

_TOPIC_LINES: dict[str, str] = {
    "logistics": "您提到的物流配送问题我们已记录，会和配送方核对时效并改进打包与出餐顺序。",
    "quality": "您提到的产品质量问题我们已记录，会加强出品前的检查环节。",
    "price": "您提到的价格问题我们已记录，会结合成本与份量再评估定价的合理性。",
    "service": "您提到的服务态度问题我们已记录，会加强对员工的服务培训。",
    "taste": "您提到的口味问题我们已记录，会把您的意见同步给后厨调整配方。",
    "environment": "您提到的环境卫生问题我们已记录，会增加清洁与巡检的频次。",
    "other": "您反馈的问题我们已记录，会认真复盘并改进。",
}

_TOPIC_LINES_POSITIVE: dict[str, str] = {
    "logistics": "您对配送速度的认可我们收到了，会继续保持出餐与配送的节奏。",
    "quality": "您对产品品质的认可我们收到了，会继续把好出品关。",
    "price": "您觉得性价比不错，我们很开心，会继续保持份量与价格的平衡。",
    "service": "您对服务态度的认可我们收到了，会把您的表扬转达给当班同事。",
    "taste": "您喜欢我们的口味，我们很开心，会继续保持配方与火候。",
    "environment": "您对环境卫生的认可我们收到了，会继续保持清洁与巡检。",
    "other": "您的认可我们收到了，会继续努力。",
}

_TOPIC_LINES_POSITIVE_CONCISE: dict[str, str] = {
    "logistics": "配送认可已收到，会继续保持。",
    "quality": "品质认可已收到，会继续把关。",
    "price": "性价比认可已收到，会继续保持。",
    "service": "服务认可已收到，会转达同事。",
    "taste": "口味认可已收到，会继续保持。",
    "environment": "环境认可已收到，会继续保持。",
    "other": "认可已收到，会继续努力。",
}

_TOPIC_LINES_CONCISE: dict[str, str] = {
    "logistics": "物流问题已记录并在改进。",
    "quality": "质量问题已记录并在改进。",
    "price": "价格问题已记录并在评估。",
    "service": "服务问题已记录并在培训改进。",
    "taste": "口味问题已记录并在调整。",
    "environment": "环境问题已记录并在整改。",
    "other": "问题已记录并在改进。",
}

_CLOSINGS: dict[str, dict[str, str]] = {
    "formal": {
        "positive": "我们会继续努力，为您提供更好的产品与服务，期待您的再次光临。",
        "neutral": "如您还有其他建议，欢迎随时与我们联系，联系方式：{contact}。",
        "negative": "为表歉意，我们的补偿政策为：{compensation}。如需进一步处理，请联系我们：{contact}，我们会跟进到底。",
    },
    "friendly": {
        "positive": "我们会继续加油的，期待下次再见啦！",
        "neutral": "有任何想法都可以告诉我们哦，联系方式：{contact}。",
        "negative": "补偿方面：{compensation}。您可以联系我们：{contact}，我们马上帮您处理。",
    },
    "concise": {
        "positive": "期待再次光临。",
        "neutral": "有建议请联系：{contact}。",
        "negative": "补偿：{compensation}。请联系：{contact}。",
    },
}


def normalize_tone(tone: str) -> str:
    """Normalize a tone name (English or Chinese) to its canonical form."""
    key = (tone or "").strip().lower()
    if key in _TONE_ALIASES:
        return _TONE_ALIASES[key]
    if tone in _TONE_ALIASES:
        return _TONE_ALIASES[tone]
    raise ValueError(f"unknown tone {tone!r}; expected one of {TONES} or 正式/亲切/简洁")


def generate_reply(
    classification: Classification,
    merchant: Merchant,
    tone: str = "friendly",
) -> str:
    """Generate a reply draft for a classified review.

    Args:
        classification: Output of :func:`classifier.classify`.
        merchant: Shop name, contact and compensation policy to inject.
        tone: ``formal`` / ``friendly`` / ``concise`` (or 正式/亲切/简洁).

    Returns:
        The filled reply draft text. When contact or compensation
        policy is empty, the corresponding clause falls back to a
        generic phrase so the draft never contains a raw ``{...}``
        placeholder.
    """
    tone_key = normalize_tone(tone)
    sentiment = classification.sentiment
    topic = classification.topic
    variables = {
        "shop_name": merchant.name or "本店",
        "contact": merchant.contact or "店内前台",
        "compensation": merchant.compensation_policy or "可到店沟通处理方案",
        "topic_label": TOPIC_LABELS.get(topic, "其他"),
    }
    opening = _OPENINGS[tone_key][sentiment].format(**variables)
    if sentiment == "positive":
        lines = (
            _TOPIC_LINES_POSITIVE_CONCISE
            if tone_key == "concise"
            else _TOPIC_LINES_POSITIVE
        )
    else:
        lines = _TOPIC_LINES_CONCISE if tone_key == "concise" else _TOPIC_LINES
    topic_line = lines.get(topic, lines["other"])
    closing = _CLOSINGS[tone_key][sentiment].format(**variables)
    return opening + topic_line + closing
