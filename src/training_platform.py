# -*- coding: utf-8 -*-
"""训练平台后端：数据划分、模型配置、逐步训练、模型库与推理预测。

设计目标：
- 与 train.py 共用同一份样本与划分逻辑，保证与 CLI 训练结果一致；
- 训练在后台线程中按“步骤”推进，前端轮询即可看到进度、日志与损失曲线；
- 所有模型产物落在 data/models/，带 index.json 方便模型管理页操作。
"""
from __future__ import annotations

import copy
import json
import shutil
import threading
import time
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.neighbors import KNeighborsClassifier

import train as trainer

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "data" / "models"
INDEX_PATH = MODEL_DIR / "index.json"
CURRENT_PATH = MODEL_DIR / "faq_clf.joblib"
METRICS_PATH = MODEL_DIR / "metrics.json"
TOPIC_TITLES = trainer.TOPIC_TITLES

VECTORIZER_KWARGS = dict(analyzer="char", ngram_range=(1, 3), sublinear_tf=True, min_df=1, norm="l2")

MODEL_KINDS = {
    "tfidf_lr": {
        "label": "TF-IDF + LogisticRegression",
        "desc": "线性分类器，小样本稳定；用验证集选择正则强度 C",
        "param": "C",
        "candidates": [0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0],
    },
    "tfidf_rf": {
        "label": "TF-IDF + RandomForest",
        "desc": "多棵决策树投票，非线性；单轮训练即可",
        "param": "n_estimators",
        "candidates": [100, 200, 400],
    },
    "tfidf_knn": {
        "label": "TF-IDF + KNN",
        "desc": "余弦近邻，无参数训练；用验证集选择 k",
        "param": "k",
        "candidates": [3, 5, 9],
    },
}

DEFAULT_RATIO = {"train": 0.70, "val": 0.15, "test": 0.15}
DEFAULT_SEED = 42

# 训练过程展示用的固定阶段：前端按顺序渲染成步骤条
STAGE_DEFS = [
    ("prepare", "准备数据"),
    ("vectorize", "TF-IDF 向量化"),
    ("scan", "参数扫描训练"),
    ("topic", "主题分类器"),
    ("save", "保存并热加载"),
]


def _new_stages() -> list[dict]:
    return [{"key": key, "label": label, "status": "pending", "detail": ""} for key, label in STAGE_DEFS]


def _mark_stage(stages: list[dict], key: str, status: str, detail: str = "") -> list[dict]:
    for row in stages:
        if row["key"] != key:
            continue
        row["status"] = status
        if detail:
            row["detail"] = detail
    return stages


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _topic_counts(samples) -> list:
    counter = {}
    for sample in samples:
        title = TOPIC_TITLES.get(sample.get("topic"), sample.get("topic"))
        if not title:
            continue
        counter[title] = counter.get(title, 0) + 1
    return [{"title": title, "count": count} for title, count in sorted(counter.items(), key=lambda item: item[1], reverse=True)]


def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _read_split(name: str) -> list[dict]:
    path = trainer.SPLIT_DIR / f"{name}.jsonl"
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def _model_index() -> dict:
    index = _read_json(INDEX_PATH)
    if "models" not in index:
        index["models"] = []
    if "current" not in index:
        index["current"] = CURRENT_PATH.name if CURRENT_PATH.exists() else ""
    return index


def _ensure_current_registered() -> None:
    index = _model_index()
    if CURRENT_PATH.exists() and not any(item.get("file") == CURRENT_PATH.name for item in index["models"]):
        stat = CURRENT_PATH.stat()
        index["models"].append(
            {
                "name": "faq_clf",
                "file": CURRENT_PATH.name,
                "size": stat.st_size,
                "created": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                "kind": "tfidf_lr",
                "note": "默认模型（train.py 生成）",
            }
        )
    if CURRENT_PATH.exists() and not index.get("current"):
        index["current"] = CURRENT_PATH.name
    _write_json(INDEX_PATH, index)


