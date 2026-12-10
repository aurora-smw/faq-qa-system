from pathlib import Path
from typing import List, Optional

import pandas as pd

from src.data_utils import expand_questions, load_faq
from src.retriever import FAQRetriever


def build_eval_samples(df: pd.DataFrame) -> list[dict]:
    samples: list[dict] = []
    for _, row in df.iterrows():
        faq_id = int(row["faq"])
        samples.append({"query": row["question"], "faq_id": faq_id, "source": "standard"})
        aliases = str(row["aliases"]).split("|") if pd.notna(row["aliases"]) else []
        for alias in aliases:
            alias = alias.strip()
            if alias:
                samples.append({"query": alias, "faq_id": faq_id, "source": "alias"})
    return samples


def metrics_from_ranks(ranks: List[Optional[int]]) -> dict:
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


def evaluate_retrieval(df: pd.DataFrame) -> dict:
    """留一法评估：排除当前查询本身，避免标准问法/别名直接命中自己。"""
    items = expand_questions(df)
    retriever = FAQRetriever()
    retriever.build_index(items)
    samples = build_eval_samples(df)

    all_ranks: List[Optional[int]] = []
    standard_ranks: List[Optional[int]] = []
    alias_ranks: List[Optional[int]] = []

    for sample in samples:
        results = retriever.search(
            sample["query"],
            top_k=3,
            exclude_question=sample["query"],
        )
        rank = next(
            (index for index, result in enumerate(results, start=1) if result.faq_id == sample["faq_id"]),
            None,
        )
        all_ranks.append(rank)
        if sample["source"] == "standard":
            standard_ranks.append(rank)
        else:
            alias_ranks.append(rank)

    return {
        "eval_method": "leave-one-out",
        "eval_sample_count": len(samples),
        "top1_accuracy": metrics_from_ranks(all_ranks)["top1"],
        "top3_accuracy": metrics_from_ranks(all_ranks)["top3"],
        "mrr": metrics_from_ranks(all_ranks)["mrr"],
        "standard_eval": metrics_from_ranks(standard_ranks),
        "alias_eval": metrics_from_ranks(alias_ranks),
    }


def summarize_knowledge_base(data_path: Path) -> dict:
    df = load_faq(data_path)
    items = expand_questions(df)
    eval_samples = build_eval_samples(df)
    alias_count = sum(1 for item in items if item["source"] == "alias")
    result = {
        "faq_count": len(df),
        "expanded_question_count": len(items),
        "alias_count": alias_count,
        "eval_sample_count": len(eval_samples),
    }
    result.update(evaluate_retrieval(df))
    return result


if __name__ == "__main__":
    base_dir = Path(__file__).resolve().parent
    data_path = base_dir / "data" / "faq_knowledge_base.csv"
    summary = summarize_knowledge_base(data_path)
    print(summary)
