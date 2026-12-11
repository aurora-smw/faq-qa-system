import asyncio
import csv
import io
import json
import os
import threading
import uuid
from datetime import datetime
from html import escape
from pathlib import Path
from typing import List
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field

from src.data_utils import expand_questions, load_faq
from src.guardrails import inspect_question
from src.llm import generate_answer as generate_ai_answer, get_ai_config
from src.ml import ModelReranker
from src.retriever import FAQRetriever

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "faq_knowledge_base.csv"
WEB_DIR = BASE_DIR / "web_static"


def load_local_env() -> None:
    """Load simple KEY=VALUE lines from .env without extra dependencies."""
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip().lstrip("\ufeff")
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and not os.environ.get(key):
            os.environ[key] = value


load_local_env()

_df = load_faq(DATA_PATH)
_items = expand_questions(_df)
_retriever = FAQRetriever()
_retriever.build_index(_items)
_ml = ModelReranker()

FAQ_COUNT = len(_df)
SAMPLE_COUNT = len(_items)
ALIAS_COUNT = sum(1 for item in _items if item.get("source") == "alias")

DASHBOARD_PATH = BASE_DIR / "data" / "eval_dashboard.json"
TOPIC_PATH = BASE_DIR / "data" / "faq_topics.json"
FEEDBACK_PATH = Path(os.environ.get("FAQ_FEEDBACK_PATH") or (BASE_DIR / "data" / "feedback.jsonl"))
FEEDBACK_LOCK = threading.Lock()
PENDING_PATH = Path(os.environ.get("FAQ_PENDING_PATH") or (BASE_DIR / "data" / "pending_faqs.json"))
ADMIN_TOKEN = os.environ.get("FAQ_ADMIN_TOKEN", "")
AUDIT_PATH = Path(os.environ.get("FAQ_AUDIT_PATH") or (BASE_DIR / "data" / "admin_audit.jsonl"))
AUDIT_LOCK = threading.Lock()
PWA_ICONS = {"icon-192.png", "icon-512.png", "apple-touch-icon.png"}


