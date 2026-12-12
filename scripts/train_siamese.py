"""训练孪生网络句向量模型（字符级 BiLSTM + Attention）。

用法：
    py -3 scripts/train_siamese.py            # 用 data/splits/train.jsonl 训练并保存
    py -3 scripts/train_siamese.py --epochs 60 --seed 42

产物：
    data/models/siamese.pt        模型 + 词表 + 配置
    data/models/siamese_meta.json 训练元信息（用于报告/复现）

评估：
    在验证/测试集上计算“最近邻是否同 FAQ”的 Top-1 命中率，
    并与 TF-IDF 检索基线对比（见 scripts/eval_semantic.py）。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from src.siamese import build_pairs, evaluate, save_model, train_model  # noqa: E402

TRAIN_PATH = BASE_DIR / "data" / "splits" / "train.jsonl"
VAL_PATH = BASE_DIR / "data" / "splits" / "val.jsonl"
TEST_PATH = BASE_DIR / "data" / "splits" / "test.jsonl"
MODEL_PATH = BASE_DIR / "data" / "models" / "siamese.pt"
META_PATH = BASE_DIR / "data" / "models" / "siamese_meta.json"


def load_records(path: Path) -> list:
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        row = json.loads(line)
        records.append({"question": row["text"], "faq": int(row["faq"])})
    return records


def main() -> int:
    parser = argparse.ArgumentParser(description="训练孪生网络句向量模型")
    parser.add_argument("--epochs", type=int, default=120)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--lr", type=float, default=2e-3)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--emb-dim", type=int, default=128)
    parser.add_argument("--hidden-dim", type=int, default=128)
    args = parser.parse_args()

    train = load_records(TRAIN_PATH)
    val = load_records(VAL_PATH)
    test = load_records(TEST_PATH)
    print(f"train={len(train)} val={len(val)} test={len(test)}")

    started = time.perf_counter()
    pairs = build_pairs(train, seed=args.seed)
    print(f"pairs={len(pairs)}")
    model, encoder, meta = train_model(
        pairs,
        val_records=val,
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr,
        seed=args.seed,
        emb_dim=args.emb_dim,
        hidden_dim=args.hidden_dim,
    )
    elapsed = round(time.perf_counter() - started, 2)
    save_model(MODEL_PATH, model, encoder, meta)

    val_metrics = evaluate(model, encoder, val)
    test_metrics = evaluate(model, encoder, test)
    result = {
        **meta,
        "train_seconds": elapsed,
        "val": val_metrics,
        "test": test_metrics,
        "model_bytes": MODEL_PATH.stat().st_size,
    }
    META_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"elapsed_s": elapsed, "val": val_metrics, "test": test_metrics}, ensure_ascii=False))
    print(f"saved {MODEL_PATH} ({result['model_bytes']} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
