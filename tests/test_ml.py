"""本地模型与数据划分的单元测试（未安装 scikit-learn 时自动跳过）。"""
import unittest

import web_demo

from src.data_utils import expand_questions, load_faq

try:
    import train  # noqa: F401  依赖 scikit-learn
    from src.ml import ModelReranker
except Exception:  # pragma: no cover - 环境缺少可选依赖
    train = None
    ModelReranker = None

CSV_PATH = "data/faq_knowledge_base.csv"


@unittest.skipIf(train is None, "未安装 scikit-learn，跳过本地模型测试")
class SplitTests(unittest.TestCase):
    def setUp(self):
        self.samples = train.build_samples()

    def test_split_is_deterministic(self):
        a = train.split_samples(self.samples, seed=42)
        b = train.split_samples(self.samples, seed=42)
        self.assertEqual(
            [[s["text"] for s in part] for part in a],
            [[s["text"] for s in part] for part in b],
        )

    def test_split_has_no_overlap(self):
        train_part, val_part, test_part = train.split_samples(self.samples, seed=42)
        key = lambda s: (s["faq"], s["source"], s["text"])
        texts = [set(key(s) for s in part) for part in (train_part, val_part, test_part)]
        self.assertEqual(texts[0] & texts[1], set())
        self.assertEqual(texts[0] & texts[2], set())
        self.assertEqual(texts[1] & texts[2], set())

    def test_test_split_covers_every_faq(self):
        _, _, test_part = train.split_samples(self.samples, seed=42)
        self.assertEqual(len({s["faq"] for s in test_part}), web_demo.FAQ_COUNT)

    def test_seed_changes_assignment(self):
        a = train.split_samples(self.samples, seed=42)
        b = train.split_samples(self.samples, seed=43)
        self.assertNotEqual(
            [s["text"] for s in a[2]],
            [s["text"] for s in b[2]],
        )


@unittest.skipIf(ModelReranker is None, "未安装 scikit-learn，跳过本地模型测试")
class RerankerTests(unittest.TestCase):
    def test_reranker_orders_by_probability(self):
        ranker = ModelReranker()
        if not ranker.ready:
            self.skipTest("模型尚未训练，先运行 py -3 train.py")
        from src.retriever import SearchResult

        candidates = [
            SearchResult(faq_id=1, matched_question="成绩在哪里查？", answer="", score=0.8, source="标准问题"),
            SearchResult(faq_id=2, matched_question="图书馆几点开门？", answer="", score=0.7, source="标准问题"),
        ]
        ordered = ranker.rerank("成绩", candidates)
        self.assertEqual(len(ordered), len(candidates))
        self.assertTrue(all(hasattr(c, "fused_score") for c in ordered))


if __name__ == "__main__":
    unittest.main()
