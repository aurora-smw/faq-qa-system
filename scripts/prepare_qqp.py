"""把 GLUE QQP（Quora Question Pairs）转成本地 JSONL，供孪生网络训练/评测使用。

用法：
    python scripts/prepare_qqp.py --out data/external/qqp

数据来源：Hugging Face `nyu-mll/glue` 的 qqp parquet 分片，默认走 hf-mirror.com 镜像。
产物：
    data/external/qqp/train.jsonl  {"q1": ..., "q2": ..., "label": 0|1, "idx": ...}
    data/external/qqp/dev.jsonl    同上
"""

from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
HF_MIRROR = "https://hf-mirror.com/datasets/nyu-mll/glue/resolve/main/qqp"
FILES = {
    "train": "train-00000-of-00001.parquet",
    "dev": "validation-00000-of-00001.parquet",
}


def download(name: str, target: Path) -> None:
    if target.exists() and target.stat().st_size > 1_000_000:
        print("exists:", target)
        return
    url = f"{HF_MIRROR}/{FILES[name]}"
    print("downloading:", url)
    tmp = target.with_suffix(target.suffix + ".part")
    with urllib.request.urlopen(url, timeout=600) as resp, tmp.open("wb") as fh:
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            fh.write(chunk)
    tmp.replace(target)
    print("saved:", target, target.stat().st_size, "bytes")


def convert(parquet_path: Path, out_path: Path) -> int:
    import pyarrow.parquet as pq

    table = pq.read_table(parquet_path)
    cols = {name: table.column(name).to_pylist() for name in ("question1", "question2", "label", "idx")}
    count = 0
    with out_path.open("w", encoding="utf-8", newline="\n") as fh:
        for i, (q1, q2, label, idx) in enumerate(zip(cols["question1"], cols["question2"], cols["label"], cols["idx"])):
            if not q1 or not q2:
                continue
            fh.write(json.dumps({"q1": str(q1), "q2": str(q2), "label": int(label), "idx": int(idx)}, ensure_ascii=False) + "\n")
            count += 1
    print(f"{out_path.name}: {count} rows")
    return count


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="data/external/qqp", help="输出目录")
    args = parser.parse_args()
    out_dir = BASE_DIR / args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in ("train", "dev"):
        parquet = out_dir / f"{name}.parquet"
        download(name, parquet)
        convert(parquet, out_dir / f"{name}.jsonl")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
