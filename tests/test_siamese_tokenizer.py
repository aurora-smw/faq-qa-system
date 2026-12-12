"""孪生网络分词器测试（不依赖网络）。"""

import unittest

from src.siamese import build_vocab, tokenize


class TokenizerTest(unittest.TestCase):
    """词级/字符级切分。"""

    def test_word_mode_splits_english(self) -> None:
        tokens = tokenize("How do I bake a cake?", mode="word")
        self.assertEqual(tokens, ["how", "do", "i", "bake", "a", "cake", "?"])

    def test_word_mode_keeps_numbers(self) -> None:
        tokens = tokenize("apply before 2026-12-31", mode="word")
        self.assertIn("2026", tokens)
        self.assertIn("apply", tokens)

    def test_char_mode_unchanged(self) -> None:
        tokens = tokenize("成绩单在哪打印", mode="char")
        self.assertEqual("".join(tokens), "成绩单在哪打印")

    def test_build_vocab_word_mode_has_unk_and_pad(self) -> None:
        vocab = build_vocab(["hello world", "hello there"], mode="word")
        self.assertEqual(vocab["<unk>"], 1)
        self.assertIn("hello", vocab)
        self.assertGreaterEqual(len(vocab), 4)


if __name__ == "__main__":
    unittest.main()
