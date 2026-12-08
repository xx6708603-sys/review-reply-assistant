import json
import tempfile
import unittest
from pathlib import Path

from review_reply_assistant.classifier import Review
from review_reply_assistant.generator import Merchant
from review_reply_assistant.report import (
    export_processed_csv,
    export_report,
    load_reviews_csv,
    parse_rating,
    process_batch,
    render_report,
)

MERCHANT = Merchant(name="巷子口面馆", contact="电话 010-55550101",
                    compensation_policy="可免费重做一份")

SAMPLE_CSV = """id,text,rating,platform
r1,味道很好吃服务热情,5,大众点评
r2,快递太慢菜都凉了,1,美团
r3,价格有点贵,3,大众点评
r4,,4,美团
"""


class TestLoadCsv(unittest.TestCase):
    def test_loads_rows_and_skips_empty_text(self):
        reviews = load_reviews_csv(SAMPLE_CSV)
        self.assertEqual(len(reviews), 3)
        self.assertEqual(reviews[0].review_id, "r1")
        self.assertEqual(reviews[0].rating, 5)
        self.assertEqual(reviews[1].platform, "美团")

    def test_chinese_headers(self):
        text = "编号,评论,星级,平台\nx1,很好吃,5,饿了么\n"
        reviews = load_reviews_csv(text)
        self.assertEqual(len(reviews), 1)
        self.assertEqual(reviews[0].review_id, "x1")
        self.assertEqual(reviews[0].rating, 5)

    def test_missing_id_fallback(self):
        text = "text,rating\n很好吃,5\n"
        reviews = load_reviews_csv(text)
        self.assertEqual(reviews[0].review_id, "row-1")

    def test_load_from_file_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "reviews.csv"
            path.write_text(SAMPLE_CSV, encoding="utf-8")
            reviews = load_reviews_csv(path)
            self.assertEqual(len(reviews), 3)

    def test_parse_rating(self):
        self.assertEqual(parse_rating("4"), 4)
        self.assertEqual(parse_rating("4.0"), 4)
        self.assertIsNone(parse_rating(""))
        self.assertIsNone(parse_rating("abc"))
        self.assertIsNone(parse_rating("9"))


class TestProcessBatch(unittest.TestCase):
    def setUp(self):
        self.reviews = [
            Review("r1", "味道很好吃，服务热情", rating=5),
            Review("r2", "快递太慢，要求退款", rating=1),
            Review("r3", "价格有点贵", rating=3),
            Review("r4", "环境干净舒适", rating=4),
        ]
        self.result = process_batch(self.reviews, MERCHANT, tone="friendly")

    def test_items_count_and_fields(self):
        self.assertEqual(len(self.result.items), 4)
        first = self.result.items[0]
        self.assertEqual(first.classification.sentiment, "positive")
        self.assertTrue(first.reply)
        self.assertIsNone(first.alert)
        second = self.result.items[1]
        self.assertIsNotNone(second.alert)
        self.assertEqual(second.alert.level, "escalation")

    def test_stats_distributions(self):
        stats = self.result.stats
        self.assertEqual(stats["total"], 4)
        self.assertEqual(sum(stats["sentiment_distribution"].values()), 4)
        self.assertEqual(sum(stats["topic_distribution"].values()), 4)
        self.assertEqual(stats["sentiment_distribution"]["positive"], 2)
        self.assertEqual(stats["sentiment_distribution"]["negative"], 2)

    def test_stats_alert_rate(self):
        stats = self.result.stats
        self.assertEqual(stats["alert_count"], 2)
        self.assertEqual(stats["alert_rate"], 0.5)
        self.assertEqual(stats["escalation_count"], 1)

    def test_stats_response_suggestions(self):
        suggestions = self.result.stats["response_suggestions"]
        self.assertEqual(suggestions["escalation_hours"], 2)
        self.assertEqual(suggestions["warning_hours"], 24)
        self.assertEqual(suggestions["routine_hours"], 48)

    def test_empty_batch_stats(self):
        result = process_batch([], MERCHANT)
        self.assertEqual(result.stats["total"], 0)
        self.assertEqual(result.stats["alert_rate"], 0.0)
        self.assertEqual(result.stats["average_reply_length"], 0.0)


class TestRenderAndExport(unittest.TestCase):
    def setUp(self):
        reviews = [Review("r1", "很好吃", rating=5), Review("r2", "太慢了", rating=1)]
        self.result = process_batch(reviews, MERCHANT)

    def test_render_markdown(self):
        text = render_report(self.result.stats, fmt="markdown")
        self.assertIn("# 评论回复运营报表", text)
        self.assertIn("评论总数：2", text)
        self.assertIn("预警率", text)

    def test_render_json_roundtrip(self):
        text = render_report(self.result.stats, fmt="json")
        data = json.loads(text)
        self.assertEqual(data["total"], 2)

    def test_render_csv(self):
        text = render_report(self.result.stats, fmt="csv")
        self.assertIn("metric,value", text)
        self.assertIn("total,2", text)

    def test_render_unknown_format_raises(self):
        with self.assertRaises(ValueError):
            render_report(self.result.stats, fmt="xml")

    def test_export_report_writes_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = export_report(self.result.stats, Path(tmp) / "report.md")
            self.assertTrue(path.exists())
            self.assertIn("评论总数", path.read_text(encoding="utf-8"))

    def test_export_processed_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = export_processed_csv(self.result.items, Path(tmp) / "out.csv")
            content = path.read_text(encoding="utf-8")
            self.assertIn("review_id,rating,sentiment", content)
            self.assertIn("r1", content)
            self.assertIn("positive", content)


if __name__ == "__main__":
    unittest.main()