def _load_dashboard() -> dict:
    if not DASHBOARD_PATH.exists():
        return {}
    try:
        return json.loads(DASHBOARD_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def feedback_summary() -> dict:
    total = helpful = 0
    if FEEDBACK_PATH.exists():
        try:
            lines = FEEDBACK_PATH.read_text(encoding="utf-8").splitlines()
        except OSError:
            lines = []
        for line in lines:
            try:
                item = json.loads(line)
            except (ValueError, TypeError):
                continue
            if not isinstance(item, dict) or "helpful" not in item:
                continue
            total += 1
            if item.get("helpful") is True:
                helpful += 1
    return {
        "total": total,
        "helpful": helpful,
        "not_helpful": total - helpful,
        "satisfaction_rate": round(helpful / total, 4) if total else 0.0,
    }


def _load_topic_map() -> dict:
    if not TOPIC_PATH.exists():
        return {}
    try:
        raw = json.loads(TOPIC_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    mapping = {}
    for key, value in raw.items():
        try:
            mapping[int(key)] = str(value)
        except (TypeError, ValueError):
            continue
    return mapping


def kb_payload() -> dict:
    topic_map = _load_topic_map()
    items: List[dict] = []
    for row in _df.to_dict("records"):
        try:
            faq_id = int(str(row.get("faq", "")).strip())
        except (TypeError, ValueError):
            continue
        aliases = [part.strip() for part in str(row.get("aliases") or "").split("|") if part.strip()]
        items.append({
            "id": faq_id,
            "question": str(row.get("question") or "").strip(),
            "answer": str(row.get("answer") or "").strip(),
            "aliases": aliases,
            "topic": topic_map.get(faq_id, "other"),
        })
    counts: dict = {}
    for item in items:
        counts[item["topic"]] = counts.get(item["topic"], 0) + 1
    topics = []
    for group in TOPIC_GROUPS:
        key = group["key"]
        topics.append({
            "key": key,
            "title": group["title"],
            "desc": group["desc"],
            "icon": group["icon"],
            "count": counts.get(key, 0),
        })
    if counts.get("other"):
        topics.append({"key": "other", "title": "其他", "desc": "未分类的常见问题", "icon": "📌", "count": counts["other"]})
    return {
        "ok": True,
        "topics": topics,
        "items": items,
        "counts": {"faq": FAQ_COUNT, "samples": SAMPLE_COUNT, "aliases": ALIAS_COUNT},
    }


def feedback_stats(limit: int = 20) -> dict:
    records: List[dict] = []
    if FEEDBACK_PATH.exists():
        try:
            lines = FEEDBACK_PATH.read_text(encoding="utf-8").splitlines()
        except OSError:
            lines = []
        for line in lines:
            try:
                item = json.loads(line)
            except (ValueError, TypeError):
                continue
            if not isinstance(item, dict) or "helpful" not in item:
                continue
            records.append({
                "timestamp": str(item.get("timestamp") or ""),
                "question": str(item.get("question") or "")[:120],
                "matched_question": str(item.get("matched_question") or "")[:120],
                "helpful": bool(item.get("helpful")),
                "answer_origin": str(item.get("answer_origin") or ""),
            })
    recent = list(reversed(records))[:limit]
    return {
        "ok": True,
        "summary": feedback_summary(),
        "recent": recent,
        "available": FEEDBACK_PATH.exists(),
    }


def append_feedback(request) -> None:
    record = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "question": request.question.strip()[:500],
        "answer": request.answer.strip()[:1000],
        "matched_question": request.matched_question.strip()[:200],
        "helpful": bool(request.helpful),
        "comment": request.comment.strip()[:200],
        "answer_origin": request.answer_origin.strip()[:40],
        "ai_used": bool(request.ai_used),
    }
    with FEEDBACK_LOCK:
        FEEDBACK_PATH.parent.mkdir(parents=True, exist_ok=True)
        with FEEDBACK_PATH.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

def _client_host(request: Request) -> str:
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def audit_event(action: str, detail: dict, request: Request = None) -> None:
    """Append an admin audit record without ever storing the token."""
    record = {
        "at": datetime.now().isoformat(timespec="seconds"),
        "action": str(action)[:40],
        "client": _client_host(request) if request else "system",
        "detail": detail,
    }
    try:
        with AUDIT_LOCK:
            AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
            with AUDIT_PATH.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        pass


def audit_summary(limit: int = 12) -> List[dict]:
    if not AUDIT_PATH.exists():
        return []
    try:
        lines = AUDIT_PATH.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    records: List[dict] = []
    for line in lines[-max(1, limit):]:
        try:
            item = json.loads(line)
        except (TypeError, ValueError):
            continue
        if isinstance(item, dict):
            records.append(item)
    return list(reversed(records))


TOPIC_GROUPS = [
    {
        "key": "study",
        "title": "教务学习",
        "desc": "成绩、选课、考试、学分",
        "icon": "📘",
        "questions": ["成绩在哪里看？", "选修课在哪里选？", "考试时间在哪里看？", "英文成绩单怎么开？", "如何申请成绩单打印？", "如何申请课程免修？", "如何申请课程替代？", "如何申请学分认定？", "如何查询第二课堂学分？", "英文在读证明怎么开？"],
    },
    {
        "key": "life",
        "title": "校园生活",
        "desc": "宿舍、校园卡、学生证、校车",
        "icon": "🏫",
        "questions": ["宿舍坏了怎么报修？", "学生证丢了怎么补办？", "校园卡丢了怎么办？", "校车时间在哪里看？", "校园卡怎么充值？", "宿舍门禁时间是什么时候？", "手机号怎么换绑？", "教务系统账号被锁怎么办？", "如何修改教务系统密码？", "系统问题怎么反馈？"],
    },
    {
        "key": "aid",
        "title": "资助发展",
        "desc": "奖学金、助学金、勤工助学、综合测评",
        "icon": "🎓",
        "questions": ["如何申请奖学金？", "助学贷款怎么办理？", "勤工助学怎么申请？", "贫困生认定怎么申请？", "助学金什么时候发？", "综合测评在哪里查？", "如何申请综合测评复核？", "校园活动怎么报名？", "如何申请志愿服务时长认定？", "毕业手续怎么办理？"],
    },
    {
        "key": "library",
        "title": "图书自习",
        "desc": "图书馆、自习室、空教室",
        "icon": "📚",
        "questions": ["自习室怎么预约？", "空教室在哪里查？", "座位预约能取消吗？", "借过哪些书怎么查？", "图书馆怎么进？", "图书馆座位在哪里预约？", "图书馆借书什么时候还？", "图书逾期了怎么办？", "图书馆开放时间是几点？", "电子资源怎么访问？"],
    },
    {
        "key": "career",
        "title": "就业服务",
        "desc": "招聘、推荐表、三方协议、就业指导",
        "icon": "💼",
        "questions": ["就业推荐表怎么弄？", "三方协议怎么办理？", "校园招聘在哪里看？", "就业咨询怎么预约？", "如何预约就业指导咨询？", "实习信息在哪里看？", "简历指导在哪里约？", "就业协议丢了怎么办？", "毕业去向怎么填？", "档案去向在哪里查？"],
    },
    {
        "key": "health",
        "title": "心理医疗",
        "desc": "心理咨询、校医院、医保",
        "icon": "💚",
        "questions": ["心理咨询怎么预约？", "校医院怎么看病？", "医保怎么报销？", "心理咨询要钱吗？", "如何申请心理咨询？", "校医院挂号怎么挂？", "校医院开放时间？", "发烧了去哪里看？", "医保卡怎么绑定？", "体检结果在哪里查？"],
    },
]

app = FastAPI(title="FAQ 智能问答系统")


class AskRequest(BaseModel):
    question: str = ""
    ai: int = 0
    rerank: int = 0
    history: List[dict] = Field(default_factory=list)


class FeedbackRequest(BaseModel):
    question: str = ""
    answer: str = ""
    matched_question: str = ""
    helpful: bool = True
    comment: str = ""
    answer_origin: str = "faq"
    ai_used: bool = False


class ImportRequest(BaseModel):
    csv_text: str = ""


class ReviewRequest(BaseModel):
    id: str = ""
    action: str = "approve"


def _clean_history(history: List[dict]) -> List[dict]:
    cleaned: List[dict] = []
    for item in (history or [])[-6:]:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "").strip()
        content = str(item.get("content") or "").strip()
        if role not in {"user", "assistant"} or not content:
            continue
        cleaned.append({"role": role, "content": content[:300]})
    return cleaned


