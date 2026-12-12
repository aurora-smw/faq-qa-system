"""把 C-MTEB/LCQMC 的 parquet 转成孪生网络训练用的 JSONL。

LCQMC 是中文问句相似度数据集（238,766 训练对 / 8,802 验证对），
字段 sentence1/sentence2/score(0|1)，与 QQP 的 q1/q2/label 对应。

用法：
    python scripts/prepare_lcqmc.py
产物：
    data/external/lcqmc/train.jsonl
    data/external/lcqmc/validation.jsonl
"""

from __future__ import annotations

import json
from pathlib import Path

import pyarrow.parquet as pq

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "external" / "lcqmc"


def convert(split: str) -> dict:
    src = DATA_DIR / f"{split}.parquet"
    dst = DATA_DIR / f"{split}.jsonl"
    if not src.exists():
        raise SystemExit(f"缺少 {src}，先下载 C-MTEB/LCQMC 的 {split}.parquet")
    table = pq.read_table(src)
    cols = table.column_names
    rows = []
    for i in range(table.num_rows):
        rows.append(
            {
                "q1": str(table.column("sentence1")[i].as_py() or ""),
                "q2": str(table.column("sentence2")[i].as_py() or ""),
                "label": int(table.column("score")[i].as_py() or 0),
            }
        )
    with dst.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {"split": split, "rows": len(rows), "columns": cols, "path": str(dst)}


def main() -> int:
    info = []
    for split in ("train", "validation"):
        try:
            info.append(convert(split))
        except SystemExit as exc:
            print(str(exc))
    for item in info:
        print(json.dumps(item, ensure_ascii=False))
    return 0 if info else 1


if __name__ == "__main__":
    raise SystemExit(main())
