"""本地训练脚本：FAQ 意图分类（随知识库规模，当前 375 类）与主题分类（6 类）。

用法：
    py -3 train.py                # 生成数据划分 + 训练 + 评估 + 保存模型
    py -3 train.py --seed 42      # 指定划分随机种子（默认 42）

产物：
    data/splits/train.jsonl       训练集（含标准问题与问法样本）
    data/splits/val.jsonl         验证集（用于选 C 与重排融合系数 alpha）
    data/splits/test.jsonl        测试集（每个 FAQ 恰好 1 条，优先取问法样本）
    data/models/faq_clf.joblib    线上用的模型包（TF-IDF + 两个逻辑回归 + alpha）
    data/models/metrics.json      数据划分、精度、混淆与重排实验结果

说明：
- 特征为字符 1-3 gram TF-IDF（中文短问句无需分词，字符 n-gram 更稳），
  由训练集拟合，验证/测试集只做 transform，避免信息泄漏。
- 划分按 FAQ 分层：每个 FAQ 至少 1 条进训练集，测试集每个 FAQ 1 条，
  且优先选“问法样本”（alias），用于检验对改写问法的泛化。
- 重排评估使用线上同一套检索器；为避免测试问句在索引中命中自身，
  评估时调用 retriever.search(..., exclude_question=question)。
"""

import argparse
import json
import random
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score

from src.data_utils import expand_questions, load_faq
from src.retriever import FAQRetriever

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "faq_knowledge_base.csv"
TOPIC_PATH = BASE_DIR / "data" / "faq_topics.json"
SPLIT_DIR = BASE_DIR / "data" / "splits"
MODEL_DIR = BASE_DIR / "data" / "models"

TOPIC_TITLES = {
    "study": "教务学习",
    "life": "校园生活",
    "aid": "资助发展",
    "library": "图书自习",
    "career": "就业服务",
    "health": "心理医疗",
}


def build_samples() -> list[dict]:
    """展开知识库为样本：每条标准问题与每条问法样本都是一个样本。"""
    df = load_faq(DATA_PATH)
    topics = json.loads(TOPIC_PATH.read_text(encoding="utf-8"))
    samples = []
    for item in expand_questions(df):
        faq = int(item["faq"])
        topic = topics.get(str(faq), "unknown")
        samples.append(
            {
                "text": str(item["question"]),
                "faq": faq,
                "topic": topic,
                "source": item["source"],
            }
        )
    return samples


def split_samples(samples: list[dict], seed: int = 42) -> tuple[list, list, list]:
    """按 FAQ 分层划分 train/val/test，固定种子，保证可复现。"""
    groups = defaultdict(list)
    for sample in samples:
        groups[sample["faq"]].append(sample)

    train, val, test = [], [], []
    for faq in sorted(groups):
        rows = groups[faq]
        rng = random.Random(seed * 100003 + faq)
        aliases = [row for row in rows if row["source"] == "alias"]
        standards = [row for row in rows if row["source"] == "standard"]
        rng.shuffle(aliases)
        rng.shuffle(standards)
        if len(rows) == 1:
            train.extend(rows)
            continue
        # 测试集优先取问法样本，检验对改写问法的泛化
        test.append(aliases.pop(0) if aliases else standards.pop(0))
        rest = aliases + standards
        train.append(rest.pop(0))  # 每个 FAQ 至少 1 条进训练集
        if rest and len(rows) >= 3:
            val.append(rest.pop(0))
        train.extend(rest)

    key = lambda row: (row["faq"], row["source"], row["text"])
    return sorted(train, key=key), sorted(val, key=key), sorted(test, key=key)


def write_splits(train, val, test) -> None:
    SPLIT_DIR.mkdir(parents=True, exist_ok=True)
    for name, rows in (("train", train), ("val", val), ("test", test)):
        path = SPLIT_DIR / f"{name}.jsonl"
        lines = [json.dumps(row, ensure_ascii=False) for row in rows]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def topk_accuracy(proba: np.ndarray, classes: list, labels: list) -> dict:
    top1 = top3 = 0
    for index, row in enumerate(proba):
        order = np.argsort(-row)
        if classes[order[0]] == labels[index]:
            top1 += 1
        if labels[index] in {classes[j] for j in order[:3]}:
            top3 += 1
    total = max(1, len(labels))
    return {"top1": round(top1 / total, 4), "top3": round(top3 / total, 4)}


def confusion_summary(proba: np.ndarray, classes: list, labels: list, limit: int = 12) -> list[dict]:
    """统计测试集中被错分的样本，便于报告“模型容易混淆哪些问法”。"""
    errors = []
    for index, row in enumerate(proba):
        pred = classes[int(np.argmax(row))]
        if pred != labels[index]:
            errors.append(
                {
                    "true": int(labels[index]),
                    "pred": int(pred),
                    "prob": round(float(np.max(row)), 4),
                }
            )
    errors.sort(key=lambda item: -item["prob"])
    return errors[:limit]


