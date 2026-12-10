"""Optional OpenAI-compatible chat completion adapter.

The FAQ retriever remains the source of truth. When an API key is configured,
the model is only asked to rewrite the retrieved answer using the supplied
context. Any network/configuration error returns a normal fallback result.
"""

import json
import os
import urllib.error
import urllib.request
from typing import Dict, List, Optional


DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"


def _env(*names: str) -> str:
    for name in names:
        value = os.getenv(name, "").strip()
        if value:
            return value
    return ""


def get_ai_config() -> Dict[str, object]:
    key = _env("DEEPSEEK_API_KEY", "LLM_API_KEY", "OPENAI_API_KEY")
    base_url = _env("DEEPSEEK_BASE_URL", "LLM_BASE_URL", "OPENAI_BASE_URL") or DEFAULT_BASE_URL
    model = _env("DEEPSEEK_MODEL", "LLM_MODEL", "OPENAI_MODEL") or DEFAULT_MODEL
    provider = _env("AI_PROVIDER") or ("deepseek" if "deepseek" in base_url.lower() else "openai-compatible")
    return {
        "available": bool(key),
        "provider": provider,
        "model": model,
        "base_url": base_url,
    }


def build_messages(question: str, answer: str, candidates: List[Dict[str, object]]) -> List[Dict[str, str]]:
    candidate_lines = []
    for item in candidates[:3]:
        source = item.get("source") or "FAQ"
        candidate_lines.append("- {0}（{1}）".format(item.get("question", ""), source))
    context = "\n".join(candidate_lines) or "无"
    system = (
        "你是校园 FAQ 智能助理。请只依据用户问题、检索到的标准答案和候选问题作答。"
        "不要补充材料中没有的事实，不要编造政策、电话、地点或数字。"
        "如果材料不足以回答，请明确说“当前知识库没有足够信息”。"
        "用简洁、自然的中文回答，控制在 120 字以内。"
    )
    user = (
        "【用户问题】\n{0}\n\n"
        "【检索到的标准答案】\n{1}\n\n"
        "【候选问题】\n{2}\n\n"
        "请基于以上材料回答用户；保留关键条件和办理方式，不要输出分析过程。"
    ).format(question, answer, context)
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


def generate_answer(
    question: str,
    answer: str,
    candidates: List[Dict[str, object]],
    timeout: float = 8.0,
) -> Dict[str, object]:
    config = get_ai_config()
    if not config["available"]:
        return {
            "ok": False,
            "error": "未配置模型 API Key",
            "error_code": "not_configured",
        }

    base_url = str(config["base_url"]).rstrip("/")
    endpoint = base_url + "/chat/completions"
    payload = {
        "model": config["model"],
        "messages": build_messages(question, answer, candidates),
        "temperature": 0.2,
        "max_tokens": 450,
        "stream": False,
    }
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + _env("DEEPSEEK_API_KEY", "LLM_API_KEY", "OPENAI_API_KEY"),
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8", errors="replace")
        data = json.loads(body)
        choices = data.get("choices") or []
        content = ""
        if choices:
            message = choices[0].get("message") or {}
            content = str(message.get("content") or "").strip()
        if not content:
            return {"ok": False, "error": "模型返回为空", "error_code": "empty_response"}
        return {"ok": True, "answer": content, "model": config["model"]}
    except urllib.error.HTTPError as error:
        return {
            "ok": False,
            "error": "模型接口返回 HTTP {0}".format(error.code),
            "error_code": "http_error",
        }
    except urllib.error.URLError:
        return {"ok": False, "error": "模型接口连接失败", "error_code": "network_error"}
    except TimeoutError:
        return {"ok": False, "error": "模型接口超时", "error_code": "timeout"}
    except (ValueError, KeyError, TypeError):
        return {"ok": False, "error": "模型返回格式异常", "error_code": "bad_response"}
