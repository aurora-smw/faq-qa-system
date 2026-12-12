"""对比评测语义检索三条通道：TF-IDF 字面 / 自训孪生网络 / 预训练 sentence-BERT。

用法：
    py -3 scripts/eval_semantic.py

输出：
    验证集、测试集上的 Top-1 命中率（最近邻是否同 FAQ），
    以及不同混合权重下“字面 + 语义”的 Top-1，写入 data/models/semantic_eval.json。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from src.retriever import FAQRetriever  # noqa: E402
from src.siamese import encode_texts, load_model  # noqa: E402

SPLIT_DIR = BASE_DIR / "data" / "splits"
SIAMESE_PATH = BASE_DIR / "data" / "models" / "siamese.pt"
SBERT_DIR = BASE_DIR / "data" / "models" / "bge-small-zh"
OUT_PATH = BASE_DIR / "data" / "models" / "semantic_eval.json"


def load_split(name: str) -> list:
    rows = []
    for line in (SPLIT_DIR / f"{name}.jsonl").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            row = json.loads(line)
            rows.append({"question": row["text"], "faq": int(row["faq"])})
    return rows


def load_faqs() -> list:
    import csv

    rows = []
    with (BASE_DIR / "data" / "faq_knowledge_base.csv").open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            rows.append({"faq": int(row["faq"]), "question": row["question"], "answer": row["answer"], "source": "standard"})
    return rows


def tfidf_top1(faqs: list, records: list) -> float:
    retriever = FAQRetriever()
    retriever.build_index(faqs)
    hits = 0
    for record in records:
        best = retriever.search(record["question"], top_k=1)[0]
        hits += int(best.faq_id == record["faq"])
    return round(hits / len(records), 4)


def embedding_top1(vectors: np.ndarray, faq_labels: list, records: list, embed) -> float:
    query = np.asarray(embed([record["question"] for record in records]), dtype=np.float32)
    query /= np.linalg.norm(query, axis=1, keepdims=True)
    sims = query @ vectors.T
    hits = 0
    for index, record in enumerate(records):
        per_faq: dict = {}
        for faq, sim in zip(faq_labels, sims[index].tolist()):
            per_faq[faq] = max(per_faq.get(faq, -9.0), sim)
        best_faq = max(per_faq.items(), key=lambda pair: pair[1])[0]
        hits += int(best_faq == record["faq"])
    return round(hits / len(records), 4)


def hybrid_top1(faqs: list, records: list, semantic_fn, weight: float) -> float:
    retriever = FAQRetriever()
    retriever.build_index(faqs)

    class _Index:
        def scores(self, question: str) -> dict:
            return semantic_fn(question)

    retriever.attach_semantic(_Index(), weight)
    hits = 0
    for record in records:
        best = retriever.search(record["question"], top_k=1)[0]
        hits += int(best.faq_id == record["faq"])
    return round(hits / len(records), 4)


def main() -> int:
    faqs = load_faqs()
    val = load_split("val")
    test = load_split("test")

    # 语义索引覆盖全部标准问法，与线上一致
    faq_texts = [item["question"] for item in faqs]
    faq_labels = [item["faq"] for item in faqs]

    result = {"tfidf": {"val": tfidf_top1(faqs, val), "test": tfidf_top1(faqs, test)}}

    # 自训孪生网络
    if SIAMESE_PATH.exists():
        model, encoder, _ = load_model(SIAMESE_PATH)
        embed = lambda texts: encode_texts(model, encoder, texts)  # noqa: E731
        matrix = np.asarray(embed(faq_texts), dtype=np.float32)
        matrix /= np.linalg.norm(matrix, axis=1, keepdims=True)
        result["siamese"] = {
            "val": embedding_top1(matrix, faq_labels, val, embed),
            "test": embedding_top1(matrix, faq_labels, test, embed),
        }
        semantic_fn = lambda question: _max_by_faq(embed([question])[0], matrix, faq_labels)  # noqa: E731
        result["hybrid_siamese"] = {
            str(weight): {
                "val": hybrid_top1(faqs, val, semantic_fn, weight),
                "test": hybrid_top1(faqs, test, semantic_fn, weight),
            }
            for weight in (0.2, 0.3, 0.5)
        }

    # 预训练 sentence-BERT
    if SBERT_DIR.exists():
        from sentence_transformers import SentenceTransformer

        sentence_model = SentenceTransformer(str(SBERT_DIR), device="cpu")
        embed_sbert = lambda texts: sentence_model.encode(list(texts), normalize_embeddings=True).tolist()  # noqa: E731
        matrix = np.asarray(embed_sbert(faq_texts), dtype=np.float32)
        result["sbert"] = {
            "val": embedding_top1(matrix, faq_labels, val, embed_sbert),
            "test": embedding_top1(matrix, faq_labels, test, embed_sbert),
        }
        semantic_fn = lambda question: _max_by_faq(embed_sbert([question])[0], matrix, faq_labels)  # noqa: E731
        result["hybrid_sbert"] = {
            str(weight): {
                "val": hybrid_top1(faqs, val, semantic_fn, weight),
                "test": hybrid_top1(faqs, test, semantic_fn, weight),
            }
            for weight in (0.2, 0.3, 0.5, 0.7)
        }

    OUT_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def _max_by_faq(query_vector: np.ndarray, matrix: np.ndarray, faq_labels: list) -> dict:
    sims = matrix @ query_vector
    best: dict = {}
    for faq, sim in zip(faq_labels, sims.tolist()):
        value = max(0.0, min(1.0, (sim + 1.0) / 2.0))
        if faq not in best or value > best[faq]:
            best[faq] = value
    return best


if __name__ == "__main__":
    raise SystemExit(main())
