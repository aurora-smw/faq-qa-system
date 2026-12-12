import json
import tempfile
import unittest
from pathlib import Path

import web_demo

TOPIC_KEYS = {"study", "life", "aid", "library", "career", "health"}


class KnowledgeBasePayloadTest(unittest.TestCase):
    def test_payload_covers_every_faq(self):
        payload = web_demo.kb_payload()
        items = payload["items"]
        self.assertEqual(len(items), web_demo.FAQ_COUNT)
        self.assertEqual({item["id"] for item in items}, set(range(1, web_demo.FAQ_COUNT + 1)))
        self.assertEqual(payload["counts"]["faq"], web_demo.FAQ_COUNT)
        self.assertEqual(payload["counts"]["samples"], web_demo.SAMPLE_COUNT)
        self.assertEqual(payload["counts"]["aliases"], web_demo.ALIAS_COUNT)
        for item in items:
            self.assertTrue(item["question"])
            self.assertTrue(item["answer"])
            self.assertIsInstance(item["aliases"], list)

    def test_every_item_has_one_of_six_topics(self):
        payload = web_demo.kb_payload()
        keys = [topic["key"] for topic in payload["topics"]]
        self.assertEqual(set(keys), TOPIC_KEYS)
        for item in payload["items"]:
            self.assertIn(item["topic"], TOPIC_KEYS)
        total = sum(topic["count"] for topic in payload["topics"])
        self.assertEqual(total, web_demo.FAQ_COUNT)
        for topic in payload["topics"]:
            self.assertGreater(topic["count"], 0)
            self.assertTrue(topic["title"])


class TopicPopupTest(unittest.TestCase):
    def test_topic_popup_markup_present(self):
        html = web_demo.render_page()
        self.assertIn('id="topicPopup"', html)
        self.assertIn('id="topicPopupList"', html)
        self.assertIn('class="topic-popup-mask"', html)

    def test_quick_mini_lists_ten_questions(self):
        html = web_demo.render_page()
        self.assertEqual(html.count('class="mini-question"'), 10)
        self.assertEqual(html.count('class="mini-index"'), 10)

    def test_script_opens_popup_and_asks_question(self):
        source = (Path(web_demo.__file__).parent / "web_static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("function openTopicPopup", source)
        self.assertIn("function closeTopicPopup", source)
        self.assertIn("ask(question);", source)
        self.assertIn("[data-popup-dismiss]", source)


class DashboardCurvesTest(unittest.TestCase):
    def test_dashboard_includes_model_curves(self):
        dashboard = web_demo._load_dashboard()
        if not dashboard:
            self.skipTest("先运行 tools/build_eval_dashboard.py 生成评估数据")
        curves = dashboard.get("ml_curves")
        self.assertIsInstance(curves, dict)
        self.assertEqual(len(curves.get("faq_c") or []), 7)
        self.assertGreaterEqual(len(curves.get("learning") or []), 5)
        self.assertEqual(len(curves.get("alpha") or []), 11)
        self.assertIn("splits", curves)
        self.assertGreater(curves["faq_top1"], 0)


class FeedbackStatsTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_feedback = web_demo.FEEDBACK_PATH
        self.feedback_path = Path(self.temp_dir.name) / "feedback.jsonl"
        web_demo.FEEDBACK_PATH = self.feedback_path

    def tearDown(self):
        web_demo.FEEDBACK_PATH = self.original_feedback
        self.temp_dir.cleanup()

    def _write(self, records):
        lines = [json.dumps(record, ensure_ascii=False) for record in records]
        self.feedback_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def test_summary_and_recent_are_newest_first(self):
        self._write([
            {"timestamp": "2026-12-11T10:00:00", "question": "问题一", "matched_question": "成绩", "helpful": True, "answer_origin": "faq"},
            {"timestamp": "2026-12-11T10:01:00", "question": "问题二", "matched_question": "校园卡", "helpful": False, "answer_origin": "faq"},
            {"timestamp": "2026-12-11T10:02:00", "question": "问题三", "matched_question": "图书馆", "helpful": True, "answer_origin": "llm"},
        ])
        stats = web_demo.feedback_stats()
        self.assertEqual(stats["summary"]["total"], 3)
        self.assertEqual(stats["summary"]["helpful"], 2)
        self.assertEqual(stats["summary"]["not_helpful"], 1)
        self.assertAlmostEqual(stats["summary"]["satisfaction_rate"], 0.6667, places=4)
        self.assertEqual([item["question"] for item in stats["recent"]], ["问题三", "问题二", "问题一"])
        self.assertTrue(stats["available"])

    def test_limit_applies_and_empty_file_is_safe(self):
        self._write([
            {"timestamp": "2026-12-11T10:00:00", "question": "问题一", "helpful": True},
            {"timestamp": "2026-12-11T10:01:00", "question": "问题二", "helpful": True},
            {"timestamp": "2026-12-11T10:02:00", "question": "问题三", "helpful": False},
        ])
        stats = web_demo.feedback_stats(limit=2)
        self.assertEqual(len(stats["recent"]), 2)
        self.assertEqual(stats["recent"][0]["question"], "问题三")

        self.feedback_path.unlink()
        empty = web_demo.feedback_stats()
        self.assertEqual(empty["summary"]["total"], 0)
        self.assertEqual(empty["recent"], [])
        self.assertFalse(empty["available"])


if __name__ == "__main__":
    unittest.main()
