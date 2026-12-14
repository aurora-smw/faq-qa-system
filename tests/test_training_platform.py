import copy
import time
import unittest

from pathlib import Path

import web_demo
from src.training_platform import PLATFORM, STAGE_DEFS, _mark_stage, _new_stages

SPLIT_FILES = [Path("data/splits") / f"{name}.jsonl" for name in ("train", "val", "test")]
# set_split 会同时改写 metrics.json，测试结束要一并恢复，避免污染工作区
SNAPSHOT_FILES = SPLIT_FILES + [Path("data/models/metrics.json")]

try:
    import sklearn  # noqa: F401

    HAS_SKLEARN = True
except Exception:  # noqa: BLE001
    HAS_SKLEARN = False


class TrainingDatasetTest(unittest.TestCase):
    def setUp(self):
        # 测试会改写划分文件与 metrics.json，结束后按字节恢复原内容（train.py 的划分统计）
        snapshot = {path: path.read_bytes() for path in SNAPSHOT_FILES if path.exists()}
        self.addCleanup(self._restore_splits, snapshot)

    @staticmethod
    def _restore_splits(snapshot):
        for path, payload in snapshot.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)

    def test_dataset_splits_cover_all_samples(self):
        data = PLATFORM.snapshot()["dataset"]
        self.assertEqual(data["samples"], web_demo.SAMPLE_COUNT)
        self.assertEqual(data["faq"], web_demo.FAQ_COUNT)
        self.assertEqual(sum(data["splits"].values()), web_demo.SAMPLE_COUNT)
        self.assertGreaterEqual(data["splits"]["train"], 1)
        self.assertGreaterEqual(data["splits"]["val"], 1)
        self.assertGreaterEqual(data["splits"]["test"], 1)
        self.assertEqual(len(data["topics"]), 6)

    def test_set_split_rebuilds_counts(self):
        result = PLATFORM.set_split({"train": 0.6, "val": 0.2, "test": 0.2}, 7)
        self.assertTrue(result["ok"])
        data = PLATFORM.snapshot()["dataset"]
        self.assertEqual(sum(data["splits"].values()), web_demo.SAMPLE_COUNT)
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

    def test_predict_returns_answer_for_matched_faq(self):
        from src.data_utils import load_faq
        from src.training_platform import trainer

        result = PLATFORM.predict("图书馆借的书可以续借吗？")
        self.assertTrue(result["ok"])
        self.assertTrue(result["answer"])
        self.assertEqual(result["answer"], result["top3"][0]["answer"])
        self.assertTrue(all(row["answer"] for row in result["top3"]))
        df = load_faq(trainer.DATA_PATH)
        expected = str(df[df["faq"] == result["matched_faq"]].iloc[0]["answer"])
        self.assertEqual(result["answer"], expected)

    def test_predict_empty_question_is_rejected(self):
        result = PLATFORM.predict("")
        self.assertFalse(result["ok"])


class TrainingStageTest(unittest.TestCase):
    def test_new_stages_cover_all_defs_in_order(self):
        stages = _new_stages()
        self.assertEqual([row["key"] for row in stages], [key for key, _ in STAGE_DEFS])
        self.assertTrue(all(row["status"] == "pending" for row in stages))

    def test_mark_stage_updates_matching_row_only(self):
        stages = _new_stages()
        _mark_stage(stages, "scan", "active", "候选 2/7")
        row = {item["key"]: item for item in stages}
        self.assertEqual(row["scan"]["status"], "active")
        self.assertEqual(row["scan"]["detail"], "候选 2/7")
        self.assertEqual(row["prepare"]["status"], "pending")
        _mark_stage(stages, "scan", "done", "最佳 C=2")
        self.assertEqual(row["scan"]["status"], "done")
        self.assertEqual(row["scan"]["detail"], "最佳 C=2")

    def test_snapshot_exposes_stages(self):
        stages = PLATFORM.snapshot()["stages"]
        self.assertEqual(len(stages), len(STAGE_DEFS))
        self.assertEqual(stages[0]["key"], "prepare")

    def test_finish_done_marks_all_stages(self):
        with PLATFORM._lock:
            state = copy.deepcopy(PLATFORM._state)
        try:
            PLATFORM._started_ts = time.time()
            with PLATFORM._lock:
                PLATFORM._state["status"] = "running"
                PLATFORM._state["running"] = True
                PLATFORM._state["stages"] = _new_stages()
            _mark_stage(PLATFORM._state["stages"], "scan", "active")
            PLATFORM._finish("done", "训练完成")
            for row in PLATFORM._state["stages"]:
                self.assertEqual(row["status"], "done")
            self.assertEqual(PLATFORM._state["progress"], 1.0)
        finally:
            with PLATFORM._lock:
                PLATFORM._state = state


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
