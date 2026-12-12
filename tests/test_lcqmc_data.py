"""指定数据集（LCQMC / 保险 QA）的转换产物测试。

数据文件放在 data/external/ 下，不入库；没有数据时跳过。
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LCQMC = ROOT / "data" / "external" / "lcqmc" / "train.jsonl"
INSURANCE = ROOT / "data" / "external" / "insurance_qa" / "qa.jsonl"


class LcqmcDataTest(unittest.TestCase):
    @unittest.skipUnless(LCQMC.exists(), "缺少 LCQMC 数据（运行 scripts/prepare_lcqmc.py 后启用）")
    def test_lcqmc_pairs_have_label(self):
        with LCQMC.open(encoding="utf-8") as fh:
            row = json.loads(fh.readline())
        self.assertEqual(set(row) >= {"q1", "q2", "label"}, True)
        self.assertIn(row["label"], (0, 1))
        self.assertTrue(row["q1"] and row["q2"])

    @unittest.skipUnless(INSURANCE.exists(), "缺少保险 QA 数据（运行 scripts/prepare_insurance_qa.py 后启用）")
    def test_insurance_qa_shape(self):
        with INSURANCE.open(encoding="utf-8") as fh:
            row = json.loads(fh.readline())
        self.assertIn(row.get("split"), {"train", "validation"})
        self.assertTrue(row["question"] and row["answer"])


if __name__ == "__main__":
    unittest.main()