def read_asset(name: str) -> str:
    path = WEB_DIR / name
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def _load_pending() -> List[dict]:
    if not PENDING_PATH.exists():
        return []
    try:
        data = json.loads(PENDING_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [item for item in data if isinstance(item, dict)]


def _save_pending(items: List[dict]) -> None:
    PENDING_PATH.parent.mkdir(parents=True, exist_ok=True)
    PENDING_PATH.write_text(
        json.dumps(items, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _check_admin(request: Request) -> bool:
    if not ADMIN_TOKEN:
        return True
    return request.headers.get("x-admin-token", "") == ADMIN_TOKEN


def _reload_index() -> None:
    global _df, _items, _retriever, FAQ_COUNT, SAMPLE_COUNT, ALIAS_COUNT
    _df = load_faq(DATA_PATH)
    _items = expand_questions(_df)
    _retriever = FAQRetriever()
    _retriever.build_index(_items)
    FAQ_COUNT = len(_df)
    SAMPLE_COUNT = len(_items)
    ALIAS_COUNT = sum(1 for item in _items if item.get("source") == "alias")


def _import_csv(csv_text: str) -> dict:
    raw = str(csv_text or "").lstrip("\ufeff")
    if not raw.strip():
        return {"ok": False, "message": "CSV 内容为空。"}
    reader = csv.DictReader(io.StringIO(raw))
    if not reader.fieldnames:
        return {"ok": False, "message": "没有识别到 CSV 表头。"}
    field_map = {}
    aliases = {
        "question": "question", "问题": "question",
        "answer": "answer", "答案": "answer",
        "aliases": "aliases", "别名": "aliases", "扩展问法": "aliases",
        "faq": "faq", "编号": "faq",
    }
    for field in reader.fieldnames:
        key = str(field or "").strip().lower()
        if key in aliases:
            field_map[aliases[key]] = field
    if "question" not in field_map or "answer" not in field_map:
        return {"ok": False, "message": "CSV 至少需要 question/问题 和 answer/答案 两列。"}

    rows = list(reader)
    if len(rows) > 200:
        return {"ok": False, "message": "一次最多导入 200 行，请拆分文件。"}

    existing = {
        str(value).strip().casefold()
        for value in _df["question"].astype(str).tolist()
        if str(value).strip()
    }
    pending = _load_pending()
    existing_pending = {
        str(item.get("question") or "").strip().casefold()
        for item in pending
    }
    accepted, rejected, duplicates = [], [], []
    seen = set()
    for index, row in enumerate(rows, start=2):
        question = str(row.get(field_map["question"]) or "").strip()
        answer = str(row.get(field_map["answer"]) or "").strip()
        alias_text = (
            str(row.get(field_map.get("aliases", "")) or "").strip()
            if field_map.get("aliases") else ""
        )
        key = question.casefold()
        if not question or not answer:
            rejected.append({"line": index, "reason": "问题或答案为空"})
            continue
        if len(question) > 200 or len(answer) > 2000 or len(alias_text) > 500:
            rejected.append({"line": index, "reason": "字段超长"})
            continue
        if key in existing or key in existing_pending or key in seen:
            duplicates.append({"line": index, "question": question})
            continue
        seen.add(key)
        accepted.append({
            "id": uuid.uuid4().hex[:10],
            "question": question,
            "answer": answer,
            "aliases": alias_text,
            "created_at": datetime.now().isoformat(timespec="seconds"),
        })
    if accepted:
        _save_pending(pending + accepted)
    return {
        "ok": True,
        "received": len(rows),
        "accepted": len(accepted),
        "duplicates": len(duplicates),
        "rejected": len(rejected),
        "duplicate_rows": duplicates[:20],
        "rejected_rows": rejected[:20],
        "pending_count": len(pending) + len(accepted),
    }


def confidence_label(score: float) -> str:
    if score >= 0.75:
        return "高置信匹配"
    if score >= 0.45:
        return "可参考匹配"
    return "低置信提示"


def confidence_class(score: float) -> str:
    if score >= 0.75:
        return "good"
    if score >= 0.45:
        return "mid"
    return "low"


def ask_payload(question: str) -> dict:
    question = question.strip()
    if not question:
        return {"ok": False, "message": "请输入问题后再提交。"}

    results = _retriever.search(question, top_k=3)
    best = results[0]
    answer = best.answer if best.score >= 0.45 else "未找到足够匹配的问题，请尝试换一种问法。"
    return {
        "ok": True,
        "question": question,
        "answer": answer,
        "answer_origin": "faq",
        "ai_requested": False,
        "ai_used": False,
        "matched_question": best.matched_question,
        "score": round(best.score, 4),
        "score_text": f"{best.score:.4f}",
        "confidence": confidence_label(best.score),
        "level": confidence_class(best.score),
        "message": "" if best.score >= 0.45 else "当前匹配度较低，建议尝试更完整的问题描述。",
        "candidates": [
            {
                "rank": index,
                "question": item.matched_question,
                "score": round(item.score, 4),
                "source": "标准问题" if item.source == "standard" else "扩展问法",
                "level": confidence_class(item.score),
            }
            for index, item in enumerate(results, start=1)
        ],
    }


def _apply_rerank(payload: dict, question: str) -> dict:
    """可选的模型重排：对检索 Top-5 候选按检索分与模型概率融合排序。"""
    if not payload.get("ok") or not _ml.ready:
        return payload
    results = _retriever.search(question, top_k=5)
    if len(results) < 2:
        return payload
    ordered = _ml.rerank(question, results)
    if not ordered:
        return payload
    best = ordered[0]
    valid = best.score >= 0.45
    answer = best.answer if valid else "未找到足够匹配的问题，请尝试换一种问法。"
    payload["matched_question"] = best.matched_question
    payload["answer"] = answer
    payload["score"] = round(best.score, 4)
    payload["score_text"] = f"{best.score:.4f}"
    payload["confidence"] = confidence_label(best.score)
    payload["level"] = confidence_class(best.score)
    payload["message"] = "" if valid else "当前匹配度较低，建议尝试更完整的问题描述。"
    payload["candidates"] = [
        {
            "rank": index,
            "question": item.matched_question,
            "score": round(item.score, 4),
            "source": "标准问题" if item.source == "standard" else "扩展问法",
            "level": confidence_class(item.score),
            "ml_prob": getattr(item, "ml_prob", 0.0),
        }
        for index, item in enumerate(ordered[:3], start=1)
    ]
    payload["ml"] = {
        "applied": True,
        "alpha": round(_ml.alpha, 2),
        "top1_changed": int(ordered[0].faq_id != results[0].faq_id),
        "candidate_pool": len(results),
    }
    return payload


def _contextualize_question(question: str, history: List[dict]) -> str:
    text = str(question or "").strip()
    if not text or not history:
        return text
    last_user = ""
    for item in reversed(history):
        if item.get("role") == "user" and str(item.get("content") or "").strip():
            last_user = str(item["content"]).strip()
            break
    if not last_user:
        return text
    if text.startswith(("那", "这个", "它", "还", "再", "然后")) or text in {
        "需要什么材料", "要什么材料", "具体怎么办", "在哪里办", "什么时候",
    }:
        return last_user + " " + text
    return text


def handle_ask(question: str, ai: int = 0, history: List[dict] = None, rerank: int = 0) -> dict:
    guard = inspect_question(question)
    if not guard["allowed"]:
        return {
            "ok": False,
            "question": str(question or "").strip(),
            "answer": guard["reason"],
            "answer_origin": "guardrail",
            "ai_requested": bool(ai),
            "ai_used": False,
            "matched_question": "",
            "score": 0.0,
            "score_text": "0.0000",
            "confidence": "低置信提示",
            "level": "low",
            "message": guard["reason"],
            "blocked": True,
            "guard_category": guard["category"],
            "candidates": [],
        }
    clean_history = _clean_history(history or [])
    retrieval_question = _contextualize_question(question, clean_history)
    payload = ask_payload(retrieval_question)
    if rerank:
        payload = _apply_rerank(payload, retrieval_question)
    payload["question"] = str(question or "").strip() or retrieval_question
    payload["ai_requested"] = bool(ai)
    payload["history_count"] = len(clean_history)
    if ai and payload.get("ok") and float(payload.get("score", 0)) >= 0.45:
        generated = generate_ai_answer(
            str(payload.get("question", "")),
            str(payload.get("answer", "")),
            payload.get("candidates") or [],
            history=clean_history,
        )
        if generated.get("ok"):
            payload["original_answer"] = payload["answer"]
            payload["answer"] = generated["answer"]
            payload["answer_origin"] = "model"
            payload["ai_used"] = True
            payload["ai_model"] = generated.get("model", "")
        else:
            payload["ai_error"] = generated.get("error", "模型调用失败")
    return payload


def render_topic_tabs() -> str:
    tabs: List[str] = []
    for idx, topic in enumerate(TOPIC_GROUPS):
        active = " active" if idx == 0 else ""
        pressed = "true" if idx == 0 else "false"
        tabs.append(
            f'<button class="topic-item{active}" type="button" data-topic="{escape(topic["key"])}" aria-pressed="{pressed}">'
            f'<span class="topic-icon">{escape(topic["icon"])}</span>'
            f'<span class="topic-copy"><strong>{escape(topic["title"])}</strong><small>{escape(topic["desc"])}</small></span>'
            f'<span class="topic-count">{len(topic["questions"])}</span>'
            "</button>"
        )
    return "".join(tabs)


def render_suggestions() -> str:
    topic = TOPIC_GROUPS[0]
    cards: List[str] = []
    for idx, question in enumerate(topic["questions"][:4], start=1):
        cards.append(
            f'<button class="suggestion-card" type="button" data-question="{escape(question)}">'
            f'<span class="suggestion-icon">{escape(topic["icon"])}</span>'
            f'<span class="suggestion-copy"><strong>{escape(question)}</strong>'
            f'<small>{escape(topic["title"])} · 示例 {idx:02d}</small></span>'
            '<span class="suggestion-arrow">→</span>'
            "</button>"
        )
    return "".join(cards)


def render_quick_mini() -> str:
    picks = [
        TOPIC_GROUPS[0]["questions"][0],
        TOPIC_GROUPS[3]["questions"][0],
    ]
    items: List[str] = []
    for idx, question in enumerate(picks, start=1):
        items.append(
            f'<button class="mini-question" type="button" data-question="{escape(question)}">'
            f'<span class="mini-index">{idx:02d}</span>'
            f'<span>{escape(question)}</span>'
            '<span class="mini-arrow">→</span>'
            "</button>"
        )
    return "".join(items)


def render_page() -> str:
    topic_tabs = render_topic_tabs()
    suggestions = render_suggestions()
    quick_mini = render_quick_mini()
    topic_json = json.dumps(TOPIC_GROUPS, ensure_ascii=False)
    page_css = read_asset("app.css")
    page_js = read_asset("app.js")

    return f"""
    <!doctype html>
    <html lang="zh-CN">
      <head>
        <meta charset="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <meta name="theme-color" content="#667eea" />
        <meta name="application-name" content="FAQ 智答" />
        <meta name="apple-mobile-web-app-capable" content="yes" />
        <meta name="apple-mobile-web-app-status-bar-style" content="default" />
        <link rel="manifest" href="/manifest.webmanifest" />
        <link rel="apple-touch-icon" href="/icons/apple-touch-icon.png" />
        <title>校园 FAQ 智能助理</title>
        <style>{page_css}</style>
      </head>
      <body>
        <header class="topnav" id="topNav">
          <div class="topnav-inner">
            <a class="nav-brand" href="#/ask" aria-label="FAQ 智答首页">
              <span class="nav-brand-logo">✦</span>
              <span class="nav-brand-copy">
                <strong>FAQ 智答</strong>
                <small>Campus Knowledge Assistant</small>
              </span>
            </a>
            <nav class="nav-tabs" aria-label="功能导航">
              <a class="nav-tab is-active" href="#/ask" data-view="ask" aria-current="page">智能问答</a>
              <a class="nav-tab" href="#/kb" data-view="kb">知识库</a>
              <a class="nav-tab" href="#/eval" data-view="eval">效果评估</a>
              <a class="nav-tab" href="#/fb" data-view="fb">反馈统计</a>
              <a class="nav-tab" href="#/about" data-view="about">关于</a>
            </nav>
            <a class="nav-admin" href="/admin" target="_blank" rel="noopener">管理后台 ↗</a>
          </div>
        </header>

        <main id="views" class="views">
          <section id="view-ask" class="view is-active" data-view="ask">
            <div class="app-shell">
          <aside class="sidebar glass" aria-label="知识主题">
            <button id="newChatBtn" class="new-chat-btn" type="button">
              <span class="new-chat-plus">＋</span>新建对话
            </button>

            <div class="side-section-label"><span>知识主题</span><span>6 类</span></div>
            <nav id="topicTabs" class="topic-list" aria-label="FAQ 主题分类">{topic_tabs}</nav>

            <div class="side-section-label quick-label"><span>热门问题</span><span>快速开始</span></div>
            <div id="quickMini" class="mini-questions">{quick_mini}</div>

            <div class="sidebar-footer">
              <div class="kb-card">
                <div class="kb-card-head"><span class="status-dot"></span>本地知识库已就绪</div>
                <div class="kb-stats">
                  <div class="kb-stat"><strong>{FAQ_COUNT}</strong><span>标准问答</span></div>
                  <div class="kb-stat"><strong>{SAMPLE_COUNT}</strong><span>检索样本</span></div>
                  <div class="kb-stat"><strong>{ALIAS_COUNT}</strong><span>别名问法</span></div>
                </div>
              </div>
            </div>
          </aside>

          <main class="chat-shell glass">
            <header class="chat-header">
              <div class="assistant-id">
                <div class="assistant-avatar">AI</div>
                <div class="assistant-title">
                  <h1>校园 FAQ 智能助理</h1>
                  <p>本地检索 · 可解释 Top-3 · 低置信度拒答</p>
                </div>
              </div>
              <div class="header-actions">
                <span class="online-pill"><span class="dot"></span>知识库在线</span>
                <button id="aiBtn" class="ai-btn" type="button" aria-pressed="false" title="可选：调用大模型润色答案">
                  <span class="ai-btn-icon">✦</span><span class="ai-btn-label">AI 增强</span>
                </button>
                <button id="mlBtn" class="ai-btn ml-btn" type="button" aria-pressed="false" title="可选：用本地训练的分类模型重排 Top-5 候选" disabled>
                  <span class="ai-btn-icon">◈</span><span class="ai-btn-label">模型重排</span>
                </button>
                <button id="clearChatBtn" class="clear-chat-btn" type="button">清除对话</button>
              </div>
            </header>

            <div id="chatWindow" class="chat-window">
              <section id="welcome" class="welcome">
                <div class="welcome-orb">✦</div>
                <h2>今天想了解什么？</h2>
                <p>告诉我你的校园问题，我会从 {FAQ_COUNT} 条标准 FAQ 与 {SAMPLE_COUNT} 条问法样本中检索最匹配的答案，并展示 Top-3 候选依据。</p>
                <div id="suggestionGrid" class="suggestion-grid">{suggestions}</div>
                <div class="welcome-footnote">
                  <span></span>本地运行 · 无需上传数据<span></span>中文问法优化<span></span>可解释检索
                </div>
              </section>
              <div id="messages" class="messages" aria-live="polite"></div>
            </div>

            <div class="composer-wrap">
              <form id="askForm" class="composer">
                <textarea id="questionInput" rows="1" placeholder="输入你的校园问题，例如：成绩在哪里看？" autocomplete="off"></textarea>
                <div class="composer-bottom">
                  <span class="composer-hint"><kbd>Enter</kbd> 发送 · <kbd>Shift</kbd> + <kbd>Enter</kbd> 换行</span>
                  <button id="stopBtn" class="stop-btn" type="button" aria-label="停止生成" hidden>停止</button>
                  <button id="sendBtn" class="send-btn" type="submit" aria-label="发送问题">↑</button>
                </div>
              </form>
              <p class="composer-disclaimer">回答来自本地 FAQ 知识库；相似度低于 0.45 时会提示换一种问法。</p>
            </div>
          </main>

          <aside class="inspector glass" aria-label="检索依据">
            <div class="inspector-head">
              <div>
                <span class="eyebrow">Explainable Retrieval</span>
                <h2>Top-3 候选问题</h2>
              </div>
              <span class="top3-badge">独立展示</span>
            </div>
            <div class="inspector-scroll">
              <div id="confidenceCard" class="confidence-card is-empty"></div>
              <div id="candidatePanel" class="candidate-list"></div>
            </div>
            <div class="inspector-note">
              <strong>为什么展示候选？</strong><br>
              Top-3 候选与回答分开呈现，方便解释系统为什么返回当前答案；点击候选问题可填入提问框继续追问。
            </div>
          </aside>
            </div>
          </section>

          <section id="view-kb" class="view page" data-view="kb">
            <header class="page-head">
              <div>
                <span class="eyebrow">Knowledge Base</span>
                <h1>知识库浏览</h1>
                <p>共 {FAQ_COUNT} 条标准 FAQ、{SAMPLE_COUNT} 条问法样本、{ALIAS_COUNT} 个别名问法。按主题筛选或搜索关键词，点「去提问」直接回到问答页。</p>
              </div>
              <div class="page-stats">
                <span><strong>{FAQ_COUNT}</strong><small>标准 FAQ</small></span>
                <span><strong>6</strong><small>知识主题</small></span>
                <span><strong>{SAMPLE_COUNT}</strong><small>检索样本</small></span>
              </div>
            </header>
            <div class="kb-toolbar">
              <input id="kbSearch" class="kb-search" type="search" placeholder="搜索问题、答案或同义问法…" autocomplete="off" />
              <div id="kbChips" class="kb-chips" aria-label="按主题筛选"></div>
            </div>
            <p id="kbCount" class="kb-count">正在加载知识库…</p>
            <div id="kbList" class="kb-list"></div>
          </section>

          <section id="view-eval" class="view page" data-view="eval">
            <header class="page-head">
              <div>
                <span class="eyebrow">Offline Evaluation</span>
                <h1>检索效果评估</h1>
                <p>留一法评估 · 同一份数据比较不同检索方案，数据由 tools/build_eval_dashboard.py 生成。</p>
              </div>
            </header>
            <div id="evalBody" class="metrics-body page-metrics">
              <div class="metrics-loading">正在加载评估结果…</div>
            </div>
          </section>

          <section id="view-fb" class="view page" data-view="fb">
            <header class="page-head">
              <div>
                <span class="eyebrow">Feedback Loop</span>
                <h1>反馈统计</h1>
                <p>来自回答下方「有帮助 / 没帮助」按钮，写入本地 data/feedback.jsonl，仅展示最近 20 条。</p>
              </div>
              <button id="fbRefresh" class="page-action" type="button">刷新</button>
            </header>
            <div id="fbSummary" class="fb-summary">
              <div class="page-loading">正在读取反馈…</div>
            </div>
            <div id="fbRecent" class="fb-recent"></div>
          </section>

          <section id="view-about" class="view page" data-view="about">
            <header class="page-head">
              <div>
                <span class="eyebrow">About</span>
                <h1>校园 FAQ 智能问答系统</h1>
                <p>自然语言处理课程大作业 · 轻量检索式问答，本地运行、可解释、可部署。</p>
              </div>
            </header>
            <div class="about-grid">
              <article class="about-card"><h3>知识库</h3><p>{FAQ_COUNT} 条标准 FAQ、{SAMPLE_COUNT} 条问法样本、{ALIAS_COUNT} 个别名问法，覆盖教务、生活、资助、图书、就业、心理六类。</p></article>
              <article class="about-card"><h3>检索</h3><p>字符 + IDF 加权向量与余弦相似度排序，Top-3 候选与 0.45 置信度阈值；留一法 Top-1 81.17%、Top-3 94.69%；可选本地训练模型对 Top-5 重排（测试集 Top-1 74.74% → 76.84%）。</p></article>
              <article class="about-card"><h3>交互</h3><p>多视图界面、SSE 流式生成与停止、多轮记忆、AI 增强可选开关、效果评估与反馈统计。</p></article>
              <article class="about-card"><h3>工程</h3><p>FastAPI + 原生 HTML/CSS/JS、PWA 可安装、Docker 配置、管理后台导入审核与审计、MIT License。</p></article>
            </div>
            <div class="about-links">
              <a href="https://github.com/aurora-smw/faq-qa-system" target="_blank" rel="noopener">GitHub 仓库</a>
              <a href="/admin" target="_blank" rel="noopener">管理后台</a>
              <a href="#/kb">浏览知识库</a>
            </div>
            <p class="about-note">本地运行 · 无需上传数据 · 可用手机浏览器「添加到主屏幕」。</p>
          </section>
        </main>

        <div id="toast" class="toast" role="status"></div>
        <script>window.FAQ_TOPICS = {topic_json};</script>
        <script>{page_js}</script>
      </body>
    </html>
    """


@app.get("/manifest.webmanifest")
def pwa_manifest():
    return FileResponse(
        WEB_DIR / "manifest.webmanifest",
        media_type="application/manifest+json",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@app.get("/sw.js")
def pwa_service_worker():
    return FileResponse(
        WEB_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/icons/{name}")
def pwa_icon(name: str):
    if name not in PWA_ICONS:
        return JSONResponse({"ok": False, "message": "icon not found"}, status_code=404)
    return FileResponse(
        WEB_DIR / "icons" / name,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    return render_page()


@app.get("/topics")
def topics() -> RedirectResponse:
    return RedirectResponse("/#/kb", status_code=307)


@app.get("/ask", response_class=HTMLResponse)
def ask(question: str = "") -> HTMLResponse:
    safe_question = escape(question)
    return HTMLResponse(
        f"""
        <html><head><meta charset="utf-8"><meta http-equiv="refresh" content="0; url=/?q={quote(question)}"></head>
        <body><p>正在打开问答页面：{safe_question}</p></body></html>
        """
    )


@app.get("/api/config")
def api_config() -> JSONResponse:
    return JSONResponse(get_ai_config())


@app.get("/api/ask")
def api_ask(question: str = "", ai: int = 0, rerank: int = 0) -> JSONResponse:
    return JSONResponse(handle_ask(question, ai, [], rerank))


@app.post("/api/ask")
def api_ask_post(request: AskRequest) -> JSONResponse:
    return JSONResponse(handle_ask(request.question, request.ai, request.history, request.rerank))


@app.get("/api/ml/info")
def api_ml_info() -> JSONResponse:
    info = {
        "ok": True,
        "ready": _ml.ready,
        "alpha": round(_ml.alpha, 2),
        "model": _ml.model_path.name if _ml.ready else "",
        "error": _ml.error,
    }
    metrics = _ml.metrics() if _ml.ready else {}
    if metrics:
        faq = metrics.get("faq_classifier", {})
        topic = metrics.get("topic_classifier", {})
        rerank = metrics.get("rerank", {})
        info["metrics"] = {
            "splits": metrics.get("splits", {}),
            "faq_top1": faq.get("test", {}).get("top1"),
            "faq_top3": faq.get("test", {}).get("top3"),
            "topic_accuracy": topic.get("test", {}).get("accuracy"),
            "rerank_test": rerank.get("test"),
            "trained_at": metrics.get("generated_at", ""),
        }
    return JSONResponse(info)


def _sse_event(payload: dict) -> str:
    return "data: " + json.dumps(payload, ensure_ascii=False) + "\n\n"


@app.post("/api/ask/stream")
async def api_ask_stream(request: AskRequest, http_request: Request):
    async def event_stream():
        yield _sse_event({"type": "status", "message": "正在检索本地 FAQ…"})
        payload = await asyncio.to_thread(
            handle_ask, request.question, request.ai, request.history, request.rerank
        )
        if await http_request.is_disconnected():
            return
        meta = dict(payload)
        meta["answer"] = ""
        yield _sse_event({"type": "meta", "payload": meta})
        answer = str(payload.get("answer") or "")
        for index in range(0, len(answer), 2):
            if await http_request.is_disconnected():
                return
            yield _sse_event({"type": "delta", "text": answer[index:index + 2]})
            await asyncio.sleep(0.018)
        if await http_request.is_disconnected():
            return
        yield _sse_event({"type": "done", "payload": payload})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/feedback")
def api_feedback(request: FeedbackRequest) -> JSONResponse:
    try:
        append_feedback(request)
    except OSError:
        return JSONResponse(
            {"ok": False, "message": "反馈暂时无法保存，请稍后再试。"},
            status_code=500,
        )
    return JSONResponse({"ok": True, "feedback": feedback_summary()})


@app.get("/api/metrics")
def api_metrics() -> JSONResponse:
    dashboard = _load_dashboard()
    if not dashboard:
        return JSONResponse({
            "ok": False,
            "message": "评估数据尚未生成，请先运行 tools/build_eval_dashboard.py。",
            "feedback": feedback_summary(),
        })
    payload = {"ok": True}
    payload.update(dashboard)
    payload["feedback"] = feedback_summary()
    return JSONResponse(payload)


@app.get("/api/kb")
def api_kb() -> JSONResponse:
    return JSONResponse(kb_payload())


@app.get("/api/feedback/stats")
def api_feedback_stats(limit: int = 20) -> JSONResponse:
    safe_limit = max(1, min(int(limit), 100))
    return JSONResponse(feedback_stats(safe_limit))


@app.post("/api/admin/import")
def api_admin_import(request: ImportRequest, http_request: Request) -> JSONResponse:
    if not _check_admin(http_request):
        audit_event("admin_denied", {"path": "/api/admin/import"}, http_request)
        return JSONResponse({"ok": False, "message": "缺少管理令牌。"}, status_code=403)
    result = _import_csv(request.csv_text)
    audit_event(
        "import",
        {
            "received": result.get("received", 0),
            "accepted": result.get("accepted", 0),
            "duplicates": result.get("duplicates", 0),
            "rejected": result.get("rejected", 0),
        },
        http_request,
    )
    return JSONResponse(result)


@app.get("/api/admin/audit")
def api_admin_audit(http_request: Request) -> JSONResponse:
    if not _check_admin(http_request):
        audit_event("admin_denied", {"path": "/api/admin/audit"}, http_request)
        return JSONResponse({"ok": False, "message": "缺少管理令牌。"}, status_code=403)
    return JSONResponse({"ok": True, "items": audit_summary()})


@app.get("/api/admin/pending")
def api_admin_pending(http_request: Request) -> JSONResponse:
    if not _check_admin(http_request):
        return JSONResponse({"ok": False, "message": "缺少管理令牌。"}, status_code=403)
    items = _load_pending()
    return JSONResponse({"ok": True, "count": len(items), "items": items})


@app.post("/api/admin/review")
def api_admin_review(request: ReviewRequest, http_request: Request) -> JSONResponse:
    if not _check_admin(http_request):
        audit_event("admin_denied", {"path": "/api/admin/review"}, http_request)
        return JSONResponse({"ok": False, "message": "缺少管理令牌。"}, status_code=403)
    if request.action not in {"approve", "reject"}:
        return JSONResponse({"ok": False, "message": "action 只能是 approve 或 reject。"})
    items = _load_pending()
    target = next((item for item in items if item.get("id") == request.id), None)
    if not target:
        return JSONResponse({"ok": False, "message": "待审核记录不存在。"}, status_code=404)
    if request.action == "approve":
        question = str(target.get("question") or "").strip()
        existing = {str(value).strip().casefold() for value in _df["question"].astype(str).tolist()}
        if question.casefold() in existing:
            return JSONResponse({"ok": False, "message": "该问题已存在，不能重复入库。"})
        next_id = int(_df["faq"].max()) + 1
        needs_newline = False
        if DATA_PATH.exists() and DATA_PATH.stat().st_size:
            with DATA_PATH.open("rb") as handle:
                handle.seek(-1, os.SEEK_END)
                needs_newline = handle.read(1) != b"\n"
        with DATA_PATH.open("a", encoding="utf-8", newline="") as handle:
            if needs_newline:
                handle.write("\n")
            writer = csv.writer(handle)
            writer.writerow([
                next_id,
                question,
                str(target.get("answer") or "").strip(),
                str(target.get("aliases") or "").strip(),
            ])
        _reload_index()
    items = [item for item in items if item.get("id") != request.id]
    _save_pending(items)
    audit_event(
        "review",
        {
            "id": request.id,
            "action": request.action,
            "faq_count": FAQ_COUNT,
            "pending_count": len(items),
        },
        http_request,
    )
    return JSONResponse({
        "ok": True,
        "action": request.action,
        "pending_count": len(items),
        "faq_count": FAQ_COUNT,
        "message": "已加入知识库，请重新运行 evaluate.py 更新评估面板。" if request.action == "approve" else "已拒绝该条导入。",
    })


ADMIN_HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FAQ 数据管理</title>
<style>
*{box-sizing:border-box}body{margin:0;padding:28px;background:#f3f6ff;color:#1f2937;font-family:"Inter","PingFang SC","Microsoft YaHei",sans-serif}
.shell{max-width:980px;margin:0 auto}.card{padding:22px;border:1px solid #e4e9f7;border-radius:20px;background:#fff;box-shadow:0 16px 40px rgba(80,96,160,.10);margin-bottom:16px}
h1{font-size:26px;margin:0 0 6px}h2{font-size:17px;margin:0 0 12px}p{color:#64748b;font-size:13px;line-height:1.7}
textarea{width:100%;min-height:190px;padding:12px;border:1px solid #dbe3f3;border-radius:12px;font:12px/1.6 Consolas,monospace;resize:vertical}
button{margin:8px 8px 0 0;padding:9px 14px;border:0;border-radius:10px;color:#fff;background:linear-gradient(135deg,#667eea,#764ba2);font:inherit;font-weight:700;cursor:pointer}
button.secondary{background:#eef2ff;color:#4f46e5}button.danger{background:#fef2f2;color:#dc2626}button:disabled{opacity:.5;cursor:wait}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.muted{color:#94a3b8;font-size:12px}
.pending{border:1px solid #e7ecf8;border-radius:14px;padding:12px;margin:10px 0;background:#fafbff}.pending strong{display:block;font-size:14px;margin-bottom:4px}.pending span{font-size:12px;color:#64748b;display:block;margin-bottom:6px}
.audit-item{display:flex;gap:10px;align-items:flex-start;padding:9px 0;border-bottom:1px dashed #e7ecf8;font-size:12px;color:#64748b}.audit-item:last-child{border-bottom:0}.audit-action{font-weight:700;color:#4f46e5;min-width:58px}.audit-time{color:#94a3b8;margin-left:auto;white-space:nowrap}
.status{font-size:13px;padding:10px 12px;border-radius:10px;background:#f8fafc;color:#475569;margin-top:10px;white-space:pre-wrap}
a{color:#4f46e5}
</style>
</head>
<body><div class="shell">
<div class="card">
<h1>FAQ 数据管理</h1>
<p>导入 CSV 后先进入待审核区；审核通过才会写入 <code>data/faq_knowledge_base.csv</code> 并重建检索索引。本页是本地课程演示，默认不启用鉴权；如需公网使用，请设置 <code>FAQ_ADMIN_TOKEN</code> 并在请求头带 <code>X-Admin-Token</code>。</p>
<label class="muted">管理令牌（设置了 FAQ_ADMIN_TOKEN 时填写）</label>
<input id="token" placeholder="可选" style="display:block;width:100%;margin:6px 0 12px;padding:9px;border:1px solid #dbe3f3;border-radius:10px">
<textarea id="csv" placeholder="question,answer,aliases&#10;如何打印成绩单？,在教务系统申请并到自助机打印。,成绩单打印;打印成绩"></textarea>
<div class="row"><button id="import">解析并暂存</button><span class="muted" id="hint">必填列：question/问题、answer/答案；可选 aliases/别名。最多 200 行。</span></div>
<div class="status" id="importResult" hidden></div>
</div>
<div class="card">
<div class="row" style="justify-content:space-between"><h2 style="margin:0">待审核 <span id="count" class="muted"></span></h2><button class="secondary" id="refresh">刷新</button></div>
<div id="pending"><p class="muted">加载中…</p></div>
</div>
<div class="card">
<div class="row" style="justify-content:space-between"><h2 style="margin:0">操作审计</h2><button class="secondary" id="refreshAudit">刷新</button></div>
<div id="audit"><p class="muted">加载中…</p></div>
</div>
<p><a href="/">← 返回问答页</a></p>
</div>
<script>
(() => {
  const $ = (id) => document.getElementById(id);
  const token = () => $("token").value.trim();
  async function api(path, options) {
    const opts = options || {};
    const headers = Object.assign({"Content-Type":"application/json"}, opts.headers || {});
    if (token()) headers["X-Admin-Token"] = token();
    const response = await fetch(path, Object.assign({}, opts, {headers}));
    const data = await response.json().catch(() => ({}));
    if (!response.ok || data.ok === false) throw new Error(data.message || ("HTTP " + response.status));
    return data;
  }
  function esc(text) { return String(text == null ? "" : text).replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[ch])); }
  async function load() {
    $("pending").innerHTML = "<p class='muted'>加载中…</p>";
    try {
      const data = await api("/api/admin/pending");
      $("count").textContent = "(" + data.count + " 条)";
      $("pending").innerHTML = data.items.length ? data.items.map(item => `
        <div class="pending" data-id="${esc(item.id)}">
          <strong>${esc(item.question)}</strong>
          <span>${esc(item.answer)}</span>
          <span class="muted">别名：${esc(item.aliases || "无")} · ${esc(item.created_at || "")}</span>
          <button data-action="approve">通过并入库</button>
          <button class="danger" data-action="reject">拒绝</button>
        </div>`).join("") : "<p class='muted'>暂无待审核记录。</p>";
    } catch (error) { $("pending").innerHTML = "<p class='muted'>" + esc(error.message) + "</p>"; }
  }
  function auditText(item) {
    const labels = {import:"导入", review:"审核", admin_denied:"拒绝访问"};
    const action = labels[item.action] || item.action || "操作";
    const detail = item.detail || {};
    let extra = "";
    if (item.action === "import") extra = `收到 ${detail.received || 0}，暂存 ${detail.accepted || 0}`;
    else if (item.action === "review") extra = `${detail.action === "approve" ? "通过" : "拒绝"} ${detail.id || ""}`;
    else if (item.action === "admin_denied") extra = detail.path || "未授权";
    return `<div class="audit-item"><span class="audit-action">${esc(action)}</span><span>${esc(extra)}<br><span class="muted">${esc(item.client || "system")}</span></span><span class="audit-time">${esc(item.at || "")}</span></div>`;
  }
  async function loadAudit() {
    try {
      const data = await api("/api/admin/audit");
      $("audit").innerHTML = data.items.length ? data.items.map(auditText).join("") : "<p class='muted'>暂无操作记录。</p>";
    } catch (error) { $("audit").innerHTML = "<p class='muted'>" + esc(error.message) + "</p>"; }
  }
  $("import").addEventListener("click", async () => {
    $("import").disabled = true;
    try {
      const data = await api("/api/admin/import", {method:"POST", body:JSON.stringify({csv_text:$("csv").value})});
      $("importResult").hidden = false;
      $("importResult").textContent = `收到 ${data.received} 行，暂存 ${data.accepted} 行，重复 ${data.duplicates} 行，拒绝 ${data.rejected} 行。待审核共 ${data.pending_count} 条。`;
      await load();
    } catch (error) { $("importResult").hidden = false; $("importResult").textContent = error.message; }
    finally { $("import").disabled = false; }
  });
  $("refresh").addEventListener("click", () => { load(); loadAudit(); });
  $("refreshAudit").addEventListener("click", loadAudit);
  $("pending").addEventListener("click", async (event) => {
    const button = event.target.closest("[data-action]");
    if (!button) return;
    const card = button.closest("[data-id]");
    button.disabled = true;
    try {
      const data = await api("/api/admin/review", {method:"POST", body:JSON.stringify({id:card.dataset.id, action:button.dataset.action})});
      $("importResult").hidden = false; $("importResult").textContent = data.message || "操作完成。";
      await load();
    } catch (error) { alert(error.message); button.disabled = false; }
  });
  load();
  loadAudit();
})();
</script>
</body></html>
"""


@app.get("/admin", response_class=HTMLResponse)
def admin_page() -> str:
    return ADMIN_HTML


if __name__ == "__main__":
    import uvicorn

    host = os.environ.get("FAQ_HOST", "127.0.0.1")
    port = int(os.environ.get("FAQ_PORT", "7860"))
    uvicorn.run(app, host=host, port=port)
