"""准备中文保险行业 QA 语料（Ddream-ai/InsuranceCorpus）。

公开可获取版本：3,599 条训练 / 189 条验证的「咨询-回复」问答对。
这里把它转成知识库格式，便于用 sentence-BERT / 孪生网络做检索评测；
若拿到更大的中文保险问答对（约 2 万对，如 Chatopera insuranceqa-corpus-zh），
转成 {"q1","q2","label"} 后可直接复用 scripts/train_siamese_qqp.py 训练。

用法：
    python scripts/prepare_insurance_qa.py
产物：
    data/external/insurance_qa/qa.jsonl
"""

from __future__ import annotations

import json
from pathlib import Path

import pyarrow.parquet as pq

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "external" / "insurance_qa"


def main() -> int:
    rows = []
    for split in ("train", "validation"):
        src = DATA_DIR / f"{split}.parquet"
        if not src.exists():
            print(f"缺少 {src}，跳过")
            continue
        table = pq.read_table(src)
        for i in range(table.num_rows):
            q = str(table.column("咨询")[i].as_py() or "").strip()
            a = str(table.column("回复")[i].as_py() or "").strip()
            if q and a:
                rows.append({"split": split, "question": q, "answer": a})
    dst = DATA_DIR / "qa.jsonl"
    with dst.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps({"rows": len(rows), "path": str(dst)}, ensure_ascii=False))
    return 0 if rows else 1


if __name__ == "__main__":
    raise SystemExit(main())
