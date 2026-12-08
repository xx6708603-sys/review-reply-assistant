"""Review Reply Assistant: classify reviews, draft replies, raise alerts."""

from .alerts import Alert, build_alert_list, evaluate_alert, format_alert_list
from .classifier import Classification, Review, classify, classify_review
from .generator import Merchant, generate_reply, normalize_tone
from .quality import QualityResult, check_reply
from .report import (
    BatchResult,
    ProcessedReview,
    compute_stats,
    export_processed_csv,
    export_report,
    load_reviews_csv,
    process_batch,
    render_report,
)

__version__ = "0.1.0"

__all__ = [
    "Alert",
    "BatchResult",
    "Classification",
    "Merchant",
    "ProcessedReview",
    "QualityResult",
    "Review",
    "__version__",
    "build_alert_list",
    "check_reply",
    "classify",
    "classify_review",
    "compute_stats",
    "evaluate_alert",
    "export_processed_csv",
    "export_report",
    "format_alert_list",
    "generate_reply",
    "load_reviews_csv",
    "normalize_tone",
    "process_batch",
    "render_report",
]
