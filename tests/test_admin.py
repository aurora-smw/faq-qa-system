import tempfile
import unittest
from pathlib import Path

import web_demo


class AdminAuditTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_audit = web_demo.AUDIT_PATH
        self.original_pending = web_demo.PENDING_PATH
        web_demo.AUDIT_PATH = Path(self.temp_dir.name) / "audit.jsonl"
        web_demo.PENDING_PATH = Path(self.temp_dir.name) / "pending.json"

    def tearDown(self):
        web_demo.AUDIT_PATH = self.original_audit
        web_demo.PENDING_PATH = self.original_pending
        self.temp_dir.cleanup()

    def test_audit_summary_is_newest_first(self):
        web_demo.audit_event("import", {"accepted": 2})
        web_demo.audit_event("review", {"action": "approve"})
        items = web_demo.audit_summary()
        self.assertEqual([item["action"] for item in items], ["review", "import"])
        self.assertEqual(items[0]["detail"]["action"], "approve")

    def test_import_goes_to_pending_and_deduplicates(self):
        result = web_demo._import_csv("question,answer\n测试问题,测试答案\n测试问题,测试答案")
        self.assertEqual(result["received"], 2)
        self.assertEqual(result["accepted"], 1)
        self.assertEqual(result["duplicates"], 1)
        self.assertEqual(len(web_demo._load_pending()), 1)


if __name__ == "__main__":
    unittest.main()
