"""parse_answer: a value that is not valid JSON drops only that field; anything else that is not JSON stays an error.

Run from the repository root: python -m pytest tests
"""

import json
import unittest

from fdem.extract import parse_answer, value_lp_min, value_starts
from tests.test_serve_vllm import FakeTokenizer

NUM = {"type": "number", "instructions": ""}
TEXT = {"type": "text", "instructions": ""}


class ParseAnswer(unittest.TestCase):
    def test_thousands_separator_drops_only_that_field(self):
        fields = {"subtotal": NUM, "tax": NUM, "change": NUM}
        answers, errors, dropped = parse_answer('{"subtotal": 132,636, "tax": 13,264, "change": null}', fields)
        self.assertEqual(answers, {"subtotal": None, "tax": None, "change": None})
        self.assertEqual(dropped, {"subtotal": "unreadable", "tax": "unreadable"})
        self.assertEqual(errors, ["unreadable_value: subtotal", "unreadable_value: tax"])

    def test_letter_in_number_keeps_other_fields(self):
        fields = {"count": NUM, "items": {"type": "list", "instructions": ""}, "signer": TEXT}
        answers, _, dropped = parse_answer('{"count": 1O, "items": ["原核密核定頁"], "signer": null}', fields)
        self.assertEqual(answers, {"count": None, "items": ["原核密核定頁"], "signer": None})
        self.assertEqual(dropped, {"count": "unreadable"})

    def test_last_field(self):
        answers, _, dropped = parse_answer('{"a": "x", "total": 1,540}', {"a": TEXT, "total": NUM})
        self.assertEqual((answers, dropped), ({"a": "x", "total": None}, {"total": "unreadable"}))

    def test_other_errors_stay_errors(self):
        fields = {"a": TEXT, "b": NUM}
        self.assertIsNone(parse_answer('{"a": "x", "b": [1, 2', fields)[0])  # truncated output
        self.assertIsNone(parse_answer('```json\n{"a": "x", "b": 1}\n```', fields)[0])  # wrapped in a code fence
        self.assertIsNone(parse_answer('The answer is {"a": "x", "b": 1}', fields)[0])

    def test_conflict_answer_is_kept_for_the_service(self):
        time = {"type": "time", "instructions": ""}
        answers, errors, dropped = parse_answer('{"depart": {"conflict": ["8:40", "8點半"]}, "a": "x"}', {"depart": time, "a": TEXT})
        self.assertEqual((answers, errors, dropped), ({"depart": {"conflict": ["8:40", "8點半"]}, "a": "x"}, [], {}))
        answers, _, dropped = parse_answer('{"depart": {"conflict": ["8:40"]}}', {"depart": time})  # one value is not a conflict
        self.assertEqual((answers, dropped), ({"depart": None}, {"depart": "wrong_type"}))

    def test_valid_output_unchanged(self):
        self.assertEqual(parse_answer('{"a": "1,540", "b": 1540}', {"a": TEXT, "b": NUM}), ({"a": "1,540", "b": 1540}, [], {}))

    def test_dotted_fields_fall_back_to_nested_values_and_keep_validation(self):
        fields = {
            "record.amount": NUM,
            "record.date": {"type": "date"},
            "record.dates": {"type": "list", "items": "date"},
            "record.rows": {"type": "list", "items": {"label": TEXT, "count": NUM}},
            "record.departure": {"type": "time"},
        }
        raw = ('{"record": {"amount": 12, "date": "114/5/3", "dates": ["2026.6.7"], '
               '"rows": [{"label": "Header", "count": "3"}], '
               '"departure": {"conflict": ["8:40", "9:00"]}, "unused": true}}')
        answers, errors, dropped = parse_answer(raw, fields)
        self.assertEqual(answers, {
            "record.amount": 12,
            "record.date": "2025-05-03",
            "record.dates": ["2026-06-07"],
            "record.rows": [{"label": "Header", "count": None}],
            "record.departure": {"conflict": ["8:40", "9:00"]},
        })
        self.assertEqual(errors, ["nested_read: record", "wrong_type: record.rows[0].count must be a number"])
        self.assertEqual(dropped, {"record.rows[0].count": "wrong_type"})

    def test_flat_dotted_key_wins_over_nested_value_even_when_null(self):
        answers, errors, dropped = parse_answer(
            '{"person.name": null, "person": {"name": "Ada"}}', {"person.name": TEXT})
        self.assertEqual(answers, {"person.name": None})
        self.assertEqual(errors, ["extra_field: person"])
        self.assertEqual(dropped, {})

    def test_missing_nested_leaf_does_not_consume_partial_parent(self):
        answers, errors, dropped = parse_answer('{"person": {}}', {"person.name": TEXT})
        self.assertEqual(answers, {"person.name": None})
        self.assertEqual(errors, ["extra_field: person", "missing_field: person.name"])
        self.assertEqual(dropped, {"person.name": "missing"})

    def test_scalar_intermediate_does_not_supply_a_nested_field(self):
        answers, errors, dropped = parse_answer('{"person": "Ada"}', {"person.name": TEXT})
        self.assertEqual(answers, {"person.name": None})
        self.assertEqual(errors, ["extra_field: person", "missing_field: person.name"])
        self.assertEqual(dropped, {"person.name": "missing"})

    def test_deep_nested_fields_keep_type_checks(self):
        fields = {"record.owner.address.number": NUM, "record.owner.rank": NUM}
        answers, errors, dropped = parse_answer(
            '{"record": {"owner": {"address": {"number": 42}, "rank": "first"}}}', fields)
        self.assertEqual(answers, {"record.owner.address.number": 42, "record.owner.rank": None})
        self.assertEqual(errors, ["nested_read: record", "wrong_type: record.owner.rank must be a number"])
        self.assertEqual(dropped, {"record.owner.rank": "wrong_type"})

    def test_key_missing_its_closing_quote_is_repaired(self):
        fields = {"contests[0].office": TEXT, "contests[0].columns[5]": TEXT, "jurisdiction": TEXT, "contests[0].columns[4]": TEXT}
        raw = ('{"contests[0].office": "United States President", "contests[0].columns[5]: "Overvotes", '
               '"jurisdiction": "Goshen County", "contests[0].columns[4]: "Write-Ins"}')
        answers, errors, dropped = parse_answer(raw, fields)
        self.assertEqual(answers, {"contests[0].office": "United States President", "contests[0].columns[5]": "Overvotes",
                                   "jurisdiction": "Goshen County", "contests[0].columns[4]": "Write-Ins"})
        self.assertEqual(errors, ["repaired_key: contests[0].columns[5]", "repaired_key: contests[0].columns[4]"])
        self.assertEqual(dropped, {})

    def test_repaired_key_with_an_unreadable_value(self):
        fields = {"a[0]": NUM, "b": NUM}
        answers, errors, dropped = parse_answer('{"a[0]:1O, "b": 2}', fields)
        self.assertEqual(answers, {"a[0]": None, "b": 2})
        self.assertEqual(errors, ["repaired_key: a[0]", "unreadable_value: a[0]"])
        self.assertEqual(dropped, {"a[0]": "unreadable"})

    def test_repair_prefers_the_longest_field_name(self):
        fields = {"a": TEXT, "a[1]": TEXT}
        answers, errors, _ = parse_answer('{"a": "x", "a[1]: "y"}', fields)
        self.assertEqual(answers, {"a": "x", "a[1]": "y"})
        self.assertEqual(errors, ["repaired_key: a[1]"])

    def test_text_inside_a_string_value_is_not_repaired(self):
        fields = {"note": TEXT, "name": TEXT}
        fixed = '{"note": "see, \\"name: here", "name: "Ada"}'
        answers, errors, _ = parse_answer(fixed, fields)
        self.assertEqual(answers, {"note": 'see, "name: here', "name": "Ada"})
        self.assertEqual(errors, ["repaired_key: name"])

    def test_valid_output_is_unchanged_by_the_repair(self):
        answers, errors, _ = parse_answer('{"note": "x, \\"name: y", "name": "Ada"}', {"note": TEXT, "name": TEXT})
        self.assertEqual(answers, {"note": 'x, "name: y', "name": "Ada"})
        self.assertEqual(errors, [])

    def test_unrepairable_output_still_fails_as_before(self):
        answers, errors, dropped = parse_answer('{"name: "Ada"', {"name": TEXT})
        self.assertIsNone(answers)
        self.assertTrue(errors[0].startswith("not_json:"))
        self.assertEqual(dropped, {})


