"""训练孪生网络句向量（字符级 BiLSTM + Attention，InfoNCE，纯 CPU）。

数据扩充策略：
    - 训练池用 train + val 两个划分，test 只用于最终评估；
    - 每个锚点取同 FAQ 的 3 条其他问法作正样本；
    - 每个锚点再用同义改写规则生成 2 条正样本（去前缀、疑问词/动词替换）；
    - 训练时锚点做字符随机丢弃增强，批内其他 FAQ 作负样本（默认 batch 128）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from src.siamese import build_pairs, evaluate, save_model, train_model  # noqa: E402

SPLIT_DIR = BASE_DIR / "data" / "splits"
MODEL_PATH = BASE_DIR / "data" / "models" / "siamese.pt"
META_PATH = BASE_DIR / "data" / "models" / "siamese_meta.json"


def load_split(name: str) -> list:
    path = SPLIT_DIR / f"{name}.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [{"question": row["text"], "faq": row["faq"], "topic": row.get("topic", "")} for row in rows]


def load_faq_index() -> list:
    import csv

    rows = []
    with (BASE_DIR / "data" / "faq_knowledge_base.csv").open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            rows.append({"question": row["question"], "faq": int(row["faq"])})
    return rows


def main() -> int:
    train_records = load_split("train")
    val_records = load_split("val")
    test_records = load_split("test")
    faq_index = load_faq_index()
    pool = train_records + val_records  # 训练池用 train+val，test 只做最终评估
    pairs = build_pairs(pool, seed=7, positives_per_anchor=3, paraphrase_rounds=2)
    print(f"训练池 {len(pool)} 条问法 -> {len(pairs)} 个正样本对（3 正样本 + 2 改写）")
    model, encoder, meta = train_model(
        pairs,
        val_records=None,
        epochs=60,
        batch_size=128,
        lr=2e-3,
        seed=7,
        temperature=0.07,
    )
    val_metrics = evaluate(model, encoder, val_records, reference=faq_index)
    test_metrics = evaluate(model, encoder, test_records, reference=faq_index)
    meta.update(
        {
            "train_pool": len(pool),
            "reference": f"train+val split ({len(pool)} questions)",
            "pairs": len(pairs),
            "positives_per_anchor": 3,
            "paraphrase_rounds": 2,
            "val_top1_in_training_pool": val_metrics["top1"],
            "test_top1": test_metrics["top1"],
            "test_mean_best_sim": test_metrics["mean_best_sim"],
            "index": f"{len(faq_index)} standard FAQ questions",
        }
    )
    save_model(MODEL_PATH, model, encoder, meta)
    META_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: meta[k] for k in ("pairs", "train_pool", "epochs_run", "best_epoch", "best_val_top1", "test_top1")}, ensure_ascii=False))
    print("saved:", MODEL_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
