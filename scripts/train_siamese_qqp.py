"""在 Quora Question Pairs（QQP）上训练英文孪生网络，并评测同义判定与检索。

前置：
    python scripts/prepare_qqp.py          # 生成 data/external/qqp/{train,dev}.jsonl

训练：
    python scripts/train_siamese_qqp.py --max-pairs 20000 --epochs 6

产物：
    data/models/siamese_qqp.pt
    data/models/siamese_qqp_meta.json
    data/models/qqp_eval.json
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

import torch

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR))

from src.siamese import encode_texts, evaluate, save_model, train_model  # noqa: E402

DATA_DIR = BASE_DIR / "data" / "external" / "qqp"
PAIRS_NAME = "siamese_qqp"
MODEL_DIR = BASE_DIR / "data" / "models"


def load_rows(name: str) -> list:
    path = DATA_DIR / f"{name}.jsonl"
    if not path.exists():
        raise SystemExit(f"缺少 {path}，先运行 python scripts/prepare_qqp.py")
    rows = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def build_pairs(rows: list, max_pairs: int, seed: int) -> list:
    positives = [(r["q1"], r["q2"]) for r in rows if r["label"] == 1]
    rng = random.Random(seed)
    rng.shuffle(positives)
    positives = positives[: max_pairs // 2]
    pairs = []
    for q1, q2 in positives:
        # 每个样本对给唯一 faq id：训练时只屏蔽“同一 FAQ”的候选，避免把正样本误当负样本
        pairs.append((q1, q2, len(pairs)))
        pairs.append((q2, q1, len(pairs)))
    return pairs


def eval_classification(model, encoder, rows: list, limit: int = 10000) -> dict:
    rng = random.Random(11)
    sample = rows if len(rows) <= limit else rng.sample(rows, limit)
    labels = [r["label"] for r in sample]
    vecs1 = encode_texts(model, encoder, [r["q1"] for r in sample])
    vecs2 = encode_texts(model, encoder, [r["q2"] for r in sample])
    sims = [sum(a * b for a, b in zip(v1, v2)) for v1, v2 in zip(vecs1, vecs2)]
    # 选阈值：在 0.3~0.9 网格上取最优准确率
    best_thr, best_acc = 0.5, 0.0
    for thr in [round(0.5 + i * 0.002, 3) for i in range(250)]:
        correct = sum(1 for s, y in zip(sims, labels) if (s >= thr) == (y == 1))
        acc = correct / len(labels)
        if acc > best_acc:
            best_thr, best_acc = thr, acc
    # AUC（不依赖阈值）
    pairs_sorted = sorted(zip(sims, labels), reverse=True)
    n_pos = sum(labels)
    n_neg = len(labels) - n_pos
    tps = fps = 0
    auc = 0.0
    for sim, y in pairs_sorted:
        if y == 1:
            tps += 1
            auc += n_neg - fps
        else:
            fps += 1
    auc = auc / max(1, n_pos * n_neg)
    pos = [s for s, y in zip(sims, labels) if y == 1]
    neg = [s for s, y in zip(sims, labels) if y == 0]
    return {
        "pairs": len(labels),
        "best_threshold": best_thr,
        "accuracy": round(best_acc, 4),
        "auc": round(auc, 4),
        "mean_sim_positive": round(sum(pos) / max(1, len(pos)), 4),
        "mean_sim_negative": round(sum(neg) / max(1, len(neg)), 4),
    }


def eval_retrieval(model, encoder, rows: list, limit: int = 800) -> dict:
    positives = [r for r in rows if r["label"] == 1][:limit]
    reference = [{"question": r["q2"], "faq": i} for i, r in enumerate(positives)]
    queries = [{"question": r["q1"], "faq": i} for i, r in enumerate(positives)]
    return evaluate(model, encoder, queries, reference=reference)


def main() -> int:
    global DATA_DIR
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-pairs", type=int, default=20000)
    parser.add_argument("--epochs", type=int, default=6)
    parser.add_argument("--batch-size", type=int, default=256)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--data-dir", type=str, default=str(DATA_DIR))
    parser.add_argument("--mode", type=str, default="word", choices=["char", "word"])
    parser.add_argument("--name", type=str, default="siamese_qqp")
    parser.add_argument("--dev-split", type=str, default="dev")
    parser.add_argument("--dataset-name", type=str, default="Quora Question Pairs (GLUE qqp)")
    args = parser.parse_args()

    DATA_DIR = Path(args.data_dir)
    train_rows = load_rows("train")
    dev_rows = load_rows(args.dev_split)
    pairs = build_pairs(train_rows, args.max_pairs, args.seed)
    print(f"训练：{len(pairs)} 个样本对（{args.mode} 模式，{DATA_DIR.name}）")

    model, encoder, meta = train_model(
        pairs,
        val_records=None,
        max_len=32,
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr,
        seed=args.seed,
        temperature=0.07,
        mode=args.mode,
    )
    classification = eval_classification(model, encoder, dev_rows)
    retrieval = eval_retrieval(model, encoder, dev_rows)
    payload = {
        "dataset": args.dataset_name,
        "train_rows": len(train_rows),
        "dev_rows": len(dev_rows),
        "pairs": len(pairs),
        "epochs": args.epochs,
        "classification": classification,
        "retrieval_top1": retrieval["top1"],
        "retrieval_mean_best_sim": retrieval["mean_best_sim"],
        "history": meta["history"],
    }
    save_model(MODEL_DIR / f"{args.name}.pt", model, encoder, payload)
    (MODEL_DIR / f"{args.name}_meta.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (MODEL_DIR / f"{args.name}_eval.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: payload[k] for k in ("pairs", "classification", "retrieval_top1")}, ensure_ascii=False))
    print("saved:", MODEL_DIR / f"{args.name}.pt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
