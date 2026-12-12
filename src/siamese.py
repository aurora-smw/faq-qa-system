"""孪生网络句向量模型：字符级 BiLSTM + Attention 双塔。

用途：把一个问题编码成 128 维句向量，用余弦相似度衡量两个问题的语义接近程度，
作为 FAQ 检索的语义通道（与 TF-IDF 词面通道混合排序）。

设计说明
- 字符级输入，不依赖分词；中文 FAQ 场景下字符粒度对同义改写更稳。
- 双塔共享参数（Siamese），用 InfoNCE（批内负样本 + 同 FAQ 遮蔽）训练：
  同 FAQ 的问法互为正值，批内其他 FAQ 的问法为负值，正样本与批内负样本做 softmax。
- 训练时对锚点做字符随机丢弃（span dropout）增强泛化；按验证集 Top-1 早停。
- 纯 CPU 可训练：377 条问法样本、约 100 轮，单机一两分钟量级。
"""
from __future__ import annotations

import copy
import json
import random
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import torch
from torch import nn
import torch.nn.functional as F

from src.normalizer import normalize_question


PAD_ID = 0
UNK = "<unk>"


def build_vocab(texts: Sequence[str], min_count: int = 1) -> Dict[str, int]:
    counter: Dict[str, int] = {}
    for text in texts:
        for ch in normalize_question(text):
            counter[ch] = counter.get(ch, 0) + 1
    vocab = {UNK: 1}
    for ch, count in sorted(counter.items(), key=lambda pair: (-pair[1], pair[0])):
        if count >= min_count and ch not in vocab:
            vocab[ch] = len(vocab)
    return vocab


class CharEncoder:
    """字符级编码器：文本 -> 定长 id 序列 + 掩码。"""

    def __init__(self, vocab: Dict[str, int], max_len: int = 32) -> None:
        self.vocab = dict(vocab)
        self.unk_id = self.vocab.get(UNK, 1)
        self.max_len = max_len

    def encode(self, text: str) -> Tuple[List[int], List[int]]:
        chars = list(normalize_question(text))[: self.max_len]
        ids = [self.vocab.get(ch, self.unk_id) for ch in chars] or [self.unk_id]
        mask = [1] * len(ids)
        while len(ids) < self.max_len:
            ids.append(PAD_ID)
            mask.append(0)
        return ids, mask

    def encode_batch(self, texts: Sequence[str]) -> Tuple[torch.Tensor, torch.Tensor]:
        pairs = [self.encode(text) for text in texts]
        ids = torch.tensor([pair[0] for pair in pairs], dtype=torch.long)
        mask = torch.tensor([pair[1] for pair in pairs], dtype=torch.bool)
        return ids, mask


class SiameseEncoder(nn.Module):
    def __init__(self, vocab_size: int, emb_dim: int = 128, hidden_dim: int = 128, dropout: float = 0.2) -> None:
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, emb_dim, padding_idx=PAD_ID)
        self.lstm = nn.LSTM(emb_dim, hidden_dim, batch_first=True, bidirectional=True)
        self.attention = nn.Linear(hidden_dim * 2, 1)
        self.dropout = nn.Dropout(dropout)
        self.projection = nn.Linear(hidden_dim * 2, emb_dim)

    def forward(self, ids: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        embedded = self.dropout(self.embedding(ids))
        outputs, _ = self.lstm(embedded)
        scores = self.attention(outputs).squeeze(-1).masked_fill(~mask, -1e9)
        weights = torch.softmax(scores, dim=1)
        context = torch.bmm(weights.unsqueeze(1), outputs).squeeze(1)
        vector = self.projection(self.dropout(context))
        return F.normalize(vector, dim=-1)


def save_model(path: Path, model: SiameseEncoder, encoder: CharEncoder, meta: Dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "state_dict": model.state_dict(),
            "vocab": encoder.vocab,
            "max_len": encoder.max_len,
            "emb_dim": model.projection.out_features,
            "hidden_dim": model.lstm.hidden_size,
            "meta": meta,
        },
        str(path),
    )


def load_model(path: Path) -> Tuple[SiameseEncoder, CharEncoder, Dict]:
    payload = torch.load(str(path), map_location="cpu")
    encoder = CharEncoder(payload["vocab"], max_len=int(payload["max_len"]))
    model = SiameseEncoder(
        vocab_size=len(encoder.vocab),
        emb_dim=int(payload["emb_dim"]),
        hidden_dim=int(payload["hidden_dim"]),
    )
    model.load_state_dict(payload["state_dict"])
    model.eval()
    return model, encoder, payload.get("meta", {})


def build_pairs(records: Sequence[Dict], seed: int = 7) -> List[Tuple[str, str, int]]:
    """构造同 FAQ 问法配对：(锚点, 正样本, faq)。

    每条训练问法都与同 FAQ 的另一条问法配对；只有一条问法时与自身配对（靠字符增强区分）。
    """
    rng = random.Random(seed)
    by_faq: Dict[int, List[str]] = {}
    for record in records:
        by_faq.setdefault(int(record["faq"]), []).append(record["question"])
    pairs: List[Tuple[str, str, int]] = []
    for faq_id in sorted(by_faq):
        questions = by_faq[faq_id]
        for anchor in questions:
            others = [q for q in questions if q != anchor]
            positive = rng.choice(others) if others else anchor
            pairs.append((anchor, positive, faq_id))
    return pairs


