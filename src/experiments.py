"""Offline retrieval experiments used by the evaluation dashboard.

The production retriever is intentionally simple: character IDF + cosine.
This module rebuilds a few comparable variants so the dashboard can show
why that choice was made instead of hard-coding numbers in the UI.
"""
import json
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from math import log, sqrt
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd

from src.data_utils import expand_questions
from src.normalizer import normalize_question
from src.retriever import FAQRetriever, STOPWORDS


def build_eval_samples(df: pd.DataFrame) -> List[Dict]:
    samples: List[Dict] = []
    for _, row in df.iterrows():
        faq_id = int(row["faq"])
        samples.append({"query": row["question"], "faq_id": faq_id, "source": "standard"})
        aliases = str(row["aliases"]).split("|") if pd.notna(row["aliases"]) else []
        for alias in aliases:
            alias = alias.strip()
            if alias:
                samples.append({"query": alias, "faq_id": faq_id, "source": "alias"})
    return samples


def metrics_from_ranks(ranks: List[Optional[int]]) -> Dict:
    total = len(ranks)
    if total == 0:
        return {"count": 0, "top1": 0.0, "top3": 0.0, "mrr": 0.0}
    top1 = sum(1 for rank in ranks if rank == 1) / total
    top3 = sum(1 for rank in ranks if rank is not None and rank <= 3) / total
    mrr = sum(1.0 / rank for rank in ranks if rank is not None) / total
    return {
        "count": total,
        "top1": round(top1, 4),
        "top3": round(top3, 4),
        "mrr": round(mrr, 4),
    }


@dataclass
class VariantResult:
    faq_id: int
    question: str
    score: float
    source: str


class VariantRetriever:
    def __init__(self, strategy: str) -> None:
        self.strategy = strategy
        self.items: List[Dict] = []
        self.vectors: List[Counter] = []
        self.norms: List[float] = []
        self.lengths: List[int] = []
        self.idf: Dict[str, float] = {}
        self.avg_length = 1.0

    def tokenize(self, text: str) -> List[str]:
        clean = normalize_question(text)
        for word in STOPWORDS:
            clean = clean.replace(word, "")
        if self.strategy in {"char_bigram_idf"}:
            return list(clean) + ["b:" + clean[i:i + 2] for i in range(len(clean) - 1)]
        return list(clean)

    def build(self, items: Sequence[Dict]) -> None:
        self.items = list(items)
        document_frequency: Counter = Counter()
        for item in self.items:
            document_frequency.update(set(self.tokenize(item["question"])))
        total = len(self.items)
        self.idf = {
            token: log((total + 1) / (frequency + 1)) + 1.0
            for token, frequency in document_frequency.items()
        }
        self.vectors = [Counter(self.tokenize(item["question"])) for item in self.items]
        self.lengths = [sum(vector.values()) for vector in self.vectors]
        self.avg_length = sum(self.lengths) / len(self.lengths) if self.lengths else 1.0
        self.norms = []
        for vector in self.vectors:
            weighted = self.weighted(vector)
            self.norms.append(sqrt(sum(value * value for value in weighted.values())))

    def weighted(self, vector: Counter) -> Counter:
        if self.strategy == "char_count":
            return vector
        if self.strategy == "char_bigram_idf":
            return Counter({
                token: count * self.idf.get(token, 1.0) * (0.3 if token.startswith("b:") else 1.0)
                for token, count in vector.items()
            })
        return Counter({token: count * self.idf.get(token, 1.0) for token, count in vector.items()})

    def search(self, query: str, exclude_question: Optional[str] = None, top_k: int = 3, exclude_faq_id: Optional[int] = None) -> List[VariantResult]:
        query_counts = Counter(self.tokenize(query))
        if not query_counts:
            return []
        def excluded(item: Dict) -> bool:
            return (exclude_faq_id is not None and int(item["faq"]) == exclude_faq_id) or (
                exclude_question is not None and item["question"] == exclude_question
            )
        if self.strategy == "bm25":
            query_terms = [token for token in query_counts if token in self.idf]
            best: Dict[int, Tuple[float, Dict]] = {}
            k1, b = 2.0, 0.75
            for item, vector, length in zip(self.items, self.vectors, self.lengths):
                if excluded(item):
                    continue
                score = 0.0
                for token in query_terms:
                    tf = vector.get(token, 0)
                    if not tf:
                        continue
                    denominator = tf + k1 * (1 - b + b * length / self.avg_length)
                    score += self.idf[token] * tf * (k1 + 1) / denominator
                faq_id = int(item["faq"])
                current = best.get(faq_id)
                if current is None or score > current[0]:
                    best[faq_id] = (score, item)
            return [
                VariantResult(int(item["faq"]), item["question"], float(score), item["source"])
                for score, item in sorted(best.values(), key=lambda pair: pair[0], reverse=True)[:top_k]
            ]

        query_vector = self.weighted(query_counts)
        query_norm = sqrt(sum(value * value for value in query_vector.values()))
        if query_norm == 0:
            return []
        query_terms = set(query_vector)
        best = {}
        for item, vector, vector_norm in zip(self.items, self.vectors, self.norms):
            if vector_norm == 0 or excluded(item):
                continue
            weighted = self.weighted(vector)
            common = query_terms & set(weighted)
            dot = sum(query_vector[token] * weighted[token] for token in common)
            score = dot / (query_norm * vector_norm)
            faq_id = int(item["faq"])
            current = best.get(faq_id)
            if current is None or score > current[0]:
                best[faq_id] = (score, item)
        return [
            VariantResult(int(item["faq"]), item["question"], float(score), item["source"])
            for score, item in sorted(best.values(), key=lambda pair: pair[0], reverse=True)[:top_k]
        ]


