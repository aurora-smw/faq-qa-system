import os
import unittest
from unittest.mock import patch

from src.llm import build_messages, generate_answer, get_ai_config


class LlmFallbackTests(unittest.TestCase):
    def test_missing_key_is_reported_without_network(self):
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "", "LLM_API_KEY": "", "OPENAI_API_KEY": ""}):
            config = get_ai_config()
            self.assertFalse(config["available"])
            result = generate_answer("成绩在哪里看？", "登录教务系统查看。", [])
            self.assertFalse(result["ok"])
            self.assertEqual(result["error_code"], "not_configured")

    def test_prompt_keeps_retrieved_context(self):
        messages = build_messages(
            "成绩在哪里看？",
            "登录教务系统，在成绩查询栏目查看。",
            [{"question": "成绩在哪里看？", "source": "标准问题"}],
        )
        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("成绩在哪里看？", messages[1]["content"])
        self.assertIn("登录教务系统", messages[1]["content"])
        self.assertIn("标准问题", messages[1]["content"])
        self.assertIn("不要编造", messages[0]["content"])


if __name__ == "__main__":
    unittest.main()
