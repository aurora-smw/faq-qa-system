"""语义检索通道的单元测试：混合打分、按 FAQ 聚合、异常降级。

不依赖 PyTorch/transformers 的真实模型：用可注入的假语义索引验证逻辑。
"""
import unittest

from src.retriever import FAQRetriever
from src.semantic import SemanticIndex, SiameseEmbedder

ITEMS = [
    {"faq": 1, "question": "如何查询课程成绩？", "answer": "成绩查询答案", "source": "standard"},
    {"faq": 2, "question": "宿舍电费怎么交？", "answer": "电费答案", "source": "standard"},
    {"faq": 3, "question": "图书馆开放时间？", "answer": "图书馆答案", "source": "standard"},
]


class FakeSemantic:
    name = "fake"

    def __init__(self, mapping):
        self.mapping = mapping
        self.calls = []

    def scores(self, question):
        self.calls.append(question)
        return dict(self.mapping)


class HybridRetrievalTest(unittest.TestCase):
    def setUp(self):
        self.retriever = FAQRetriever()
        self.retriever.build_index(ITEMS)

    def test_without_semantic_scores_are_pure_tfidf(self):
        results = self.retriever.search("如何查询课程成绩？", top_k=3)
        self.assertEqual(results[0].retrieval, "tfidf")
        self.assertEqual(results[0].semantic_score, 0.0)
        self.assertAlmostEqual(results[0].score, results[0].tfidf_score)

    def test_hybrid_orders_by_weighted_score(self):
        # 语义分数把 FAQ 2 排到第一
        self.retriever.attach_semantic(FakeSemantic({1: 0.2, 2: 0.95, 3: 0.1}), weight=0.7)
        results = self.retriever.search("如何查询课程成绩？", top_k=3)
        self.assertEqual(results[0].retrieval, "hybrid")
        self.assertEqual(results[0].faq_id, 2)
        expected = 0.7 * 0.95 + 0.3 * results[0].tfidf_score
        self.assertAlmostEqual(results[0].score, expected, places=5)

    def test_weight_is_clamped(self):
        self.retriever.attach_semantic(FakeSemantic({1: 0.5}), weight=5)
        self.assertEqual(self.retriever.semantic_weight, 1.0)
        self.retriever.attach_semantic(FakeSemantic({}), weight=-1)
        self.assertEqual(self.retriever.semantic_weight, 0.0)

    def test_semantic_failure_falls_back_to_tfidf(self):
        class Broken:
            name = "broken"

            def scores(self, question):
                raise RuntimeError("boom")

        self.retriever.attach_semantic(Broken(), weight=0.7)
        results = self.retriever.search("宿舍电费怎么交？", top_k=1)
        self.assertEqual(results[0].retrieval, "tfidf")
        self.assertAlmostEqual(results[0].score, results[0].tfidf_score)


class SemanticIndexTest(unittest.TestCase):
    def test_scores_aggregate_by_faq_using_max(self):
        items = [
            {"faq": 1, "question": "问法A"},
            {"faq": 1, "question": "问法B"},
            {"faq": 2, "question": "问法C"},
        ]

        def embed(texts):
            vectors = {
                "问法A": [1.0, 0.0],
                "问法B": [0.0, 1.0],
                "问法C": [0.5, 0.5],
                "query": [1.0, 0.0],
            }
            return [vectors[text] for text in texts]

        index = SemanticIndex(items, embed, name="fake")
        scores = index.scores("query")
        self.assertAlmostEqual(scores[1], 1.0, places=5)  # 取该 FAQ 下最大相似度
        self.assertGreater(scores[1], scores[2])

    def test_siamese_embedder_delegates_to_encode(self):
        import src.semantic as semantic_module

        calls = {}

        def fake_encode(model, encoder, texts):
            calls["texts"] = list(texts)
            return [[1.0, 0.0]]

        original = semantic_module.encode_texts
        semantic_module.encode_texts = fake_encode
        try:
            embedder = SiameseEmbedder(model=object(), encoder=object())
            self.assertEqual(embedder(["问题"]), [[1.0, 0.0]])
            self.assertEqual(calls["texts"], ["问题"])
        finally:
            semantic_module.encode_texts = original


if __name__ == "__main__":
    unittest.main()