def _rank_for_sample(retriever, sample: Dict) -> Optional[int]:
    results = retriever.search(sample["query"], exclude_question=sample["query"], top_k=3)
    return next((index for index, result in enumerate(results, start=1) if result.faq_id == sample["faq_id"]), None)


def _evaluate_variant(items: Sequence[Dict], samples: Sequence[Dict], strategy: str) -> Dict:
    retriever = VariantRetriever(strategy)
    retriever.build(items)
    all_ranks = []
    for sample in samples:
        all_ranks.append(_rank_for_sample(retriever, sample))
    return metrics_from_ranks(all_ranks)


def _evaluate_production(df: pd.DataFrame) -> Tuple[Dict, Dict, Dict]:
    items = expand_questions(df)
    retriever = FAQRetriever()
    retriever.build_index(items)
    samples = build_eval_samples(df)
    all_ranks: List[Optional[int]] = []
    standard_ranks: List[Optional[int]] = []
    alias_ranks: List[Optional[int]] = []
    buckets = {
        "high": {"label": "高置信 ≥ 0.75", "total": 0, "correct": 0},
        "mid": {"label": "可参考 0.45–0.75", "total": 0, "correct": 0},
        "low": {"label": "低置信 < 0.45", "total": 0, "correct": 0},
    }
    for sample in samples:
        results = retriever.search(sample["query"], top_k=3, exclude_question=sample["query"])
        rank = next((i for i, result in enumerate(results, start=1) if result.faq_id == sample["faq_id"]), None)
        all_ranks.append(rank)
        (standard_ranks if sample["source"] == "standard" else alias_ranks).append(rank)
        top_score = results[0].score if results else 0.0
        bucket = "high" if top_score >= 0.75 else ("mid" if top_score >= 0.45 else "low")
        buckets[bucket]["total"] += 1
        if rank == 1:
            buckets[bucket]["correct"] += 1
    for bucket in buckets.values():
        bucket["accuracy"] = round(bucket["correct"] / bucket["total"], 4) if bucket["total"] else 0.0
    overall = metrics_from_ranks(all_ranks)
    return overall, metrics_from_ranks(standard_ranks), metrics_from_ranks(alias_ranks), list(buckets.values())


def _load_model_curves() -> Optional[Dict]:
    """读取 train.py 生成的模型曲线（未训练时返回 None）。"""
    path = Path(__file__).resolve().parents[1] / "data" / "models" / "metrics.json"
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    curves = raw.get("curves") or {}
    return {
        "splits": raw.get("splits"),
        "faq_c": curves.get("faq_c") or [],
        "learning": curves.get("learning") or [],
        "alpha": curves.get("alpha") or [],
        "faq_top1": ((raw.get("faq_classifier") or {}).get("test") or {}).get("top1"),
        "faq_top3": ((raw.get("faq_classifier") or {}).get("test") or {}).get("top3"),
        "topic_acc": ((raw.get("topic_classifier") or {}).get("test") or {}).get("accuracy"),
        "alpha_best": (raw.get("rerank") or {}).get("alpha"),
    }


def build_dashboard_payload(df: pd.DataFrame) -> Dict:
    items = expand_questions(df)
    samples = build_eval_samples(df)
    overall, standard, alias, buckets = _evaluate_production(df)
    alias_count = sum(1 for item in items if item.get("source") == "alias")

    method_specs = [
        ("字符计数 + 余弦", "char_count"),
        ("字符 + IDF（当前）", "char_idf"),
        ("字符 + 双字 IDF", "char_bigram_idf"),
        ("字符 + BM25", "bm25"),
    ]
    methods = []
    for label, strategy in method_specs:
        data = _evaluate_variant(items, samples, strategy)
        methods.append({
            "name": label,
            "strategy": strategy,
            "top1": data["top1"],
            "top3": data["top3"],
            "mrr": data["mrr"],
        })

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "dataset": {
            "faq_count": int(len(df)),
            "sample_count": int(len(items)),
            "alias_count": int(alias_count),
            "eval_sample_count": int(len(samples)),
        },
        "overall": overall,
        "standard": standard,
        "alias": alias,
        "confidence_buckets": buckets,
        "methods": methods,
        "method_note": "同一份数据、同一套留一法口径；所有方案共享停用词过滤（如何/怎么/哪里/操作/申请等），排除当前查询本身，并按 FAQ 去重后取 Top-3。",
        "ml_curves": _load_model_curves(),
    }
