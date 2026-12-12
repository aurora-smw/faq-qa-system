"""QQP 数据准备脚本的格式测试（缺少数据时跳过）。"""

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEV = ROOT / "data" / "external" / "qqp" / "dev.jsonl"


class QQPDataTest(unittest.TestCase):
    """检查 prepare_qqp.py 的产物字段与标签分布。"""

    @unittest.skipUnless(DEV.exists(), "未运行 scripts/prepare_qqp.py")
    def test_dev_rows_have_expected_fields(self) -> None:
        rows = [json.loads(line) for line in DEV.open(encoding="utf-8").readlines()[:50]]
        self.assertEqual(len(rows), 50)
        for row in rows:
            self.assertIn("q1", row)
            self.assertIn("q2", row)
            self.assertIn(row["label"], (0, 1))
            self.assertTrue(row["q1"] and row["q2"])


if __name__ == "__main__":
    unittest.main()
