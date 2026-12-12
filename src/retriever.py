from collections import Counter
from dataclasses import dataclass
from math import log, sqrt
from typing import Dict, List, Optional, Sequence

from src.normalizer import normalize_question


STOPWORDS = (
    "如何", "怎么", "怎样", "哪里", "在哪", "什么", "哪些", "可以", "需要",
    "操作", "流程", "办理", "申请", "查询", "材料", "请问", "一下", "告诉",
    "我", "的", "了", "吗", "呢", "呀", "啊",
)


@dataclass
class SearchResult:
    faq_id: int
    matched_question: str
    answer: str
    score: float
    source: str
    tfidf_score: float = 0.0
    semantic_score: float = 0.0
    retrieval: str = "tfidf"


class FAQRetriever:
    def __init__(self) -> None:
        self.items: List[Dict] = []
        self.vectors: List[Counter] = []
        self.norms: List[float] = []
        self.idf: Dict[str, float] = {}
        self.semantic = None
        self.semantic_weight = 0.5

    @staticmethod
    def tokenize(text: str) -> List[str]:
        clean = normalize_question(text)
        for word in STOPWORDS:
            clean = clean.replace(word, "")
        return list(clean)

    @classmethod
    def vectorize(cls, text: str) -> Counter:
        return Counter(cls.tokenize(text))

    @staticmethod
    def norm(vector: Counter) -> float:
        return sqrt(sum(value * value for value in vector.values()))

    @staticmethod
    def cosine_similarity(left: Counter, right: Counter, left_norm: float, right_norm: float) -> float:
        if left_norm == 0 or right_norm == 0:
            return 0.0
        common = set(left.keys()) & set(right.keys())
        dot = sum(left[token] * right[token] for token in common)
        return dot / (left_norm * right_norm)

    def weighted_vectorize(self, text: str) -> Counter:
        counts = self.vectorize(text)
        return Counter({token: count * self.idf.get(token, 1.0) for token, count in counts.items()})

    def build_index(self, items: Sequence[Dict]) -> None:
        self.items = list(items)
        document_frequency: Counter = Counter()
        for item in self.items:
            document_frequency.update(set(self.tokenize(item["question"])))

        total = len(self.items)
        self.idf = {
            token: log((total + 1) / (frequency + 1)) + 1.0
            for token, frequency in document_frequency.items()
        }
        self.vectors = [self.weighted_vectorize(item["question"]) for item in self.items]
        self.norms = [self.norm(vector) for vector in self.vectors]

    def attach_semantic(self, index, weight: float = 0.5) -> None:
        """挂载语义检索通道（孪生网络/sentence-BERT 句向量索引）。"""
        self.semantic = index
        self.semantic_weight = max(0.0, min(1.0, float(weight)))

    def search(
        self,
        user_question: str,
        top_k: int = 3,
        exclude_question: Optional[str] = None,
        exclude_faq_id: Optional[int] = None,
    ) -> List[SearchResult]:
        if not self.items:
            raise RuntimeError("Index has not been built.")

        query_vector = self.weighted_vectorize(user_question)
        query_norm = self.norm(query_vector)
        semantic_scores: Dict[int, float] = {}
        if self.semantic is not None:
            try:
                semantic_scores = self.semantic.scores(user_question)
            except Exception as exc:  # 语义通道异常时退回纯字面检索
                print(f"[retriever] 语义通道异常，降级为字面检索：{exc}")
                semantic_scores = {}

        best_by_faq: Dict[int, tuple] = {}
        for item, vector, vector_norm in zip(self.items, self.vectors, self.norms):
            faq_id = int(item["faq"])
            if exclude_faq_id is not None and faq_id == exclude_faq_id:
                continue
            if exclude_question is not None and item["question"] == exclude_question:
                continue
            tfidf_score = self.cosine_similarity(query_vector, vector, query_norm, vector_norm)
            semantic_score = float(semantic_scores.get(faq_id, 0.0)) if semantic_scores else 0.0
            if semantic_scores:
                score = self.semantic_weight * semantic_score + (1.0 - self.semantic_weight) * tfidf_score
                retrieval = "hybrid"
            else:
                score = tfidf_score
                retrieval = "tfidf"
            current = best_by_faq.get(faq_id)
            if current is None or score > current[0]:
                best_by_faq[faq_id] = (score, item, tfidf_score, semantic_score, retrieval)

        scored_items = list(best_by_faq.values())
        scored_items.sort(key=lambda pair: pair[0], reverse=True)
        results: List[SearchResult] = []
        for score, item, tfidf_score, semantic_score, retrieval in scored_items[:top_k]:
            results.append(
                SearchResult(
                    faq_id=int(item["faq"]),
                    matched_question=item["question"],
                    answer=item["answer"],
                    score=float(score),
                    source=item["source"],
                    tfidf_score=float(tfidf_score),
                    semantic_score=float(semantic_score),
                    retrieval=retrieval,
                )
            )
        return results