def rerank_experiment(retriever, model, vectorizer, samples: list[dict], alphas: list[float]) -> dict:
    """在留出样本上比较“检索排序”与“检索 + 模型概率融合”的 Top-1/Top-3。"""

    matrix = vectorizer.transform([sample["text"] for sample in samples])
    probabilities = model.predict_proba(matrix)
    classes = [int(value) for value in model.classes_]
    prob_by_sample = [
        {faq: float(prob) for faq, prob in zip(classes, row)} for row in probabilities
    ]

    def run(alpha: float) -> dict:
        base_top1 = new_top1 = base_top3 = new_top3 = 0
        total = 0
        for index, sample in enumerate(samples):
            results = retriever.search(sample["text"], top_k=5, exclude_question=sample["text"])
            if not results:
                continue
            total += 1
            prob_by_faq = prob_by_sample[index]
            scores = {int(result.faq_id): float(result.score) for result in results}
            max_score = max(scores.values()) or 1.0
            prob_sum = sum(prob_by_faq.get(faq, 0.0) for faq in scores) or 1.0
            fused = {
                faq: alpha * (score / max_score) + (1 - alpha) * (prob_by_faq.get(faq, 0.0) / prob_sum)
                for faq, score in scores.items()
            }
            order = sorted(fused, key=lambda faq: -fused[faq])
            base_top1 += int(results[0].faq_id == sample["faq"])
            base_top3 += int(sample["faq"] in {result.faq_id for result in results[:3]})
            new_top1 += int(order[0] == sample["faq"])
            new_top3 += int(sample["faq"] in set(order[:3]))
        return {
            "alpha": alpha,
            "base_top1": round(base_top1 / max(1, total), 4),
            "new_top1": round(new_top1 / max(1, total), 4),
            "base_top3": round(base_top3 / max(1, total), 4),
            "new_top3": round(new_top3 / max(1, total), 4),
        }

    return {"alphas": [run(alpha) for alpha in alphas]}


