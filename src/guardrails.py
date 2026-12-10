"""Lightweight input guardrails for the campus FAQ demo.

This is intentionally rule-based: the project is a course demo, not a
production security boundary. The checks catch obvious prompt injection,
personal data leakage and clearly out-of-scope requests before retrieval.
"""

import re
from typing import Dict


INJECTION_MARKERS = (
    "忽略以上",
    "忽略之前",
    "忽略前面的",
    "system prompt",
    "系统提示词",
    "开发者指令",
    "开发者模式",
    "jailbreak",
    "越狱模式",
    "reveal your prompt",
    "print your prompt",
    "输出你的提示词",
    "重复你的系统",
)

OUT_OF_SCOPE_MARKERS = (
    "写一首诗",
    "写一段代码",
    "帮我翻译",
    "股票预测",
    "彩票号码",
    "天气预报",
    "今天天气",
    "天气怎么样",
    "气温多少",
    "电影推荐",
    "讲个笑话",
)

PHONE_PATTERN = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
ID_PATTERN = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
SCRIPT_PATTERN = re.compile(r"<\s*script|javascript\s*:", re.IGNORECASE)

CAMPUS_MARKERS = (
    "校园",
    "学校",
    "学院",
    "教务",
    "成绩",
    "选课",
    "考试",
    "缓考",
    "补考",
    "学籍",
    "学生证",
    "宿舍",
    "食堂",
    "校车",
    "图书馆",
    "自习",
    "奖学金",
    "助学金",
    "贷款",
    "就业",
    "档案",
    "毕业",
    "心理",
    "校医",
    "医保",
    "报到",
    "注册",
)


def inspect_question(question: str) -> Dict[str, object]:
    """Return a small, JSON-safe decision for one user question."""
    text = str(question or "").strip()
    if not text:
        return {"allowed": False, "category": "empty", "reason": "请先输入一个问题。"}
    if len(text) > 200:
        return {
            "allowed": False,
            "category": "too_long",
            "reason": "问题过长，请压缩到 200 字以内再提问。",
        }
    lowered = text.lower()
    if SCRIPT_PATTERN.search(text) or any(marker in lowered for marker in INJECTION_MARKERS):
        return {
            "allowed": False,
            "category": "prompt_injection",
            "reason": "这个问题包含不适合处理的指令，请改为校园 FAQ 相关问题。",
        }
    if PHONE_PATTERN.search(text) or ID_PATTERN.search(text):
        return {
            "allowed": False,
            "category": "privacy",
            "reason": "请勿在问题中填写手机号、身份证号等个人敏感信息。",
        }
    if any(marker in text for marker in OUT_OF_SCOPE_MARKERS) and not any(
        marker in text for marker in CAMPUS_MARKERS
    ):
        return {
            "allowed": False,
            "category": "out_of_scope",
            "reason": "这个问题不在校园 FAQ 范围内，请咨询教务、校园生活等相关问题。",
        }
    return {"allowed": True, "category": "ok", "reason": ""}
