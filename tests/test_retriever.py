import unittest
from pathlib import Path

from src.data_utils import expand_questions, load_faq
from src.retriever import FAQRetriever


BASE_DIR = Path(__file__).resolve().parents[1]


class RetrieverTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        df = load_faq(BASE_DIR / "data" / "faq_knowledge_base.csv")
        cls.retriever = FAQRetriever()
        cls.retriever.build_index(expand_questions(df))

    def test_exact_question_hits_itself(self):
        result = self.retriever.search("成绩在哪里看？", top_k=3)[0]
        self.assertEqual(result.matched_question, "成绩在哪里看？")
        self.assertAlmostEqual(result.score, 1.0, places=4)

    def test_colloquial_paraphrase_hits_expected_faq(self):
        result = self.retriever.search("成绩去哪看？", top_k=3)[0]
        self.assertEqual(result.matched_question, "成绩在哪里看？")
        self.assertGreaterEqual(result.score, 0.6)

    def test_top3_is_unique_by_faq(self):
        results = self.retriever.search("图书续借怎么办？", top_k=3)
        self.assertEqual(len(results), 3)
        self.assertEqual(len({item.faq_id for item in results}), 3)

    def test_stopwords_are_removed(self):
        tokens = "".join(FAQRetriever.tokenize("请问成绩在哪里看？"))
        self.assertNotIn("请", tokens)
        self.assertNotIn("哪", tokens)

    def test_unrelated_query_stays_low_confidence(self):
        result = self.retriever.search("火星移民怎么申请？", top_k=1)[0]
        self.assertLess(result.score, 0.45)


if __name__ == "__main__":
    unittest.main()
