"""课程要求演示：一次跑完「句子向量 → 相似度 → 检索排序」的证据链。

用法：
    python scripts/demo_requirements.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR))

from src.data_utils import expand_questions, load_faq  # noqa: E402
from src.retriever import FAQRetriever  # noqa: E402
from src.semantic import load_semantic_index  # noqa: E402
from src.siamese import encode_texts, load_model  # noqa: E402

MODEL_DIR = BASE_DIR / "data" / "models"
DEMO_QUERIES = [
    "我想查一下绩点",
    "奖学金什么时候到账",
    "怎么借教室开会",
    "网费怎么交",
    "成绩单怎么开",
]


def cosine(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def section(title: str) -> None:
    print()
    print("=" * 72)
    print(title)
    print("=" * 72)


def demo_retrieval() -> None:
    section("1. 校园 FAQ：字面 TF-IDF vs BGE 句向量混合（检索排序）")
    items = expand_questions(load_faq(BASE_DIR / "data" / "faq_knowledge_base.csv"))
    lexical = FAQRetriever()
    lexical.build_index(items)
    hybrid = FAQRetriever()
    hybrid.build_index(items)
    index = load_semantic_index(items)
    if index is None:
        print("未加载语义模型（先运行 python scripts/download_sbert.py）")
        return
    hybrid.attach_semantic(index, 0.7)
    print(f"语义通道：{index.name}，权重 0.7")
    for query in DEMO_QUERIES:
        a = lexical.search(query, top_k=1)[0]
        b = hybrid.search(query, top_k=1)[0]
        print(f"提问：{query}")
        print(f"  字面  {a.score:.3f}  {a.matched_question}")
        print(f"  混合  {b.score:.3f}  {b.matched_question}  （语义 {b.semantic_score:.3f}）")


def demo_siamese() -> None:
    section("2. 自训孪生网络：句向量余弦相似度")
    cases = [
        ("siamese.pt", [("我想查一下绩点", "绩点在哪里查")]),
        ("siamese_qqp.pt", [("how do i bake a cake", "what is the best way to bake a cake")]),
        ("siamese_lcqmc.pt", [("我想买个新手机", "我想换一台新手机")]),
    ]
    for name, pairs in cases:
        path = MODEL_DIR / name
        if not path.exists():
            print(f"{name}: 未训练（跳过）")
            continue
        model, encoder, meta = load_model(path)
        sentences = [text for pair in pairs for text in pair]
        vectors = encode_texts(model, encoder, sentences)
        print(f"{name}（dataset={meta.get('dataset', 'FAQ')}，epochs={meta.get('epochs')}）")
        for i, (left, right) in enumerate(pairs):
            sim = cosine(vectors[i * 2], vectors[i * 2 + 1])
            print(f"  {left}  <->  {right}  cos={sim:.4f}")


def demo_insurance() -> None:
    section("3. 中文保险 QA 语料：句子向量检索")
    path = BASE_DIR / "data" / "external" / "insurance_qa" / "qa.jsonl"
    if not path.exists():
        print("未准备保险语料（先运行 python scripts/prepare_insurance_qa.py）")
        return
    rows = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            if len(rows) >= 300:
                break
            rows.append(json.loads(line))
    model_dir = MODEL_DIR / "bge-small-zh"
    try:
        from src.semantic import BertEmbedder

        embedder = BertEmbedder(model_dir)
    except Exception as exc:  # 缺 transformers/torch 时降级
        print(f"未加载 BGE 句向量（{type(exc).__name__}）；可先运行 python scripts/download_sbert.py")
        return
    questions = [row["question"] for row in rows]
    vectors = embedder(questions)
    for query in ("住院保险能报销多少", "保险理赔需要什么材料"):
        qv = embedder([query])[0]
        ranked = sorted(((cosine(qv, v), i) for i, v in enumerate(vectors)), reverse=True)[:3]
        print(f"提问：{query}")
        for score, idx in ranked:
            print(f"  {score:.3f}  {questions[idx]}")


def demo_datasets() -> None:
    section("4. 指定数据集产物与指标")
    for name in ("siamese_meta.json", "siamese_qqp_meta.json", "siamese_lcqmc_meta.json"):
        path = MODEL_DIR / name
        if not path.exists():
            print(f"{name}: 缺失")
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        print(
            f"{name}: dataset={payload.get('dataset')} pairs={payload.get('pairs')} "
            f"epochs={payload.get('epochs')} acc={payload.get('classification', {}).get('accuracy')} "
            f"top1={payload.get('retrieval_top1')}"
        )


def main() -> int:
    demo_retrieval()
    demo_siamese()
    demo_insurance()
    demo_datasets()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
