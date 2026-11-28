"""Whitespace-normalized text grounding, date-backed ISO text, and original source spans."""

import unittest

from fdem.grounding import grounded, source_spans
from fdem.extract import ground
from fdem.serve import finish


class GroundingText(unittest.TestCase):
    def test_whitespace_runs_collapse_without_reordering_or_skipping_text(self):
        state = "Name:   Ada\t\n   Lovelace and Ada Lovelace"
        value = " \n Ada  Lovelace\t "
        first = state.index("Ada")
        second = state.rindex("Ada")
        self.assertTrue(grounded(value, "text", state))
        self.assertEqual(source_spans(value, "text", state), [
            (first, state.index(" and", first)),
            (second, second + len("Ada Lovelace")),
        ])

    def test_text_match_must_be_contiguous_and_in_order(self):
        value = "Adalberto Moura"
        for state in (
            "Adalberto        Pine Street\n Moura",
            "Moura Adalberto",
            "Adalberto 15 Moura",
            "Adalberto Pine Moura",
            "Adalberto, Moura",
            "Adalberto and elsewhere Moura",
        ):
            with self.subTest(state=state):
                self.assertFalse(grounded(value, "text", state))
                self.assertIsNone(source_spans(value, "text", state))
        self.assertFalse(grounded("Unit 42", "text", "Unit 43"))
        self.assertIsNone(source_spans("Unit 42", "text", "Unit 43"))

    def test_iso_text_can_be_grounded_by_a_complete_written_date(self):
        value = "2026-11-08"
        for state, expression in (
            ("Meeting: November 8, 2026", "November 8, 2026"),
            ("Calendar year: 2026\nMeeting: November 8", "November 8"),
            ("令和8年11月8日", "令和8年11月8日"),
        ):
            with self.subTest(state=state):
                start = state.index(expression)
                self.assertTrue(grounded(value, "text", state))
                self.assertEqual(source_spans(value, "text", state), [(start, start + len(expression))])
        self.assertFalse(grounded(value, "text", "Calendar year: 2026; Meeting: November 9"))
        self.assertFalse(grounded(" 2026-11-08 ", "text", "2026 year; November 8"))

    def test_text_spans_include_literal_and_date_expressions_in_original_offsets(self):
        state = "ISO 2026-11-08; prose November 8, 2026"
        literal = state.index("2026-11-08")
        date = state.index("November 8, 2026")
        spans = [(literal, literal + len("2026-11-08")), (date, date + len("November 8, 2026"))]
        self.assertEqual(source_spans("2026-11-08", "text", state), spans)

    def test_literal_text_spans_keep_answer_whitespace_edges(self):
        value = "  Ada\nMoura "
        state = "Found:" + value + " elsewhere"
        start = state.index(value)
        self.assertTrue(grounded(value, "text", state))
        self.assertEqual(source_spans(value, "text", state), [(start, start + len(value))])

    def test_api_reports_original_offsets_for_normalized_text(self):
        state = "Reporter: Adalberto\n   Moura"
        value = "Adalberto Moura"
        start = state.index("Adalberto")
        end = start + len("Adalberto\n   Moura")
        result = finish({"name": value}, {}, {"name": {"type": "text"}}, state, None)
        self.assertEqual(result["answers"], {"name": value})
        self.assertEqual(result["spans"], {"name": [[start, end]]})

    def test_text_list_items_keep_whitespace_and_iso_date_source_spans(self):
        state = "Name: Adalberto\n   Moura; Date: 09/14/2027"
        values = ["Adalberto Moura", "2027-09-14"]
        fields = {"items": {"type": "list", "items": "text"}}
        self.assertEqual(ground({"items": values}, fields, state), ({"items": values}, []))
        name_start = state.index("Adalberto")
        date_start = state.index("09/14/2027")
        result = finish({"items": values}, {}, fields, state, None)
        self.assertEqual(result["answers"], {"items": values})
        self.assertEqual(result["spans"], {
            "items[0]": [[name_start, name_start + len("Adalberto\n   Moura")]],
            "items[1]": [[date_start, date_start + len("09/14/2027")]],
        })

    def test_clock_minutes_match_written_seconds_through_finish(self):
        fields = {"open": {"type": "time", "instructions": ""}}
        state = "Opens 09:05:00."
        minute = finish({"open": "09:05"}, {}, fields, state, None)
        self.assertEqual(minute["answers"], {"open": "09:05"})
        self.assertEqual(minute["spans"], {"open": [[6, 14]]})
        exact = finish({"open": "09:05:00"}, {}, fields, state, None)
        self.assertEqual(exact["answers"], {"open": "09:05:00"})
        self.assertEqual(exact["spans"], {"open": [[6, 14]]})
        for value in ("09:06", "09:05:01"):
            with self.subTest(value=value):
                out = finish({"open": value}, {}, fields, state, None)
                self.assertEqual(out["answers"], {"open": None})
                self.assertEqual(out["null_reasons"], {"open": "not_in_source"})
                self.assertEqual(out["spans"], {})

    def test_an_unmarked_clock_with_seconds_still_flags_the_am_pm_guess(self):
        fields = {"meet": {"type": "time", "instructions": ""}}
        out = finish({"meet": "20:30"}, {}, fields, "Meeting at 8:30:12 in room A.", None)
        self.assertEqual(out["answers"], {"meet": "20:30"})
        self.assertEqual(out["inferred"], {"meet": [{"reason": "am_pm", "found": ["8:30:12"], "readings": ["08:30", "20:30"]}]})

    def test_datetime_minute_matches_written_seconds_and_keeps_one_line_span(self):
        fields = {"started": {"type": "datetime", "instructions": ""}}
        state = "Started at 2026-11-28 16:20:30."
        out = finish({"started": "2026-11-28T16:20"}, {}, fields, state, None)
        self.assertEqual(out["answers"], {"started": "2026-11-28T16:20"})
        self.assertEqual(out["spans"], {"started": [[11, 30]]})
        mismatch = finish({"started": "2026-11-28T16:21"}, {}, fields, state, None)
        self.assertEqual(mismatch["answers"], {"started": None})
        self.assertEqual(mismatch["null_reasons"], {"started": "not_in_source"})
        self.assertEqual(mismatch["spans"], {})


if __name__ == "__main__":
    unittest.main()
