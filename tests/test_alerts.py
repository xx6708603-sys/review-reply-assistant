import unittest

from review_reply_assistant.alerts import (
    build_alert_list,
    evaluate_alert,
    find_escalation_keywords,
    format_alert_list,
)
from review_reply_assistant.classifier import Review


class TestEvaluateAlert(unittest.TestCase):
    def test_low_rating_warns(self):
        alert = evaluate_alert(Review("r1", "一般般", rating=2))
        self.assertIsNotNone(alert)
        self.assertEqual(alert.level, "warning")
        self.assertIn("low_rating:2", alert.reasons)

    def test_negative_sentiment_warns_without_rating(self):
        alert = evaluate_alert(Review("r2", "太慢了，很失望"))
        self.assertIsNotNone(alert)
        self.assertEqual(alert.level, "warning")
        self.assertIn("negative_sentiment", alert.reasons)

    def test_positive_review_no_alert(self):
        alert = evaluate_alert(Review("r3", "很好吃，推荐", rating=5))
        self.assertIsNone(alert)

    def test_neutral_review_no_alert(self):
        alert = evaluate_alert(Review("r4", "今天路过", rating=3))
        self.assertIsNone(alert)

    def test_refund_keyword_escalates(self):
        alert = evaluate_alert(Review("r5", "要求退款", rating=1))
        self.assertEqual(alert.level, "escalation")
        self.assertTrue(any(r.startswith("escalation_keyword:") for r in alert.reasons))

    def test_food_safety_keyword_escalates_even_with_good_rating(self):
        alert = evaluate_alert(Review("r6", "怀疑食品安全有问题", rating=5))
        self.assertEqual(alert.level, "escalation")

    def test_english_escalation_keyword(self):
        alert = evaluate_alert(Review("r7", "I want a refund please", rating=4))
        self.assertEqual(alert.level, "escalation")

    def test_excerpt_truncated_to_60(self):
        alert = evaluate_alert(Review("r8", "差" * 100, rating=1))
        self.assertEqual(len(alert.excerpt), 60)

    def test_find_escalation_keywords_order(self):
        hits = find_escalation_keywords("我要投诉并要求退款")
        self.assertEqual(hits, ("投诉", "退款"))

    def test_custom_escalation_keywords(self):
        alert = evaluate_alert(
            Review("r9", "我要找经理", rating=5),
            escalation_keywords=("经理",),
        )
        self.assertEqual(alert.level, "escalation")


class TestAlertList(unittest.TestCase):
    def test_escalations_sorted_first(self):
        reviews = [
            Review("a", "太慢了", rating=2),
            Review("b", "要求退款", rating=1),
            Review("c", "很好吃", rating=5),
            Review("d", "很失望", rating=1),
        ]
        alerts = build_alert_list(reviews)
        self.assertEqual([a.review_id for a in alerts], ["b", "a", "d"])
        self.assertEqual(alerts[0].level, "escalation")

    def test_empty_batch(self):
        self.assertEqual(build_alert_list([]), [])

    def test_format_alert_list(self):
        alerts = build_alert_list([Review("x", "要求退款", rating=1)])
        text = format_alert_list(alerts)
        self.assertIn("[escalation]", text)
        self.assertIn("x", text)

    def test_format_empty(self):
        self.assertEqual(format_alert_list([]), "暂无预警。")


if __name__ == "__main__":
    unittest.main()