class ValueStarts(unittest.TestCase):
    def test_reordered_keys_retry_from_the_beginning_and_keep_confidence(self):
        tokenizer = FakeTokenizer()
        answers = {"seller": "Acme", "total": 320}
        raw = '{"total": 320, "seller": "Acme"}'
        ids, starts = value_starts(tokenizer, raw, answers)
        expected = {name: raw.index(json.dumps(name) + ":") + len(json.dumps(name) + ":") for name in answers}
        self.assertEqual(starts, expected)

        logs = [-0.1] * len(ids)
        logs[starts["seller"] + len(tokenizer.encode(' "Acme"')) - 1] = -0.8
        logs[starts["total"] + len(tokenizer.encode(" 320")) - 1] = -0.6
        self.assertEqual(value_lp_min(tokenizer, raw, answers, ids, logs), {"seller": -0.8, "total": -0.6})

    def test_forward_key_order_keeps_the_original_starts(self):
        tokenizer = FakeTokenizer()
        answers = {"seller": "Acme", "total": 320}
        raw = '{"seller": "Acme", "total": 320}'
        _, starts = value_starts(tokenizer, raw, answers)
        expected = {name: raw.index(json.dumps(name) + ":") + len(json.dumps(name) + ":") for name in answers}
        self.assertEqual(starts, expected)

    def test_reordered_key_that_is_also_a_table_column_gets_no_start(self):
        tokenizer = FakeTokenizer()
        answers = {"other": "x", "amount": 12, "rows": [{"amount": 90}]}
        raw = '{"rows": [{"amount": 90}], "amount": 12, "other": "x"}'
        _, starts = value_starts(tokenizer, raw, answers)
        self.assertIsNone(starts["amount"])  # two "amount" keys: no guess, so no confidence rather than the row's
        self.assertEqual(starts["rows"], raw.index('"rows":') + len('"rows":'))

    def test_nested_read_start_stays_preferred_before_flat_fallback(self):
        tokenizer = FakeTokenizer()
        answers = {"other": "x", "record.amount": 12}
        raw = '{"record.amount": 11, "record": {"amount": 12}, "other": "x"}'
        _, starts = value_starts(tokenizer, raw, answers)
        nested_key = raw.index('"amount":') + len('"amount":')
        self.assertEqual(starts["record.amount"], nested_key)


if __name__ == "__main__":
    unittest.main()
