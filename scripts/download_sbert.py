"""下载中文 sentence-BERT 类句向量模型（BGE small zh）到 data/models/bge-small-zh。

用法：
    py -3 scripts/download_sbert.py
    HF_ENDPOINT=https://hf-mirror.com py -3 scripts/download_sbert.py   # 国内镜像

说明：
    - 模型约 100 MB，不纳入 Git（.gitignore 已排除），首次使用前运行本脚本。
    - 下载完成后，Web Demo 启动时自动优先使用该模型做语义检索。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
TARGET_DIR = BASE_DIR / "data" / "models" / "bge-small-zh"
MODEL_NAME = os.environ.get("FAQ_SBERT_NAME", "BAAI/bge-small-zh-v1.5")


def main() -> int:
    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        print("缺少 sentence-transformers，请先执行：")
        print("  py -3 -m pip install -r requirements-ml.txt --index-url https://pypi.tuna.tsinghua.edu.cn/simple")
        return 1
    print(f"下载 {MODEL_NAME} -> {TARGET_DIR}")
    model = SentenceTransformer(MODEL_NAME, cache_folder=str(BASE_DIR / "data" / "models" / "hf-cache"))
    model.save(str(TARGET_DIR))
    print(f"完成，模型已保存到 {TARGET_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
