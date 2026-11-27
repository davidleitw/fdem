"""The published answers and verdicts reproduce the published scores (held-back and real-usage sets)."""

import importlib.util
import unittest
from pathlib import Path

BENCH = Path(__file__).resolve().parents[1] / "benchmark"
spec = importlib.util.spec_from_file_location("benchmark_score", BENCH / "score.py")
score = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score)

# English: right, wrong, blank, filled empty fields, documents fully right (README results table)
EXPECTED = {"fdem-4b": (2896, 31, 30, 6, 296), "fdem-9b": (2901, 18, 38, 8, 303),
            "qwen3.5-9b": (2915, 20, 22, 33, 285), "nuextract3": (2897, 30, 30, 19, 281),
            "claude-sonnet": (2894, 10, 53, 0, 302)}
# Real usage: right, wrong, blank, unreviewed, filled empty fields, empty fields, documents. clairic-flash has
# answered 142 of the 198 documents so far; rerunning the export changes its line.
REAL_USAGE = {"fdem-9b": (1608, 116, 41, 0, 21, 390, 198), "fdem-4b": (1578, 126, 61, 0, 20, 390, 198),
              "nuextract3": (1583, 160, 22, 0, 77, 390, 198), "qwen3.5-4b": (1577, 152, 36, 0, 92, 390, 198),
              "qwen3.5-9b": (1636, 105, 24, 0, 67, 390, 198), "clairic-flash": (882, 79, 47, 0, 25, 203, 142)}


class PublishedScores(unittest.TestCase):
    verdicts = {score.verdict_key(v["set"], v["doc"], v["field"], v["answer"]): v["tier"]
                for v in score.read_jsonl(BENCH / "verdicts.jsonl")}

    def test_answers_and_verdicts_reproduce_the_table(self):
        rows = score.read_jsonl(BENCH / "data/held-back.jsonl")
        for name, expected in EXPECTED.items():
            with self.subTest(model=name):
                t = score.score(rows, score.read_jsonl(BENCH / f"answers/{name}.jsonl"), self.verdicts)["English"]
                self.assertEqual((t["right"], t["wrong"], t["blank"], t["false_fill"], t["docs_all_right"]), expected)
                self.assertEqual((t["unreviewed"], t["false_fill"] + t["empty_ok"], t["docs"]), (0, 218, 343))

    def test_real_usage_answers_and_verdicts_reproduce_the_table(self):
        rows = score.read_jsonl(BENCH / "data/real-usage.jsonl")
        for name, expected in REAL_USAGE.items():
            with self.subTest(model=name):
                answers = score.read_jsonl(BENCH / f"answers/real-usage/{name}.jsonl")
                t = score.score(rows, answers, self.verdicts)["Real usage"]
                self.assertEqual((t["right"], t["wrong"], t["blank"], t["unreviewed"], t["false_fill"],
                                  t["false_fill"] + t["empty_ok"], t["docs"]), expected)

    def test_matching_folds_case_width_and_spacing_but_not_number_types(self):
        self.assertTrue(score.equal("ＡＣＭＥ  Ltd", "acme ltd"))
        self.assertFalse(score.equal("12", 12))
        self.assertTrue(score.equal([1, "a"], [1.0, "A"]))
        self.assertFalse(score.filled({"conflict": ["1", "2"]}))

    def test_empty_string_and_list_are_blanks_unless_the_gold_is_an_empty_list(self):
        row = {"set": "s", "id": "d", "gold": {"name": "Acme", "items": [], "fax": None}}
        self.assertEqual(score.judge(row, "name", "", {}), "blank")
        self.assertEqual(score.judge(row, "fax", "", {}), "empty_ok")
        self.assertEqual(score.judge(row, "fax", [], {}), "empty_ok")
        self.assertEqual(score.judge(row, "items", [], {}), "right")


if __name__ == "__main__":
    unittest.main()
