"""Randomised cross-checks: classification consistency and brute-force stats.

Random reviews are built from space-separated English tokens that are
exact dictionary entries with no substring overlap, so an independent
brute-force counter in this file must agree with the classifier.
"""

import random
import unittest

from review_reply_assistant.classifier import Review, classify
from review_reply_assistant.generator import Merchant
from review_reply_assistant.report import process_batch

POSITIVE_TOKENS = ["excellent", "great", "perfect", "amazing", "wonderful", "best"]
NEGATIVE_TOKENS = ["terrible", "awful", "horrible", "worst", "disappointed"]
TOPIC_TOKENS = {
    "logistics": ["delivery", "shipping", "courier"],
    "quality": ["quality", "material"],
    "price": ["price", "cheap", "cost"],
    "service": ["service", "staff"],
    "taste": ["taste", "flavor"],
    "environment": ["environment", "atmosphere", "clean"],
}
FILLER_TOKENS = ["today", "visit", "shop", "again", "overall", "note"]

MERCHANT = Merchant(name="Test Shop", contact="010-55550101",
                    compensation_policy="free replacement")


def brute_force(text, rating):
    tokens = text.split()
    pos = sum(1 for t in tokens if t in POSITIVE_TOKENS)
    neg = sum(1 for t in tokens if t in NEGATIVE_TOKENS)
    score = pos - neg
    if rating is not None:
        if rating >= 4:
            score += 1
        elif rating <= 2:
            score -= 1
    sentiment = "positive" if score > 0 else "negative" if score < 0 else "neutral"
    topic_scores = {}
    best_topic, best_score = "other", 0
    for topic, words in TOPIC_TOKENS.items():
        count = sum(1 for t in tokens if t in words)
        topic_scores[topic] = count
        if count > best_score:
            best_score, best_topic = count, topic
    return sentiment, score, best_topic, topic_scores


def random_review(rng, index):
    tokens = []
    tokens += [rng.choice(POSITIVE_TOKENS) for _ in range(rng.randint(0, 3))]
    tokens += [rng.choice(NEGATIVE_TOKENS) for _ in range(rng.randint(0, 3))]
    for words in TOPIC_TOKENS.values():
        tokens += [rng.choice(words) for _ in range(rng.randint(0, 2))]
    tokens += [rng.choice(FILLER_TOKENS) for _ in range(rng.randint(0, 3))]
    rng.shuffle(tokens)
    rating = rng.choice([None, 1, 2, 3, 4, 5])
    return Review(review_id=f"rand-{index}", text=" ".join(tokens), rating=rating)


class TestRandomClassificationConsistency(unittest.TestCase):
    def test_classification_matches_brute_force(self):
        rng = random.Random(20261208)
        for index in range(200):
            review = random_review(rng, index)
            expected = brute_force(review.text, review.rating)
            result = classify(review.text, rating=review.rating)
            self.assertEqual(result.sentiment, expected[0], review.text)
            self.assertEqual(result.sentiment_score, expected[1], review.text)
            self.assertEqual(result.topic, expected[2], review.text)
            for topic, count in expected[3].items():
                self.assertEqual(result.topic_scores[topic], count, review.text)

    def test_repeated_classification_is_identical(self):
        rng = random.Random(42)
        for index in range(100):
            review = random_review(rng, index)
            first = classify(review.text, rating=review.rating)
            second = classify(review.text, rating=review.rating)
            self.assertEqual(first, second)

    def test_batch_order_does_not_change_per_review_result(self):
        rng = random.Random(7)
        reviews = [random_review(rng, i) for i in range(50)]
        forward = {r.review_id: classify(r.text, rating=r.rating) for r in reviews}
        shuffled = reviews[:]
        rng.shuffle(shuffled)
        backward = {r.review_id: classify(r.text, rating=r.rating) for r in shuffled}
        self.assertEqual(forward, backward)


class TestRandomBatchStatsBruteForce(unittest.TestCase):
    def test_stats_match_brute_force_count(self):
        rng = random.Random(99)
        reviews = [random_review(rng, i) for i in range(120)]
        result = process_batch(reviews, MERCHANT, tone="friendly")
        stats = result.stats

        brute_sentiment = {"positive": 0, "neutral": 0, "negative": 0}
        brute_topics = {}
        brute_alerts = 0
        brute_escalations = 0
        brute_quality_pass = 0
        brute_length = 0
        for item in result.items:
            brute_sentiment[item.classification.sentiment] += 1
            brute_topics[item.classification.topic] = (
                brute_topics.get(item.classification.topic, 0) + 1
            )
            if item.alert is not None:
                brute_alerts += 1
                if item.alert.level == "escalation":
                    brute_escalations += 1
            if item.quality.passed:
                brute_quality_pass += 1
            brute_length += len(item.reply)

        self.assertEqual(stats["total"], 120)
        self.assertEqual(stats["sentiment_distribution"], brute_sentiment)
        self.assertEqual(stats["topic_distribution"], dict(sorted(brute_topics.items())))
        self.assertEqual(stats["alert_count"], brute_alerts)
        self.assertEqual(stats["escalation_count"], brute_escalations)
        self.assertAlmostEqual(stats["alert_rate"], round(brute_alerts / 120, 4))
        self.assertEqual(stats["quality_pass_count"], brute_quality_pass)
        self.assertAlmostEqual(
            stats["average_reply_length"], round(brute_length / 120, 2)
        )

    def test_alert_rule_matches_brute_force_rule(self):
        rng = random.Random(1234)
        reviews = [random_review(rng, i) for i in range(120)]
        result = process_batch(reviews, MERCHANT)
        for item in result.items:
            should_alert = (
                (item.review.rating is not None and item.review.rating <= 2)
                or item.classification.sentiment == "negative"
            )
            # Random texts contain no escalation keywords, so alert
            # presence must follow exactly the rating/sentiment rule.
            self.assertEqual(item.alert is not None, should_alert, item.review.text)
            if item.alert is not None:
                self.assertEqual(item.alert.level, "warning")


if __name__ == "__main__":
    unittest.main()
