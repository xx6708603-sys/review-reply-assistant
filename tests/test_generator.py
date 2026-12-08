import unittest

from review_reply_assistant.classifier import classify
from review_reply_assistant.generator import Merchant, generate_reply, normalize_tone
from review_reply_assistant.quality import check_reply

MERCHANT = Merchant(
    name="巷子口面馆",
    contact="电话 010-55550101",
    compensation_policy="可免费重做一份或退还餐费",
)


class TestGenerateReply(unittest.TestCase):
    def test_positive_friendly_contains_shop_name(self):
        cls = classify("味道很好吃，推荐", rating=5)
        reply = generate_reply(cls, MERCHANT, tone="friendly")
        self.assertIn("巷子口面馆", reply)
        self.assertIn("好评", reply)

    def test_negative_injects_compensation_and_contact(self):
        cls = classify("快递太慢，菜凉了", rating=1)
        reply = generate_reply(cls, MERCHANT, tone="formal")
        self.assertIn("可免费重做一份或退还餐费", reply)
        self.assertIn("010-55550101", reply)
        self.assertIn("抱歉", reply)

    def test_topic_line_matches_topic(self):
        cls = classify("价格太贵了", rating=2)
        reply = generate_reply(cls, MERCHANT, tone="friendly")
        self.assertIn("价格", reply)

    def test_positive_reply_does_not_call_it_a_problem(self):
        cls = classify("味道很好吃，口味美味", rating=5)
        reply = generate_reply(cls, MERCHANT, tone="friendly")
        self.assertIn("口味", reply)
        self.assertNotIn("问题", reply)

    def test_concise_is_shorter_than_formal(self):
        cls = classify("服务态度差", rating=2)
        formal = generate_reply(cls, MERCHANT, tone="formal")
        concise = generate_reply(cls, MERCHANT, tone="concise")
        self.assertLess(len(concise), len(formal))

    def test_chinese_tone_aliases(self):
        cls = classify("很好吃", rating=5)
        self.assertEqual(
            generate_reply(cls, MERCHANT, tone="亲切"),
            generate_reply(cls, MERCHANT, tone="friendly"),
        )
        self.assertEqual(normalize_tone("正式"), "formal")
        self.assertEqual(normalize_tone("简洁"), "concise")

    def test_unknown_tone_raises(self):
        cls = classify("很好吃")
        with self.assertRaises(ValueError):
            generate_reply(cls, MERCHANT, tone="angry")

    def test_no_raw_placeholders_when_merchant_sparse(self):
        cls = classify("太慢了，失望", rating=1)
        reply = generate_reply(cls, Merchant(name="小店"), tone="friendly")
        self.assertNotIn("{", reply)
        self.assertNotIn("}", reply)
        self.assertIn("店内前台", reply)

    def test_neutral_reply_mentions_feedback(self):
        cls = classify("今天去了一趟", rating=3)
        reply = generate_reply(cls, MERCHANT, tone="formal")
        self.assertIn("意见", reply)

    def test_all_tones_pass_quality_check(self):
        for text, rating in [("很好吃，推荐", 5), ("还行", 3), ("太慢，失望", 1)]:
            cls = classify(text, rating=rating)
            for tone in ("formal", "friendly", "concise"):
                reply = generate_reply(cls, MERCHANT, tone=tone)
                result = check_reply(reply)
                self.assertTrue(result.passed, f"{tone}/{text}: {result.issues}")

    def test_generation_is_deterministic(self):
        cls = classify("环境干净，服务热情", rating=5)
        first = generate_reply(cls, MERCHANT, tone="friendly")
        second = generate_reply(cls, MERCHANT, tone="friendly")
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
