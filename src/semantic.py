"""语义检索索引：把 FAQ 问法编码成句向量，用余弦相似度做语义匹配。

两种后端
1. 孪生网络（默认，``data/models/siamese.pt``）：字符级 BiLSTM+Attention 双塔，
   由 ``scripts/train_siamese.py`` 训练，纯 CPU 推理。
2. sentence-BERT 类预训练模型（可选，``FAQ_SBERT_MODEL`` 指向本地目录）：
   需要 ``transformers`` 且模型已下载到本地，不可用时自动跳过，不影响孪生通道。

检索时按 faq 聚合取最大值，并与 TF-IDF 字面分数加权混合：
``final = weight * semantic + (1 - weight) * tfidf``，weight 由 ``FAQ_SEMANTIC_WEIGHT`` 控制。
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np

from src.siamese import CharEncoder, SiameseEncoder, encode_texts, load_model

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_PATH = BASE_DIR / "data" / "models" / "siamese.pt"
DEFAULT_SBERT_DIR = BASE_DIR / "data" / "models" / "bge-small-zh"


class SemanticIndex:
    def __init__(self, items: Sequence[dict], embedder, name: str = "siamese") -> None:
        self.items = list(items)
        self.embedder = embedder
        self.name = name
        self.faq_ids = np.array([int(item["faq"]) for item in self.items], dtype=np.int64)
        texts = [item["question"] for item in self.items]
        vectors = np.asarray(embedder(texts), dtype=np.float32)
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        self.matrix = vectors / norms

    def scores(self, question: str) -> Dict[int, float]:
        """返回 faq_id -> 语义相似度（0~1，按 faq 取最大）。"""
        query = np.asarray(self.embedder([question]), dtype=np.float32)
        norm = np.linalg.norm(query)
        if norm == 0:
            return {int(faq): 0.0 for faq in np.unique(self.faq_ids)}
        query = query / norm
        sims = (self.matrix @ query[0]).astype(np.float64)
        best: Dict[int, float] = {}
        for faq, sim in zip(self.faq_ids.tolist(), sims.tolist()):
            value = max(0.0, min(1.0, (sim + 1.0) / 2.0))
            if faq not in best or value > best[faq]:
                best[faq] = value
        return best

    def search(self, question: str, top_k: int = 3) -> List[tuple]:
        scored = sorted(self.scores(question).items(), key=lambda pair: pair[1], reverse=True)
        return scored[:top_k]


class SiameseEmbedder:
    def __init__(self, model: SiameseEncoder, encoder: CharEncoder) -> None:
        self.model = model
        self.encoder = encoder

    def __call__(self, texts: Sequence[str]) -> List[List[float]]:
        return encode_texts(self.model, self.encoder, list(texts))


class BertEmbedder:
    """sentence-BERT 类模型：平均池化 + L2 归一化。"""

    def __init__(self, model_dir: Path) -> None:
        import torch
        from transformers import AutoModel, AutoTokenizer

        self._torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(str(model_dir))
        self.model = AutoModel.from_pretrained(str(model_dir))
        self.model.eval()

    def __call__(self, texts: Sequence[str]) -> List[List[float]]:
        torch = self._torch
        batch = self.tokenizer(list(texts), padding=True, truncation=True, max_length=64, return_tensors="pt")
        with torch.no_grad():
            hidden = self.model(**batch).last_hidden_state
        mask = batch["attention_mask"].unsqueeze(-1).float()
        pooled = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1e-6)
        pooled = torch.nn.functional.normalize(pooled, dim=-1)
        return pooled.tolist()


def load_semantic_index(items: Sequence[dict], model_path: Optional[Path] = None) -> Optional[SemanticIndex]:
    """按优先级加载语义索引：sentence-BERT（预训练，效果最好）-> 自训孪生网络 -> 放弃。

    可用 ``FAQ_SBERT_MODEL`` 指定其它本地句向量模型目录；``FAQ_SEMANTIC_BACKEND=siamese``
    可强制走自训孪生网络（对照实验用）。
    """
    backend = os.environ.get("FAQ_SEMANTIC_BACKEND", "").strip().lower()
    sbert_dir = Path(os.environ.get("FAQ_SBERT_MODEL") or DEFAULT_SBERT_DIR)
    if backend != "siamese" and sbert_dir.exists():
        try:
            return SemanticIndex(items, BertEmbedder(sbert_dir), name="sbert")
        except Exception as exc:  # 缺少 transformers/模型损坏时降级
            print(f"[semantic] sentence-BERT 加载失败，尝试孪生网络：{exc}")
    path = Path(model_path or DEFAULT_MODEL_PATH)
    if backend != "sbert" and path.exists():
        try:
            model, encoder, _ = load_model(path)
            return SemanticIndex(items, SiameseEmbedder(model, encoder), name="siamese")
        except Exception as exc:
            print(f"[semantic] 孪生模型加载失败，跳过语义通道：{exc}")
    return None


def hybrid_weight() -> float:
    try:
        value = float(os.environ.get("FAQ_SEMANTIC_WEIGHT", "0.7"))
    except ValueError:
        value = 0.7
    return max(0.0, min(1.0, value))
