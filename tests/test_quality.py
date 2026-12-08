import unittest

from review_reply_assistant.quality import check_reply


class TestCheckReply(unittest.TestCase):
    def test_clean_reply_passes(self):
        result = check_reply("感谢您的好评，我们会继续努力，期待再次光临。")
        self.assertTrue(result.passed)
        self.assertEqual(result.issues, ())
        self.assertFalse(result.needs_human)

    def test_banned_word_fails(self):
        result = check_reply("亲，给个五星好评返现哦，感谢支持！")
        self.assertFalse(result.passed)
        self.assertTrue(any(i.startswith("banned_word:") for i in result.issues))

    def test_banned_word_english(self):
        result = check_reply("Please pay for review and we will reward you soon.")
        self.assertFalse(result.passed)

    def test_overpromise_guarantee(self):
        result = check_reply("我们保证下次绝对不会再出现这个问题，请放心。")
        self.assertFalse(result.passed)
        self.assertTrue(any(i.startswith("overpromise:") for i in result.issues))

    def test_overpromise_percentage(self):
        result = check_reply("我们的食材100%新鲜，请您放心品尝。")
        self.assertFalse(result.passed)

    def test_overpromise_english(self):
        result = check_reply("We guarantee it will absolutely never happen again.")
        self.assertFalse(result.passed)

    def test_too_short(self):
        result = check_reply("谢谢")
        self.assertFalse(result.passed)
        self.assertTrue(any(i.startswith("too_short:") for i in result.issues))

    def test_too_long(self):
        result = check_reply("感谢您的支持。" * 50)
        self.assertFalse(result.passed)
        self.assertTrue(any(i.startswith("too_long:") for i in result.issues))

    def test_custom_length_limits(self):
        result = check_reply("谢谢支持", min_length=2, max_length=10)
        self.assertTrue(result.passed)
        self.assertEqual(result.length, 4)

    def test_medical_topic_needs_human(self):
        result = check_reply("您提到的过敏情况建议先到医院就医，我们会配合提供食材信息。")
        self.assertFalse(result.passed)
        self.assertTrue(result.needs_human)
        self.assertTrue(any("sensitive_topic:medical" in i for i in result.issues))

    def test_legal_topic_needs_human(self):
        result = check_reply("关于您提到的诉讼问题，我们会请律师与您沟通处理。")
        self.assertTrue(result.needs_human)
        self.assertTrue(any("sensitive_topic:legal" in i for i in result.issues))

    def test_empty_reply(self):
        result = check_reply("")
        self.assertFalse(result.passed)
        self.assertEqual(result.length, 0)

    def test_custom_banned_words(self):
        result = check_reply("欢迎光临本店，祝您用餐愉快。", banned_words=("光临",))
        self.assertFalse(result.passed)


if __name__ == "__main__":
    unittest.main()
