"""本地训练模型的加载与推理（FAQ 意图分类 + 主题分类）。

模型由 ``train.py`` 生成：字符 1-3 gram TF-IDF + LogisticRegression。
网页端通过 ``ModelReranker`` 做可选的“模型重排”，未训练或缺少依赖时
``ready`` 为 False，调用方回退到纯检索结果。
"""

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_PATH = BASE_DIR / "data" / "models" / "faq_clf.joblib"
METRICS_PATH = BASE_DIR / "data" / "models" / "metrics.json"


class ModelReranker:
    def __init__(self, model_path: Path = None) -> None:
        self.model_path = Path(model_path) if model_path else DEFAULT_MODEL_PATH
        self.bundle = None
        self.ready = False
        self.error = ""
        self._load()

    def _load(self) -> None:
        if not self.model_path.exists():
            self.error = "模型文件不存在，请先运行 py -3 train.py"
            return
        try:
            import joblib

            self.bundle = joblib.load(self.model_path)
            if not all(key in self.bundle for key in ("vectorizer", "faq_clf", "topic_clf")):
                raise ValueError("模型包缺少必要字段")
        except ImportError:
            self.error = "缺少 scikit-learn/joblib，请运行 py -3 -m pip install -r requirements.txt"
            return
        except Exception as exc:  # noqa: BLE001 - 模型损坏时降级为纯检索
            self.error = f"模型加载失败：{exc}"
            return
        self.ready = True

    def reload(self) -> bool:
        """重新读取磁盘上的模型（模型管理页切换模型后调用）。"""
        self.bundle = None
        self.ready = False
        self.error = ""
        self._load()
        return self.ready

    @property
    def alpha(self) -> float:
        if not self.ready:
            return 0.6
        return float(self.bundle.get("alpha", 0.6))

    def metrics(self) -> dict:
        try:
            return json.loads(METRICS_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _vectorize(self, text: str):
        return self.bundle["vectorizer"].transform([str(text or "").strip()])

    def faq_probabilities(self, text: str) -> dict:
        """返回 {faq_id: 概率}；无法推理时返回空字典。"""
        if not self.ready or not str(text or "").strip():
            return {}
        clf = self.bundle["faq_clf"]
        proba = clf.predict_proba(self._vectorize(text))[0]
        return {int(faq): float(prob) for faq, prob in zip(clf.classes_, proba)}

    def rerank(self, text: str, candidates: list) -> list:
        """对检索候选做融合排序。

        ``candidates`` 为 ``SearchResult`` 列表（按检索分降序）。
        融合分 = alpha * 归一化检索分 + (1-alpha) * 候选内归一化模型概率。
        不改变候选的原始检索分（页面仍展示可解释的检索相似度）。
        """
        if not self.ready or not candidates:
            return list(candidates)
        probs = self.faq_probabilities(text)
        if not probs:
            return list(candidates)
        scores = {int(item.faq_id): float(item.score) for item in candidates}
        max_score = max(scores.values()) or 1.0
        prob_sum = sum(probs.get(faq, 0.0) for faq in scores) or 1.0
        alpha = min(1.0, max(0.0, self.alpha))
        fused = {
            int(item.faq_id): alpha * (float(item.score) / max_score)
            + (1 - alpha) * (probs.get(int(item.faq_id), 0.0) / prob_sum)
            for item in candidates
        }
        ordered = sorted(candidates, key=lambda item: -fused[int(item.faq_id)])
        for item in ordered:
            item.ml_prob = round(probs.get(int(item.faq_id), 0.0), 4)
            item.fused_score = round(fused[int(item.faq_id)], 4)
        return ordered

    def predict_topic(self, text: str) -> dict:
        if not self.ready or not str(text or "").strip():
            return {}
        clf = self.bundle["topic_clf"]
        proba = clf.predict_proba(self._vectorize(text))[0]
        best = int(max(range(len(proba)), key=lambda index: proba[index]))
        return {
            "topic": str(clf.classes_[best]),
            "probability": round(float(proba[best]), 4),
        }
