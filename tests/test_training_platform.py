import unittest

from pathlib import Path

from src.training_platform import PLATFORM

SPLIT_FILES = [Path("data/splits") / f"{name}.jsonl" for name in ("train", "val", "test")]

try:
    import sklearn  # noqa: F401

    HAS_SKLEARN = True
except Exception:  # noqa: BLE001
    HAS_SKLEARN = False


class TrainingDatasetTest(unittest.TestCase):
    def setUp(self):
        # 测试会改写划分文件，结束后按字节恢复原内容（train.py 的 187/95/95）
        snapshot = {path: path.read_bytes() for path in SPLIT_FILES}
        self.addCleanup(self._restore_splits, snapshot)

    @staticmethod
    def _restore_splits(snapshot):
        for path, payload in snapshot.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)

    def test_dataset_splits_cover_all_samples(self):
        data = PLATFORM.snapshot()["dataset"]
        self.assertEqual(data["samples"], 377)
        self.assertEqual(data["faq"], 95)
        self.assertEqual(sum(data["splits"].values()), 377)
        self.assertGreaterEqual(data["splits"]["train"], 1)
        self.assertGreaterEqual(data["splits"]["val"], 1)
        self.assertGreaterEqual(data["splits"]["test"], 1)
        self.assertEqual(len(data["topics"]), 6)

    def test_set_split_rebuilds_counts(self):
        result = PLATFORM.set_split({"train": 0.6, "val": 0.2, "test": 0.2}, 7)
        self.assertTrue(result["ok"])
        data = PLATFORM.snapshot()["dataset"]
        self.assertEqual(sum(data["splits"].values()), 377)
        self.assertGreater(data["splits"]["train"], data["splits"]["test"])
        self.assertEqual(data["seed"], 7)

    def test_preview_rows_carry_faq_and_topic(self):
        rows = PLATFORM.snapshot()["dataset"]["preview"]
        self.assertTrue(rows)
        for row in rows:
            self.assertIn("text", row)
            self.assertIn("faq", row)
            self.assertIn(row["source"], ("standard", "alias"))


class TrainingConfigTest(unittest.TestCase):
    def test_options_expose_three_kinds(self):
        options = PLATFORM.options()
        keys = [kind["key"] for kind in options["kinds"]]
        self.assertEqual(keys, ["tfidf_lr", "tfidf_rf", "tfidf_knn"])
        for kind in options["kinds"]:
            self.assertGreaterEqual(len(kind["candidates"]), 2)

    def test_invalid_kind_rejected(self):
        result = PLATFORM.set_config("does-not-exist", 1)
        self.assertFalse(result["ok"])


@unittest.skipUnless(HAS_SKLEARN, "需要 scikit-learn 加载本地模型")
class TrainingPredictTest(unittest.TestCase):
    def test_predict_returns_sorted_top3(self):
        result = PLATFORM.predict("图书馆借的书可以续借吗？")
        self.assertTrue(result["ok"])
        self.assertEqual(len(result["top3"]), 3)
        scores = [row["prob"] for row in result["top3"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertIn(result["topic"], {"教务学习", "校园生活", "资助发展", "图书自习", "就业服务", "心理医疗"})
        self.assertGreaterEqual(result["confidence"], 0.0)
        self.assertLessEqual(result["confidence"], 1.0)

    def test_predict_empty_question_is_rejected(self):
        result = PLATFORM.predict("")
        self.assertFalse(result["ok"])


class TrainingReloadHookTest(unittest.TestCase):
    def test_reload_hook_is_called(self):
        calls = []
        original = PLATFORM._reload_hook
        try:
            PLATFORM.set_reload_hook(lambda: calls.append(1))
            PLATFORM._reload_active_model()
            self.assertEqual(calls, [1])
        finally:
            PLATFORM.set_reload_hook(original)


if __name__ == "__main__":
    unittest.main()
