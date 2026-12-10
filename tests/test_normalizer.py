import unittest

from src.normalizer import normalize_question


class NormalizerTests(unittest.TestCase):
    def test_full_width_and_spaces_are_normalized(self):
        self.assertEqual(normalize_question("  成绩 在 哪 看？ "), "成绩在哪里看")

    def test_common_short_forms_are_mapped(self):
        self.assertEqual(normalize_question("寝室报修？"), "宿舍报修")
        self.assertEqual(normalize_question("饭卡丢了怎么办"), "校园卡丢了怎么办")

    def test_phrase_rule_wins_over_single_character_rule(self):
        self.assertEqual(normalize_question("转专业咋办"), "如何申请转专业")

    def test_normalization_is_idempotent(self):
        once = normalize_question("成绩在哪看？")
        self.assertEqual(normalize_question(once), once)

    def test_unrelated_text_is_not_expanded(self):
        self.assertEqual(normalize_question("火星移民怎么申请？"), "火星移民怎么申请")


if __name__ == "__main__":
    unittest.main()
