from pathlib import Path
from typing import Dict, List, Union

import pandas as pd


def load_faq(csv_path: Union[str, Path]) -> pd.DataFrame:
    """Load FAQ knowledge base from CSV."""
    df = pd.read_csv(csv_path)
    required_columns = {"faq", "question", "answer", "aliases"}
    missing = required_columns - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {missing}")
    return df


def expand_questions(df: pd.DataFrame) -> List[Dict]:
    """Expand standard questions and alias questions into one list."""
    items: List[Dict] = []
    for _, row in df.iterrows():
        items.append(
            {
                "faq": row["faq"],
                "question": row["question"],
                "answer": row["answer"],
                "source": "standard",
            }
        )
        aliases = str(row["aliases"]).split("|") if pd.notna(row["aliases"]) else []
        for alias in aliases:
            alias = alias.strip()
            if alias:
                items.append(
                    {
                        "faq": row["faq"],
                        "question": alias,
                        "answer": row["answer"],
                        "source": "alias",
                    }
                )
    return items
