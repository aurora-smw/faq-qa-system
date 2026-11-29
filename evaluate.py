from pathlib import Path

import pandas as pd

from src.data_utils import expand_questions, load_faq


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


def summarize_knowledge_base(data_path: Path) -> dict:
    df = load_faq(data_path)
    items = expand_questions(df)
    eval_samples = build_eval_samples(df)
    alias_count = sum(1 for item in items if item["source"] == "alias")
    return {
        "faq_count": len(df),
        "expanded_question_count": len(items),
        "alias_count": alias_count,
        "eval_sample_count": len(eval_samples),
    }


if __name__ == "__main__":
    base_dir = Path(__file__).resolve().parent
    data_path = base_dir / "data" / "faq_knowledge_base.csv"
    summary = summarize_knowledge_base(data_path)
    print(summary)
