"""The published held-back answers and verdicts reproduce the published scores."""

import importlib.util
import unittest
from pathlib import Path

BENCH = Path(__file__).resolve().parents[1] / "benchmark"
spec = importlib.util.spec_from_file_location("benchmark_score", BENCH / "score.py")
score = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score)

# English: right, wrong, blank, filled empty fields, documents fully right (README results table)
EXPECTED = {"fdem-4b": (2846, 32, 79, 5, 257), "fdem-9b": (2878, 24, 55, 5, 282),
            "qwen3.5-9b": (2915, 20, 22, 33, 285), "nuextract3": (2897, 30, 30, 19, 281),
            "claude-sonnet": (2894, 10, 53, 0, 302)}


class PublishedScores(unittest.TestCase):
    def test_answers_and_verdicts_reproduce_the_table(self):
        rows = score.read_jsonl(BENCH / "data/held-back.jsonl")
        verdicts = {score.verdict_key(v["set"], v["doc"], v["field"], v["answer"]): v["tier"]
                    for v in score.read_jsonl(BENCH / "verdicts.jsonl")}
        for name, expected in EXPECTED.items():
            with self.subTest(model=name):
                t = score.score(rows, score.read_jsonl(BENCH / f"answers/{name}.jsonl"), verdicts)["English"]
                self.assertEqual((t["right"], t["wrong"], t["blank"], t["false_fill"], t["docs_all_right"]), expected)
                self.assertEqual((t["unreviewed"], t["false_fill"] + t["empty_ok"], t["docs"]), (0, 218, 343))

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