def _augment(text: str, rng: random.Random, drop_prob: float = 0.15) -> str:
    chars = list(normalize_question(text))
    kept = [ch for ch in chars if rng.random() > drop_prob]
    return "".join(kept) or text


def train_model(
    pairs: Sequence[Tuple[str, str, int]],
    val_records: Optional[Sequence[Dict]] = None,
    epochs: int = 120,
    batch_size: int = 64,
    lr: float = 2e-3,
    seed: int = 7,
    emb_dim: int = 128,
    hidden_dim: int = 128,
    max_len: int = 32,
    temperature: float = 0.07,
    patience: int = 20,
) -> Tuple[SiameseEncoder, CharEncoder, Dict]:
    torch.manual_seed(seed)
    random.seed(seed)
    texts = [text for pair in pairs for text in pair[:2]]
    vocab = build_vocab(texts)
    encoder = CharEncoder(vocab, max_len=max_len)
    model = SiameseEncoder(len(vocab), emb_dim=emb_dim, hidden_dim=hidden_dim)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-3)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode="max", factor=0.5, patience=8)

    rng = random.Random(seed)
    history: List[Dict] = []
    best_score = -1.0
    best_state = copy.deepcopy(model.state_dict())
    best_epoch = 0
    since_best = 0
    for epoch in range(1, epochs + 1):
        model.train()
        order = list(range(len(pairs)))
        rng.shuffle(order)
        total_loss = 0.0
        batches = 0
        for start in range(0, len(order), batch_size):
            chunk = [pairs[index] for index in order[start : start + batch_size]]
            anchors = [_augment(item[0], rng) for item in chunk]
            positives = [item[1] for item in chunk]
            faqs = torch.tensor([item[2] for item in chunk], dtype=torch.long)
            a_ids, a_mask = encoder.encode_batch(anchors)
            p_ids, p_mask = encoder.encode_batch(positives)
            a_vec = model(a_ids, a_mask)
            p_vec = model(p_ids, p_mask)
            candidates = torch.cat([a_vec, p_vec], dim=0)
            logits = (a_vec @ candidates.T) / temperature
            # 同 FAQ 的候选（除自身外）不作为负样本，避免把同义问法推远
            mask_same = faqs[:, None] == faqs[None, :]
            mask_same = torch.cat([mask_same, mask_same], dim=1)
            mask_same[torch.arange(len(chunk)), len(chunk) + torch.arange(len(chunk))] = False
            logits = logits.masked_fill(mask_same, -1e9)
            target = torch.arange(len(chunk)) + len(chunk)
            loss = F.cross_entropy(logits, target)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item())
            batches += 1
        record = {"epoch": epoch, "loss": round(total_loss / max(batches, 1), 4)}
        if val_records:
            model.eval()
            metrics = evaluate(model, encoder, val_records)
            record.update({"val_top1": metrics["top1"], "val_sim": metrics["mean_best_sim"]})
            scheduler.step(metrics["top1"])
            score = metrics["top1"]
            if score > best_score:
                best_score = score
                best_state = copy.deepcopy(model.state_dict())
                best_epoch = epoch
                since_best = 0
            else:
                since_best += 1
                if since_best >= patience:
                    history.append(record)
                    break
        history.append(record)
    if val_records:
        model.load_state_dict(best_state)
    model.eval()
    meta = {
        "epochs_run": len(history),
        "best_epoch": best_epoch,
        "best_val_top1": round(max(best_score, 0.0), 4),
        "batch_size": batch_size,
        "emb_dim": emb_dim,
        "hidden_dim": hidden_dim,
        "pairs": len(pairs),
        "vocab_size": len(vocab),
        "history": history,
    }
    return model, encoder, meta


def encode_texts(model: SiameseEncoder, encoder: CharEncoder, texts: Sequence[str]) -> List[List[float]]:
    if not texts:
        return []
    ids, mask = encoder.encode_batch(texts)
    with torch.no_grad():
        vectors = model(ids, mask)
    return vectors.tolist()


def evaluate(model: SiameseEncoder, encoder: CharEncoder, records: Sequence[Dict]) -> Dict[str, float]:
    """最近邻评估：每条问法找最相似的*其他*问法，看是否同 FAQ。"""
    questions = [record["question"] for record in records]
    labels = [int(record["faq"]) for record in records]
    vectors = torch.tensor(encode_texts(model, encoder, questions))
    similarity = vectors @ vectors.T
    correct = 0
    positive_sims: List[float] = []
    for index, label in enumerate(labels):
        row = similarity[index].clone()
        row[index] = -1.0
        best = int(torch.argmax(row))
        if labels[best] == label:
            correct += 1
        positive_sims.append(float(similarity[index][best]))
    total = len(records) or 1
    return {
        "top1": round(correct / total, 4),
        "mean_best_sim": round(sum(positive_sims) / total, 4),
    }