class TrainingPlatform:
    """进程内训练会话与模型库。"""

    def __init__(self) -> None:
        _ensure_current_registered()
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._reload_hook = None
        self._state = {
            "status": "idle",
            "running": False,
            "progress": 0.0,
            "stage": "等待开始训练",
            "started_at": "",
            "finished_at": "",
            "seconds": 0.0,
            "logs": [],
            "curve": [],
            "config": {"kind": "tfidf_lr", "param": 2.0},
            "result": {},
            "stages": _new_stages(),
            "error": "",
        }

    # ---------- 数据集 ----------
    def dataset(self) -> dict:
        samples = trainer.build_samples()
        train, val, test = _read_split("train"), _read_split("val"), _read_split("test")
        if not train:
            train, val, test = trainer.split_samples(samples, DEFAULT_SEED)
        metrics = _read_json(METRICS_PATH)
        return {
            "samples": len(samples),
            "faq": len({row["faq"] for row in samples}),
            "aliases": sum(1 for row in samples if row["source"] == "alias"),
            "ratio": metrics.get("split_ratio", dict(DEFAULT_RATIO)),
            "seed": metrics.get("seed", DEFAULT_SEED),
            "splits": {"train": len(train), "val": len(val), "test": len(test)},
            "preview": [
                {"text": row["text"], "faq": row["faq"], "topic": TOPIC_TITLES.get(row["topic"], row["topic"]), "source": row["source"]}
                for row in (train + val + test)[:12]
            ],
            "topics": _topic_counts(samples),
        }

    def set_split(self, ratio: dict, seed: int) -> dict:
        samples = trainer.build_samples()
        ratio = {key: float(ratio.get(key, DEFAULT_RATIO[key])) for key in DEFAULT_RATIO}
        total = sum(ratio.values()) or 1.0
        ratio = {key: round(value / total, 4) for key, value in ratio.items()}
        # split_samples 固定 50/25/25 分层，这里按比例重采样出接近目标条数
        train, val, test = trainer.split_samples(samples, int(seed))
        target = {
            "train": max(1, round(len(samples) * ratio["train"])),
            "val": max(1, round(len(samples) * ratio["val"])),
            "test": max(1, round(len(samples) * ratio["test"])),
        }
        # 从三份里按比例抽取，保证每个 FAQ 在训练集至少出现一次
        rng = np.random.default_rng(int(seed))
        pool = train + val + test
        by_faq: dict[int, list[dict]] = {}
        for row in pool:
            by_faq.setdefault(row["faq"], []).append(row)
        picked_train: list[dict] = []
        rest: list[dict] = []
        for faq in sorted(by_faq):
            rows = list(by_faq[faq])
            rng.shuffle(rows)
            picked_train.append(rows.pop(0))
            rest.extend(rows)
        rng.shuffle(rest)
        need_train = max(0, target["train"] - len(picked_train))
        picked_train.extend(rest[:need_train])
        rest = rest[need_train:]
        val_n = min(len(rest), target["val"])
        new_val = rest[:val_n]
        new_test = rest[val_n:]
        key = lambda row: (row["faq"], row["source"], row["text"])
        trainer.write_splits(sorted(picked_train, key=key), sorted(new_val, key=key), sorted(new_test, key=key))
        metrics = _read_json(METRICS_PATH) or {}
        metrics["split_ratio"] = ratio
        metrics["seed"] = int(seed)
        _write_json(METRICS_PATH, metrics)
        data = self.dataset()
        data["ok"] = True
        return data

    # ---------- 模型配置 ----------
    def options(self) -> dict:
        index = _model_index()
        config = self._state["config"]
        return {
            "ok": True,
            "kinds": [
                {
                    "key": key,
                    "label": item["label"],
                    "desc": item["desc"],
                    "param": item["param"],
                    "candidates": item["candidates"],
                }
                for key, item in MODEL_KINDS.items()
            ],
            "config": config,
            "current": index.get("current", CURRENT_PATH.name),
            "structure": self._structure_note(config["kind"]),
        }

    def _structure_note(self, kind: str) -> dict:
        metrics = _read_json(METRICS_PATH)
        dim = int((metrics.get("features") or {}).get("dim") or 0)
        return {
            "features": f"char TF-IDF (1-3 gram)，特征维度约 {dim or '未训练'}",
            "classes": "95 个 FAQ 类别 + 6 个主题类别",
            "output": "FAQ 概率分布（softmax）+ 主题概率分布",
        }

    def set_config(self, kind: str, param=None) -> dict:
        if kind not in MODEL_KINDS:
            return {"ok": False, "message": "未知的模型类型"}
        spec = MODEL_KINDS[kind]
        candidates = spec["candidates"]
        value = float(param) if param not in (None, "") else float(candidates[len(candidates) // 2])
        if value not in [float(item) for item in candidates]:
            value = float(candidates[len(candidates) // 2])
        self._state["config"] = {"kind": kind, "param": value}
        return {"ok": True, "config": self._state["config"], "structure": self._structure_note(kind)}

    # ---------- 训练 ----------
    def snapshot(self) -> dict:
        with self._lock:
            state = copy.deepcopy(self._state)
        index = _model_index()
        state["current"] = index.get("current", "")
        state["dataset"] = self.dataset()
        state["models"] = self.list_models()["models"]
        state["now"] = _now()
        return state

    def start(self) -> dict:
        if self._thread and self._thread.is_alive():
            return {"ok": False, "message": "已有训练任务在运行"}
        self._stop_event.clear()
        config = dict(self._state["config"])
        with self._lock:
            self._state.update(
                {
                    "status": "running",
                    "running": True,
                    "progress": 0.0,
                    "stage": "准备数据",
                    "started_at": _now(),
                    "finished_at": "",
                    "seconds": 0.0,
                    "logs": [],
                    "curve": [],
                    "result": {},
                    "stages": _new_stages(),
                    "error": "",
                    "config": config,
                }
            )
        self._thread = threading.Thread(target=self._run, args=(config,), daemon=True)
        self._thread.start()
        return {"ok": True}

    def stop(self) -> dict:
        self._stop_event.set()
        with self._lock:
            self._state["stage"] = "正在停止…"
        return {"ok": True}

    def _log(self, text: str, kind: str = "info") -> None:
        elapsed = round(time.time() - getattr(self, "_started_ts", time.time()), 1)
        with self._lock:
            self._state["logs"].append({"time": _now(), "text": text, "kind": kind, "elapsed": elapsed})
            self._state["logs"] = self._state["logs"][-60:]

    def _progress(self, done: int, total: int, stage: str) -> None:
        with self._lock:
            self._state["progress"] = round(done / max(1, total), 4)
            self._state["stage"] = stage
            self._state["seconds"] = round(time.time() - self._started_ts, 1)

    def _stage(self, key: str, status: str, detail: str = "") -> None:
        with self._lock:
            _mark_stage(self._state["stages"], key, status, detail)

    def _run(self, config: dict) -> None:
        self._started_ts = time.time()
        kind = config["kind"]
        try:
            self._log("读取知识库并展开样本")
            self._stage("prepare", "active")
            samples = trainer.build_samples()
            train, val, _test = _read_split("train"), _read_split("val"), _read_split("test")
            if not train:
                train, val, test = trainer.split_samples(samples, DEFAULT_SEED)
                trainer.write_splits(train, val, test)
            self._stage("prepare", "done", f"训练集 {len(train)} / 验证集 {len(val)} 条")
            self._progress(1, 12, f"样本就绪：train={len(train)} val={len(val)}")
            self._log(f"训练集 {len(train)} 条 / 验证集 {len(val)} 条")

            self._stage("vectorize", "active")
            vectorizer = TfidfVectorizer(**VECTORIZER_KWARGS)
            x_train = vectorizer.fit_transform([row["text"] for row in train])
            x_val = vectorizer.transform([row["text"] for row in val])
            y_train = [row["faq"] for row in train]
            y_val = [row["faq"] for row in val]
            self._stage("vectorize", "done", f"特征维度 {x_train.shape[1]}")
            self._progress(2, 12, "向量化完成")
            self._log(f"字符 TF-IDF 特征维度：{x_train.shape[1]}")

            candidates = MODEL_KINDS[kind]["candidates"]
            self._stage("scan", "active", f"共 {len(candidates)} 组参数")
            best = None
            for i, value in enumerate(candidates):
                if self._stop_event.is_set():
                    self._stage("scan", "stopped", "训练被手动停止")
                    self._finish("stopped", "训练已停止")
                    return
                self._stage("scan", "active", f"候选 {i + 1}/{len(candidates)} 训练中（{MODEL_KINDS[kind]['param']}={float(value):g}）")
                if kind == "tfidf_lr":
                    clf = LogisticRegression(max_iter=5000, C=float(value), n_jobs=-1)
                elif kind == "tfidf_rf":
                    clf = RandomForestClassifier(n_estimators=int(value), random_state=DEFAULT_SEED, n_jobs=-1)
                else:
                    clf = KNeighborsClassifier(n_neighbors=int(value), metric="cosine", weights="distance")
                clf.fit(x_train, y_train)
                train_proba = clf.predict_proba(x_train)
                val_proba = clf.predict_proba(x_val)
                labels = list(clf.classes_)
                train_acc = float(np.mean([labels[int(np.argmax(row))] == y_train[idx] for idx, row in enumerate(train_proba)]))
                val_acc = float(np.mean([labels[int(np.argmax(row))] == y_val[idx] for idx, row in enumerate(val_proba)]))
                train_loss = float(log_loss(y_train, train_proba, labels=labels))
                val_loss = float(log_loss(y_val, val_proba, labels=labels))
                with self._lock:
                    self._state["curve"].append(
                        {
                            "step": len(self._state["curve"]) + 1,
                            "param": float(value),
                            "train_loss": round(train_loss, 4),
                            "val_loss": round(val_loss, 4),
                            "train_acc": round(train_acc, 4),
                            "val_acc": round(val_acc, 4),
                        }
                    )
                self._log(
                    f"{MODEL_KINDS[kind]['param']}={value:g} | 训练损失 {train_loss:.4f} | 验证损失 {val_loss:.4f} | 验证准确率 {val_acc:.4f}"
                )
                self._stage("scan", "active", f"候选 {i + 1}/{len(candidates)} 完成 · 验证准确率 {val_acc:.4f}")
                self._progress(3 + i, 3 + len(candidates) + 3, f"候选 {i + 1}/{len(candidates)} 完成")
                if best is None or val_acc > best["val_acc"]:
                    best = {"value": float(value), "clf": clf, "val_acc": val_acc, "val_loss": val_loss}

            if self._stop_event.is_set():
                self._finish("stopped", "训练已停止")
                return

            self._stage("scan", "done", f"最佳 {MODEL_KINDS[kind]['param']}={best['value']:g} · 验证准确率 {best['val_acc']:.4f}")
            self._stage("topic", "active")
            topic_c = 8.0
            topic_clf = LogisticRegression(max_iter=5000, C=topic_c, n_jobs=-1)
            topic_clf.fit(x_train, [row["topic"] for row in train])
            topic_acc = float(np.mean(topic_clf.predict(x_val) == np.array([row["topic"] for row in val])))
            self._log(f"主题分类器完成（C={topic_c:g}，验证准确率 {topic_acc:.4f}）")
            self._stage("topic", "done", f"验证准确率 {topic_acc:.4f}")
            self._progress(3 + len(candidates) + 1, 3 + len(candidates) + 3, "主题分类器完成")

            metrics = _read_json(METRICS_PATH) or {}
            package = {
                "version": 1,
                "vectorizer": vectorizer,
                "faq_clf": best["clf"],
                "topic_clf": topic_clf,
                "alpha": 0.6,
                "trained_at": _now(),
                "train_size": len(train),
                "test_size": len(val),
                "faq_c": best["value"] if kind == "tfidf_lr" else 0,
                "topic_c": topic_c,
                "kind": kind,
                "val_top1": round(best["val_acc"], 4),
                "val_loss": round(best["val_loss"], 4),
                "feature_dim": int(x_train.shape[1]),
            }
            self._stage("save", "active", "写入 joblib 与 index.json")
            joblib.dump(package, CURRENT_PATH)
            size = CURRENT_PATH.stat().st_size
            metrics.update(
                {
                    "generated_at": datetime.now().isoformat(timespec="seconds"),
                    "seed": DEFAULT_SEED,
                    "model_file": "data/models/faq_clf.joblib",
                    "model_size_kb": round(size / 1024, 1),
                }
            )
            _write_json(METRICS_PATH, metrics)
            index = _model_index()
            index["current"] = CURRENT_PATH.name
            self._progress(3 + len(candidates) + 2, 3 + len(candidates) + 3, "写入模型文件")
            self._log(f"模型已保存：faq_clf.joblib（{size / 1024:.1f} KB）")
            _write_json(INDEX_PATH, index)
            self._reload_active_model()
            self._stage("save", "done", f"faq_clf.joblib · {size / 1024:.1f} KB")
            self._finish(
                "done",
                "训练完成",
                result={
                    "kind": kind,
                    "param": best["value"],
                    "val_top1": round(best["val_acc"], 4),
                    "val_loss": round(best["val_loss"], 4),
                    "topic_acc": round(topic_acc, 4),
                    "size_kb": round(size / 1024, 1),
                },
            )
        except Exception as exc:  # pragma: no cover - 训练线程内的兜底
            self._log(f"训练失败：{exc}", "error")
            with self._lock:
                for row in self._state["stages"]:
                    if row["status"] == "active":
                        row["status"] = "error"
                        row["detail"] = str(exc)[:120]
            self._finish("error", f"训练失败：{exc}")

    def _finish(self, status: str, stage: str, result: dict | None = None) -> None:
        with self._lock:
            self._state.update(
                {
                    "status": status,
                    "running": False,
                    "stage": stage,
                    "progress": 1.0 if status != "stopped" else self._state["progress"],
                    "finished_at": _now(),
                    "seconds": round(time.time() - self._started_ts, 1),
                }
            )
            if result:
                self._state["result"] = result
            stages = self._state["stages"]
            if status == "done":
                for row in stages:
                    if row["status"] != "done":
                        row["status"] = "done"
            elif status == "stopped":
                for row in stages:
                    if row["status"] == "active":
                        row["status"] = "stopped"

    # ---------- 模型库 ----------
    def list_models(self) -> dict:
        index = _model_index()
        models = []
        for item in index["models"]:
            path = MODEL_DIR / item.get("file", "")
            if not path.exists():
                continue
            stat = path.stat()
            models.append(
                {
                    **item,
                    "size": stat.st_size,
                    "size_kb": round(stat.st_size / 1024, 1),
                    "created": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                    "is_current": item.get("file") == index.get("current"),
                }
            )
        models.sort(key=lambda row: row["created"], reverse=True)
        return {"ok": True, "models": models, "current": index.get("current", "")}

    def save_model(self, name: str) -> dict:
        name = (name or "").strip() or "faq_model"
        safe = "".join(ch for ch in name if ch.isalnum() or ch in "-_") or "faq_model"
        target = MODEL_DIR / f"{safe}.joblib"
        if not CURRENT_PATH.exists():
            return {"ok": False, "message": "当前没有可用模型，请先训练"}
        shutil.copyfile(CURRENT_PATH, target)
        package = joblib.load(CURRENT_PATH) if CURRENT_PATH.exists() else {}
        index = _model_index()
        index["models"] = [item for item in index["models"] if item.get("file") != target.name]
        index["models"].append(
            {
                "name": safe,
                "file": target.name,
                "kind": package.get("kind", "tfidf_lr"),
                "note": "训练平台保存",
            }
        )
        _write_json(INDEX_PATH, index)
        return {"ok": True, "name": safe, "file": target.name, "size_kb": round(target.stat().st_size / 1024, 1)}

    def load_model(self, file: str) -> dict:
        path = MODEL_DIR / Path(file).name
        if not path.exists():
            return {"ok": False, "message": "模型不存在"}
        shutil.copyfile(path, CURRENT_PATH)
        index = _model_index()
        index["current"] = CURRENT_PATH.name
        _write_json(INDEX_PATH, index)
        self._reload_active_model()
        return {"ok": True, "current": CURRENT_PATH.name}

    def delete_model(self, file: str) -> dict:
        safe = Path(file).name
        if safe == CURRENT_PATH.name:
            return {"ok": False, "message": "当前模型不可删除，请先加载其他模型"}
        path = MODEL_DIR / safe
        if not path.exists():
            return {"ok": False, "message": "模型不存在"}
        path.unlink()
        index = _model_index()
        index["models"] = [item for item in index["models"] if item.get("file") != safe]
        _write_json(INDEX_PATH, index)
        return {"ok": True}

    def export_onnx(self, file: str = "") -> dict:
        """把当前模型导出为 ONNX；环境缺少 skl2onnx 时给出明确提示。"""
        try:
            from skl2onnx import convert_sklearn  # type: ignore
            from skl2onnx.common.data_types import StringTensorType  # type: ignore
            from sklearn.pipeline import Pipeline
        except Exception:
            return {
                "ok": False,
                "message": "当前环境未安装 skl2onnx，无法导出 ONNX；可改用 .joblib 导出（按钮“下载”）。安装命令：py -3 -m pip install skl2onnx onnx",
            }
        source = MODEL_DIR / Path(file).name if file else CURRENT_PATH
        if not source.exists():
            return {"ok": False, "message": "模型不存在"}
        package = joblib.load(source)
        pipeline = Pipeline([("tfidf", package["vectorizer"]), ("clf", package["faq_clf"])])
        try:
            onnx_model = convert_sklearn(pipeline, initial_types=[("text", StringTensorType([1, 1]))])
        except Exception as exc:  # pragma: no cover - 转换失败时保留可读错误
            return {"ok": False, "message": f"ONNX 转换失败：{exc}"}
        target = source.with_suffix(".onnx")
        target.write_bytes(onnx_model.SerializeToString())
        return {"ok": True, "file": target.name, "size_kb": round(target.stat().st_size / 1024, 1)}

    def set_reload_hook(self, hook) -> None:
        """注册进程内模型回载钩子，避免 import web_demo 时拿到 __main__ 的另一份实例。"""
        self._reload_hook = hook

    def _reload_active_model(self) -> None:
        if callable(self._reload_hook):
            try:
                self._reload_hook()
                return
            except Exception:
                pass
        try:
            import web_demo  # noqa: F401  (仅用于刷新全局重排器)

            reranker = getattr(web_demo, "ML_RERANKER", None)
            if reranker is not None and hasattr(reranker, "reload"):
                reranker.reload()
        except Exception:
            pass

    # ---------- 推理 ----------
    def predict(self, question: str) -> dict:
        text = (question or "").strip()
        if not text:
            return {"ok": False, "message": "请输入问题"}
        if not CURRENT_PATH.exists():
            return {"ok": False, "message": "当前没有可用模型，请先训练"}
        package = joblib.load(CURRENT_PATH)
        vectorizer = package["vectorizer"]
        faq_clf = package["faq_clf"]
        topic_clf = package["topic_clf"]
        matrix = vectorizer.transform([text])
        proba = faq_clf.predict_proba(matrix)[0]
        classes = [int(value) for value in faq_clf.classes_]
        order = np.argsort(-proba)[:3]
        predicted_topic = TOPIC_TITLES.get(str(topic_clf.predict(matrix)[0]), str(topic_clf.predict(matrix)[0]))
        top3 = [
            {
                "faq": classes[int(index)],
                "question": self._faq_question(classes[int(index)]),
                "answer": self._faq_answer(classes[int(index)]),
                "topic": predicted_topic,
                "prob": round(float(proba[int(index)]), 4),
            }
            for index in order
        ]
        topic_proba = topic_clf.predict_proba(matrix)[0]
        topic_classes = list(topic_clf.classes_)
        topic_order = np.argsort(-topic_proba)[:3]
        return {
            "ok": True,
            "question": text,
            "answer": top3[0]["answer"] if top3 else "",
            "matched_faq": top3[0]["faq"] if top3 else None,
            "matched_question": top3[0]["question"] if top3 else "",
            "top3": top3,
            "topic": TOPIC_TITLES.get(str(topic_classes[int(topic_order[0])]), str(topic_classes[int(topic_order[0])])),
            "topic_top3": [
                {"topic": TOPIC_TITLES.get(str(topic_classes[int(index)]), str(topic_classes[int(index)])), "prob": round(float(topic_proba[int(index)]), 4)}
                for index in topic_order
            ],
            "confidence": top3[0]["prob"] if top3 else 0.0,
        }

    def _faq_row(self, faq: int):
        from src.data_utils import load_faq

        df = load_faq(trainer.DATA_PATH)
        try:
            return df[df["faq"] == faq].iloc[0]
        except Exception:
            return None

    def _faq_question(self, faq: int) -> str:
        row = self._faq_row(faq)
        return str(row["question"]) if row is not None else f"FAQ {faq}"

    def _faq_answer(self, faq: int) -> str:
        row = self._faq_row(faq)
        return str(row["answer"]) if row is not None else ""


PLATFORM = TrainingPlatform()
