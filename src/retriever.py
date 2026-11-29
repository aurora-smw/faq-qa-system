from collections import Counter
from dataclasses import dataclass
from math import sqrt
from typing import Dict, List, Optional, Sequence


@dataclass
class SearchResult:
    faq_id: int
    matched_question: str
    answer: str
    score: float
    source: str


class FAQRetriever:
    def __init__(self) -> None:
        self.items: List[Dict] = []
        self.vectors: List[Counter] = []
        self.norms: List[float] = []

    @staticmethod
    def tokenize(text: str) -> List[str]:
        clean = text.strip().lower()
        if not clean:
            return []
        chars = [ch for ch in clean if not ch.isspace()]
        bigrams = [clean[i : i + 2] for i in range(len(clean) - 1) if " " not in clean[i : i + 2]]
        return chars + bigrams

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

    def build_index(self, items: Sequence[Dict]) -> None:
        self.items = list(items)
        self.vectors = [self.vectorize(item["question"]) for item in self.items]
        self.norms = [self.norm(vector) for vector in self.vectors]

    def search(self, user_question: str, top_k: int = 3) -> List[SearchResult]:
        if not self.items:
            raise RuntimeError("Index has not been built.")

        query_vector = self.vectorize(user_question)
        query_norm = self.norm(query_vector)
        scored_items = []
        for item, vector, vector_norm in zip(self.items, self.vectors, self.norms):
            score = self.cosine_similarity(query_vector, vector, query_norm, vector_norm)
            scored_items.append((score, item))

        scored_items.sort(key=lambda pair: pair[0], reverse=True)
        results: List[SearchResult] = []
        for score, item in scored_items[:top_k]:
            results.append(
                SearchResult(
                    faq_id=int(item["faq"]),
                    matched_question=item["question"],
                    answer=item["answer"],
                    score=float(score),
                    source=item["source"],
                )
            )
        return results
