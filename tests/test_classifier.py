import unittest

from review_reply_assistant.classifier import Review, classify, classify_review


class TestSentiment(unittest.TestCase):
    def test_positive_chinese(self):
        result = classify("味道很好吃，服务热情，推荐")
        self.assertEqual(result.sentiment, "positive")
        self.assertGreater(result.sentiment_score, 0)

    def test_negative_chinese(self):
        result = classify("太慢了，菜都凉了，很失望")
        self.assertEqual(result.sentiment, "negative")
        self.assertLess(result.sentiment_score, 0)

    def test_neutral_when_no_hits(self):
        result = classify("今天去了一趟店里")
        self.assertEqual(result.sentiment, "neutral")
        self.assertEqual(result.sentiment_score, 0)

    def test_negation_phrase_not_counted_positive(self):
        result = classify("味道不好")
        self.assertEqual(result.sentiment, "negative")
        self.assertIn("不好", result.negative_hits)
        self.assertNotIn("好", result.positive_hits)

    def test_english_positive(self):
        result = classify("The food was delicious and the staff were friendly")
        self.assertEqual(result.sentiment, "positive")

    def test_english_negative(self):
        result = classify("Terrible service, very slow and dirty")
        self.assertEqual(result.sentiment, "negative")

    def test_rating_boosts_positive(self):
        result = classify("还行吧", rating=5)
        self.assertEqual(result.sentiment, "positive")

    def test_rating_lowers_sentiment(self):
        result = classify("还行吧", rating=1)
        self.assertEqual(result.sentiment, "negative")

    def test_rating_three_is_neutral_adjustment(self):
        result = classify("还行吧", rating=3)
        self.assertEqual(result.sentiment, "neutral")

    def test_invalid_rating_raises(self):
        with self.assertRaises(ValueError):
            classify("不错", rating=6)
        with self.assertRaises(ValueError):
            classify("不错", rating=0)

    def test_empty_text(self):
        result = classify("")
        self.assertEqual(result.sentiment, "neutral")
        self.assertEqual(result.topic, "other")


class TestTopic(unittest.TestCase):
    def test_logistics_topic(self):
        result = classify("快递太慢，包裹三天才到货")
        self.assertEqual(result.topic, "logistics")
        self.assertGreater(result.topic_scores["logistics"], 0)

    def test_taste_topic(self):
        result = classify("口味很好，味道美味")
        self.assertEqual(result.topic, "taste")

    def test_price_topic(self):
        result = classify("价格太贵，性价比低")
        self.assertEqual(result.topic, "price")

    def test_service_topic(self):
        result = classify("服务员态度差，客服敷衍")
        self.assertEqual(result.topic, "service")

    def test_environment_topic(self):
        result = classify("环境干净，装修氛围好")
        self.assertEqual(result.topic, "environment")

    def test_quality_topic(self):
        result = classify("质量差，包装破损")
        self.assertEqual(result.topic, "quality")

    def test_other_topic_when_no_keyword(self):
        result = classify("今天天气不错")
        self.assertEqual(result.topic, "other")
        self.assertEqual(result.topic_hits, ())

    def test_custom_topics(self):
        custom = {"parking": ("停车", "车位"), "wifi": ("无线网", "wifi")}
        result = classify("停车方便，车位很多", topics=custom)
        self.assertEqual(result.topic, "parking")
        self.assertEqual(set(result.topic_scores), {"parking", "wifi"})

    def test_topic_tie_breaks_by_dict_order(self):
        # "贵" (price) and "慢" is sentiment only; use one hit each for
        # logistics (快递) and price (贵): logistics appears first.
        result = classify("快递贵")
        self.assertEqual(result.topic_scores["logistics"], 1)
        self.assertEqual(result.topic_scores["price"], 1)
        self.assertEqual(result.topic, "logistics")

    def test_classify_review_object(self):
        review = Review(review_id="r1", text="很好吃", rating=5)
        result = classify_review(review)
        self.assertEqual(result.sentiment, "positive")
        self.assertEqual(result.topic, "taste")


if __name__ == "__main__":
    unittest.main()