def main() -> int:
    parser = argparse.ArgumentParser(description="训练 FAQ 意图分类与主题分类模型")
    parser.add_argument("--seed", type=int, default=42, help="数据划分随机种子")
    parser.add_argument("--quick", action="store_true", help="跳过重排实验（只训练与评估）")
    args = parser.parse_args()

    samples = build_samples()
    train, val, test = split_samples(samples, args.seed)
    write_splits(train, val, test)

    vectorizer = TfidfVectorizer(
        analyzer="char",
        ngram_range=(1, 3),
        sublinear_tf=True,
        min_df=1,
        norm="l2",
    )
    train_texts = [row["text"] for row in train]
    x_train = vectorizer.fit_transform(train_texts)
    x_val = vectorizer.transform([row["text"] for row in val])
    x_test = vectorizer.transform([row["text"] for row in test])

    y_train = [row["faq"] for row in train]
    y_val = [row["faq"] for row in val]
    y_test = [row["faq"] for row in test]
    topic_train = [row["topic"] for row in train]
    topic_val = [row["topic"] for row in val]
    topic_test = [row["topic"] for row in test]

    # C 用验证集选择：FAQ 分类小样本适合较弱正则，主题分类需要更强正则
    best_faq_c, best_faq_score = None, -1.0
    faq_models = {}
    for c_value in (1.0, 2.0, 4.0, 8.0):
        clf = LogisticRegression(max_iter=5000, C=c_value, n_jobs=-1)
        clf.fit(x_train, y_train)
        score = topk_accuracy(clf.predict_proba(x_val), list(clf.classes_), y_val)["top1"]
        faq_models[c_value] = clf
        if score > best_faq_score:
            best_faq_c, best_faq_score = c_value, score
    faq_clf = faq_models[best_faq_c]

    best_topic_c, best_topic_score = None, -1.0
    topic_models = {}
    for c_value in (4.0, 8.0, 16.0):
        clf = LogisticRegression(max_iter=5000, C=c_value, n_jobs=-1)
        clf.fit(x_train, topic_train)
        score = float(np.mean(clf.predict(x_val) == np.array(topic_val)))
        topic_models[c_value] = clf
        if score > best_topic_score:
            best_topic_c, best_topic_score = c_value, score
    topic_clf = topic_models[best_topic_c]

    faq_proba_test = faq_clf.predict_proba(x_test)
    faq_classes = [int(value) for value in faq_clf.classes_]
    faq_metrics = topk_accuracy(faq_proba_test, [int(value) for value in faq_classes], y_test)

    topic_pred_test = topic_clf.predict(x_test)
    topic_metrics = {
        "accuracy": round(float(np.mean(topic_pred_test == np.array(topic_test))), 4),
        "macro_f1": round(float(f1_score(topic_test, topic_pred_test, average="macro")), 4),
        "per_topic": {},
    }
    for topic in sorted(set(topic_test)):
        index = [i for i, value in enumerate(topic_test) if value == topic]
        hit = sum(1 for i in index if topic_pred_test[i] == topic)
        topic_metrics["per_topic"][topic] = {
            "title": TOPIC_TITLES.get(topic, topic),
            "test": len(index),
            "hit": hit,
            "accuracy": round(hit / len(index), 4) if index else 0.0,
        }

    # 训练/调参曲线：正则强度 C 扫描 + 学习曲线（测试集不参与）
    curve_c = []
    for c_value in (0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0):
        probe = LogisticRegression(max_iter=5000, C=c_value, n_jobs=-1).fit(x_train, y_train)
        result = topk_accuracy(probe.predict_proba(x_val), [int(v) for v in probe.classes_], y_val)
        curve_c.append({"C": c_value, "val_top1": result["top1"], "val_top3": result["top3"]})

    rng = np.random.default_rng(args.seed)
    learning = []
    for size in sorted({20, 40, 60, 90, 120, 150, len(train)}):
        if size > len(train):
            continue
        picked = rng.choice(len(train), size=size, replace=False)
        subset = [train[i] for i in picked]
        sub_vectorizer = TfidfVectorizer(
            analyzer="char", ngram_range=(1, 3), sublinear_tf=True, min_df=1, norm="l2"
        )
        x_sub = sub_vectorizer.fit_transform([row["text"] for row in subset])
        sub_clf = LogisticRegression(max_iter=5000, C=best_faq_c, n_jobs=-1).fit(
            x_sub, [row["faq"] for row in subset]
        )
        train_hit = float(np.mean(sub_clf.predict(x_sub) == np.array([row["faq"] for row in subset])))
        val_result = topk_accuracy(
            sub_clf.predict_proba(sub_vectorizer.transform([row["text"] for row in val])),
            [int(v) for v in sub_clf.classes_],
            y_val,
        )
        learning.append(
            {
                "size": size,
                "train_top1": round(train_hit, 4),
                "val_top1": val_result["top1"],
                "val_top3": val_result["top3"],
            }
        )
    print("曲线：", [row["val_top1"] for row in learning], [row["val_top1"] for row in curve_c])

    retriever = FAQRetriever()
    retriever.build_index(
        [
            {"faq": sample["faq"], "question": sample["text"], "answer": "", "source": sample["source"]}
            for sample in samples
        ]
    )

    alpha = 0.6
    rerank = {"enabled": True, "alpha": alpha, "val": None, "test": None}
    if not args.quick:
        val_table = rerank_experiment(retriever, faq_clf, vectorizer, val, [round(x / 10, 1) for x in range(0, 11)])
        best_row = max(val_table["alphas"], key=lambda row: (row["new_top1"], row["alpha"]))
        alpha = float(best_row["alpha"])
        test_table = rerank_experiment(retriever, faq_clf, vectorizer, test, [alpha])
        rerank = {
            "enabled": True,
            "alpha": alpha,
            "val": {"alphas": val_table["alphas"], "best": best_row},
            "test": test_table["alphas"][0],
        }
        print(f"重排融合系数 alpha={alpha}（由验证集选出）")

    # 线上模型使用 train+val 重新训练（测试集始终留出，不参与训练）
    full_train = train + val
    x_full = vectorizer.transform([row["text"] for row in full_train])
    faq_final = LogisticRegression(max_iter=5000, C=best_faq_c, n_jobs=-1)
    faq_final.fit(x_full, [row["faq"] for row in full_train])
    topic_final = LogisticRegression(max_iter=5000, C=best_topic_c, n_jobs=-1)
    topic_final.fit(x_full, [row["topic"] for row in full_train])

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    bundle = {
        "version": 1,
        "vectorizer": vectorizer,
        "faq_clf": faq_final,
        "topic_clf": topic_final,
        "alpha": alpha,
        "trained_at": datetime.now().isoformat(timespec="seconds"),
        "train_size": len(full_train),
        "test_size": len(test),
        "faq_c": best_faq_c,
        "topic_c": best_topic_c,
    }
    import joblib

    model_path = MODEL_DIR / "faq_clf.joblib"
    joblib.dump(bundle, model_path, compress=3)

    metrics = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "seed": args.seed,
        "splits": {
            "train": len(train),
            "val": len(val),
            "test": len(test),
            "faq_total": len({row["faq"] for row in samples}),
            "test_faq_coverage": len({row["faq"] for row in test}),
        },
        "features": {
            "type": "char tf-idf 1-3 gram",
            "dim": int(x_train.shape[1]),
        },
        "faq_classifier": {
            "C": best_faq_c,
            "test": faq_metrics,
            "confusions": confusion_summary(faq_proba_test, faq_classes, y_test),
        },
        "topic_classifier": {
            "C": best_topic_c,
            "test": topic_metrics,
        },
        "rerank": rerank,
        "curves": {
            "faq_c": curve_c,
            "learning": learning,
            "alpha": (rerank.get("val") or {}).get("alphas") or [],
        },
        "model_file": str(model_path.relative_to(BASE_DIR)).replace("\\", "/"),
        "model_size_kb": round(model_path.stat().st_size / 1024, 1),
    }
    metrics_path = MODEL_DIR / "metrics.json"
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("数据划分：", metrics["splits"])
    print("FAQ 意图分类（测试集）：", faq_metrics, "C =", best_faq_c)
    print("主题分类（测试集）：", {k: v for k, v in topic_metrics.items() if k != "per_topic"}, "C =", best_topic_c)
    print("模型：", model_path, f"({metrics['model_size_kb']} KB)")
    print("指标：", metrics_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
