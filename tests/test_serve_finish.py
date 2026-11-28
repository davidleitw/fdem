"""serve.finish and serve.validate: what the API says about each value the model gave.

Everything the material gives but we cannot settle reaches the caller in unresolved[path] = {"reason", "found", ...}, with
null in answers; a time or datetime whose am/pm the model chose, and a year taken from the reference date, are kept and
marked in inferred[path]; source positions are in spans[path]; a field below min_confidence is nulled as low_confidence.

Run from the repository root: python -m pytest tests
"""

import json
import unittest
from datetime import date

from fdem.extract import standard
from fdem.serve import ExtractionError, Extractor, finish, validate

TIME = {"type": "time", "instructions": ""}
TEXT = {"type": "text", "instructions": ""}
DATE = {"type": "date", "instructions": ""}
DATETIME = {"type": "datetime", "instructions": ""}
NUMBER = {"type": "number", "instructions": ""}
STATE = "流程：8:40 從新郎家出發。備註：禮車8點半準時出發，8點集合。地點：金棠飯店"
REFERENCE = date(2026, 7, 20)


def run(answers, fields, state, reference=None, **kwargs):
    return finish(answers, {}, fields, state, reference, **kwargs)


class Finish(unittest.TestCase):
    def test_conflict_and_unresolved_clock_share_one_shape(self):
        fields = {"depart": TIME, "meet": TIME, "venue": TEXT}
        out = run({"depart": {"conflict": ["8:40", "8點半"]}, "meet": "8點", "venue": "金棠飯店"}, fields, STATE)
        self.assertEqual(out["answers"], {"depart": None, "meet": None, "venue": "金棠飯店"})
        self.assertEqual(out["unresolved"], {
            "depart": {"reason": "conflict", "found": ["8:40", "8點半"]},
            "meet": {"reason": "am_pm_unclear", "found": ["8點"], "candidates": ["08:00", "20:00"]}})
        self.assertEqual(out["dropped"], {})

    def test_conflict_needs_two_values_in_the_material(self):
        out = run({"depart": {"conflict": ["8:40", "9點"]}}, {"depart": TIME}, STATE)
        self.assertEqual((out["answers"], out["dropped"], out["unresolved"]), ({"depart": None}, {"depart": "not_in_source"}, {}))

    def test_unverified_extra_value_is_left_out(self):
        out = run({"depart": {"conflict": ["8:40", "9點", "8點半"]}}, {"depart": TIME}, STATE)
        self.assertEqual(out["unresolved"], {"depart": {"reason": "conflict", "found": ["8:40", "8點半"]}})

    def test_chosen_am_pm_is_kept_and_marked(self):
        fields = {"meet": TIME, "depart": TIME, "slots": {"type": "list", "items": "time", "instructions": ""}}
        out = run({"meet": "20:00", "depart": "08:40", "slots": ["08:30", "20:00"]}, fields, STATE)
        self.assertEqual((out["answers"]["meet"], out["unresolved"]), ("20:00", {}))
        self.assertEqual(out["inferred"], {
            "meet": [{"reason": "am_pm", "found": ["8點"], "readings": ["08:00", "20:00"]}],
            "slots[0]": [{"reason": "am_pm", "found": ["8點半"], "readings": ["08:30", "20:30"]}],
            "slots[1]": [{"reason": "am_pm", "found": ["8點"], "readings": ["08:00", "20:00"]}]})

    def test_nonfinite_numbers_are_dropped_without_nan_json(self):
        rounded = {"type": "number", "decimals": 2}
        fields = {"plain": NUMBER, "scalar": rounded, "values": rounded | {"type": "list", "items": "number"},
                  "rows": {"type": "list", "items": {"amount": rounded}}}
        for literal in ("Infinity", "-Infinity", "NaN", "1e400"):
            value = json.loads(literal)
            # With text the source check removes them first; image-only answers reach the conversion.
            for state, reason in (("", "wrong_type"), ("Total: 2.", "not_in_source")):
                with self.subTest(literal=literal, state=state):
                    out = run({"plain": value, "scalar": value, "values": [value, 2], "rows": [{"amount": value}]},
                              fields, state)
                    self.assertEqual(out["answers"], {"plain": None, "scalar": None, "values": [None, 2.0],
                                                      "rows": [{"amount": None}]})
                    self.assertEqual(out["dropped"], dict.fromkeys(
                        ("plain", "scalar", "values[0]", "rows[0].amount"), reason))
                    json.dumps(out, allow_nan=False)

    def test_large_integer_is_not_checked_by_float_conversion(self):
        value = 10 ** 400
        self.assertTrue(standard(value, NUMBER))  # the general-v8-en contract check must not overflow
        out = run({"amount": value, "rounded": value}, {"amount": NUMBER, "rounded": NUMBER | {"decimals": 2}}, "")
        self.assertEqual((out["answers"], out["dropped"]), ({"amount": value, "rounded": None}, {"rounded": "wrong_type"}))
        json.dumps(out, allow_nan=False)


class ListPlaceholders(unittest.TestCase):
    dates = {"due": {"type": "list", "items": "date", "instructions": ""}}

    def test_removed_items_keep_their_index_in_every_section(self):
        state = "Invoice A due 2026-08-05. Invoice B due tomorrow. Invoice C due 2026-10-01."
        out = run({"due": ["2026-08-05", "2026-09-09", "tomorrow", "2026-10-01"]}, self.dates, state)
        self.assertEqual(out["answers"], {"due": ["2026-08-05", None, None, "2026-10-01"]})
        self.assertEqual(out["dropped"], {"due[1]": "not_in_source"})
        self.assertEqual(out["unresolved"], {"due[2]": {"reason": "relative", "found": ["tomorrow"]}})
        self.assertEqual(out["spans"], {"due[0]": [[14, 24]], "due[3]": [[64, 74]]})
        self.assertEqual([state[14:24], state[64:74]], ["2026-08-05", "2026-10-01"])

    def test_every_item_failing_makes_the_field_null_but_empty_stays_empty(self):
        out = run({"due": ["tomorrow", "next Friday"]}, self.dates, "due tomorrow or next Friday")
        self.assertEqual(out["answers"], {"due": None})
        self.assertEqual(sorted(out["unresolved"]), ["due[0]", "due[1]"])
        self.assertEqual(run({"due": []}, self.dates, "nothing is due")["answers"], {"due": []})

    def test_rows_keep_their_cells_in_place(self):
        fields = {"rows": {"type": "list", "instructions": "", "items": {"item": TEXT, "day": DATE}}}
        out = run({"rows": [{"item": "pen", "day": "8月5日"}, {"item": "ink", "day": "2026-01-02"}]}, fields,
                  "pen 8月5日 ink 2026-01-02", REFERENCE)
        self.assertEqual(out["answers"]["rows"], [{"item": "pen", "day": "2026-08-05"}, {"item": "ink", "day": "2026-01-02"}])
        self.assertEqual(out["spans"]["rows[0].item"], [[0, 3]])
        self.assertEqual(out["unresolved"], {})


class Unresolved(unittest.TestCase):
    def reason(self, kind, value, state=None, reference=None):
        out = run({"x": value}, {"x": {"type": kind, "instructions": ""}}, state or value, reference)
        self.assertIsNone(out["answers"]["x"])
        return out["unresolved"]["x"]

    def test_no_year_without_a_reference_date(self):
        self.assertEqual(self.reason("date", "8月5日"), {"reason": "no_year", "found": ["8月5日"], "parts": {"month": 8, "day": 5}})
        self.assertEqual(self.reason("date", "Aug 5")["parts"], {"month": 8, "day": 5})

    def test_relative_words_need_a_reference_date_and_weekdays_never_resolve(self):
        self.assertEqual(self.reason("date", "明天"), {"reason": "relative", "found": ["明天"]})
        self.assertEqual(self.reason("date", "下週三", reference=REFERENCE)["reason"], "relative")
        self.assertEqual(self.reason("date", "next Friday", reference=REFERENCE)["reason"], "relative")

    def test_order_unclear_lists_both_readings(self):
        self.assertEqual(self.reason("date", "05/03/2026", reference=REFERENCE),
                         {"reason": "order_unclear", "found": ["05/03/2026"], "candidates": ["2026-05-03", "2026-03-05"]})

    def test_am_pm_unclear(self):
        self.assertEqual(self.reason("time", "8點"), {"reason": "am_pm_unclear", "found": ["8點"], "candidates": ["08:00", "20:00"]})
        self.assertEqual(self.reason("datetime", "2026年11月3日 8點")["candidates"], ["2026-11-03T08:00", "2026-11-03T20:00"])

    def test_unparsed_is_everything_else(self):
        self.assertEqual(self.reason("date", "2O25 年 12 月 14 日"), {"reason": "unparsed", "found": ["2O25 年 12 月 14 日"]})
        self.assertEqual(self.reason("date", "2月30日", reference=REFERENCE)["reason"], "unparsed")
        self.assertEqual(self.reason("date", "8/5-8/7", reference=REFERENCE)["reason"], "unparsed")
        self.assertEqual(self.reason("time", "14:00–16:00")["reason"], "unparsed")

    def test_first_matching_reason_wins(self):
        self.assertEqual(self.reason("datetime", "05/03/2026 3點")["reason"], "unparsed")
        self.assertEqual(self.reason("datetime", "05/03/2026 下午3點")["candidates"], ["2026-05-03T15:00", "2026-03-05T15:00"])
        self.assertEqual(self.reason("datetime", "11月3日下午3點")["reason"], "no_year")
        self.assertEqual(self.reason("date", "8月5日 (Wed)")["reason"], "no_year")

    def test_candidates_follow_the_field_format(self):
        fields = {"x": {"type": "date", "instructions": "", "format": "%d.%m.%Y"}}
        out = run({"x": "05/03/2026"}, fields, "05/03/2026")
        self.assertEqual(out["unresolved"]["x"]["candidates"], ["03.05.2026", "05.03.2026"])


class Inferred(unittest.TestCase):
    def test_year_from_reference_is_flagged_but_relative_words_are_not(self):
        fields = {"a": DATE, "b": DATE, "c": DATE}
        out = run({"a": "1/15", "b": "明天", "c": "8月5日"}, fields, "1/15 明天 8月5日", REFERENCE)
        self.assertEqual(out["answers"], {"a": "2027-01-15", "b": "2026-07-21", "c": "2026-08-05"})
        self.assertEqual(out["inferred"], {"a": [{"reason": "year_from_reference", "found": ["1/15"]}],
                                           "c": [{"reason": "year_from_reference", "found": ["8月5日"]}]})
        self.assertEqual(out["spans"]["a"], [[0, 4]])

    def test_a_year_the_material_writes_is_not_inferred(self):
        out = run({"a": "2026-01-15"}, {"a": DATE}, "due 2026-01-15", REFERENCE)
        self.assertEqual(out["inferred"], {})


class Format(unittest.TestCase):
    def test_date_time_datetime_and_list_of_dates(self):
        fields = {
            "d": {"type": "date", "instructions": "", "format": "%d/%m/%Y"},
            "t": {"type": "time", "instructions": "", "format": "%H時%M分%S秒"},
            "dt": {"type": "datetime", "instructions": "", "format": "%Y%m%d-%H%M"},
            "many": {"type": "list", "items": "date", "instructions": "", "format": "%Y年%m月%d日"},
            "plain": DATE,
        }
        state = "2026-08-05 15:30 2026-08-05 15:30; 2026-09-09 2026-10-01"
        out = run({"d": "2026-08-05", "t": "15:30", "dt": "2026-08-05T15:30", "many": ["2026-09-09", "2026-10-01"],
                   "plain": "2026-08-05"}, fields, state)
        self.assertEqual(out["answers"], {"d": "05/08/2026", "t": "15時30分00秒", "dt": "20260805-1530",
                                          "many": ["2026年09月09日", "2026年10月01日"], "plain": "2026-08-05"})

    def test_inferred_readings_use_the_format_too(self):
        fields = {"t": {"type": "time", "instructions": "", "format": "%H.%M"}}
        out = run({"t": "20:00"}, fields, "晚餐 8點開始")
        self.assertEqual(out["answers"], {"t": "20.00"})
        self.assertEqual(out["inferred"]["t"][0]["readings"], ["08.00", "20.00"])

    def test_valid_year_month_renders_without_a_day_or_stays_as_written(self):
        fields = {"plain": DATE, "year_first": DATE | {"format": "%Y-%m"}, "month_first": DATE | {"format": "%m/%Y"}}
        out = run(dict.fromkeys(fields, "2021-06"), fields, "")
        self.assertEqual(out["answers"], {"plain": "2021-06", "year_first": "2021-06", "month_first": "06/2021"})

    def test_invalid_standard_dates_are_unparsed(self):
        for value in ("2026-02-30", "2026-13-01", "2026-13"):
            with self.subTest(value=value):
                out = run({"due": value}, {"due": DATE}, "")
                self.assertEqual(out["answers"], {"due": None})
                self.assertEqual(out["unresolved"], {"due": {"reason": "unparsed", "found": [value]}})
                self.assertNotIn("due", out["dropped"])
        out = run({"due": "2026-02-30"}, {"due": DATE}, "Year 2026. Due February 30.")  # passes the source check
        self.assertEqual((out["answers"], out["null_reasons"]), ({"due": None}, {"due": "unparsed"}))

    def test_validate_accepts_and_rejects_directives(self):
        def body(spec):
            return {"state": "x", "fields": {"d": spec}}

        self.assertIsNone(validate(body({"type": "date", "format": "%Y/%m/%d"})))
        self.assertIsNone(validate(body({"type": "list", "items": "datetime", "format": "%H:%M %d.%m.%Y"})))
        for spec in ({"type": "date", "format": "%B"}, {"type": "date", "format": "%H"}, {"type": "time", "format": "%%"},
                     {"type": "time", "format": "100%"}, {"type": "date", "format": ""}, {"type": "text", "format": "%Y"}):
            self.assertEqual(validate(body(spec))["code"], "invalid_format", spec)
        self.assertEqual(validate(body({"type": "date", "format": "%B"}))["field"], "d")


class Spans(unittest.TestCase):
    def test_text_lists_every_occurrence(self):
        state = "Seller: 小林書店. Pick up at 小林書店"
        out = run({"seller": "小林書店"}, {"seller": TEXT}, state)
        self.assertEqual(out["spans"], {"seller": [[8, 12], [25, 29]]})
        self.assertTrue(all(state[a:b] == "小林書店" for a, b in out["spans"]["seller"]))

    def test_number_span_is_the_number_written(self):
        state = "Total NT$1,280 元 and 月薪 4.5 萬"
        out = run({"a": 1280, "b": 45000, "c": 4.5}, {"a": NUMBER, "b": NUMBER, "c": NUMBER}, state)
        self.assertEqual([state[s:e] for s, e in out["spans"]["a"]], ["1,280"])
        self.assertEqual([state[s:e] for s, e in out["spans"]["b"]], ["4.5 萬"])
        self.assertEqual([state[s:e] for s, e in out["spans"]["c"]], ["4.5"])

    def test_number_span_skips_digits_inside_dates_and_clocks(self):
        state = "qty 3, shipped 05/03/2026 at 3:30"
        out = run({"q": 3}, {"q": NUMBER}, state)
        self.assertEqual([state[s:e] for s, e in out["spans"]["q"]], ["3"])
        self.assertEqual(out["spans"]["q"], [[4, 5]])

    def test_decimals_do_not_change_where_the_number_was_written(self):
        out = run({"x": 3.14159}, {"x": NUMBER | {"decimals": 2}}, "pi is 3.14159")
        self.assertEqual((out["answers"]["x"], out["spans"]["x"]), (3.14, [[6, 13]]))

    def test_full_date_and_clock_and_unknown_positions(self):
        state = "受理：2026年11月8日 … 11月8日下午3點到場"
        out = run({"d": "2026-11-08", "t": "15:00", "z": 0, "dur": "P2W"},
                  {"d": DATE, "t": TIME, "z": NUMBER, "dur": {"type": "duration", "unit": "days", "instructions": ""}},
                  state + " 免費 兩週")
        self.assertEqual([state[s:e] for s, e in out["spans"]["d"]], ["2026年11月8日", "11月8日"])
        self.assertEqual([state[s:e] for s, e in out["spans"]["t"]], ["下午3點"])
        self.assertNotIn("z", out["spans"])
        self.assertNotIn("dur", out["spans"])
        self.assertEqual(out["answers"]["dur"], 14)

    def test_no_spans_for_null_answers(self):
        out = run({"depart": {"conflict": ["8:40", "8點半"]}, "m": "8點"}, {"depart": TIME, "m": TIME}, STATE)
        self.assertEqual(out["spans"], {})


class ConfidenceGate(unittest.TestCase):
    fields = {"seller": TEXT, "total": NUMBER, "due": DATE | {"min_confidence": 0.9}}
    answers = {"seller": "小林書店", "total": 320, "due": "2026-08-05"}
    state = "小林書店 320 元 2026-08-05"

    def test_confidence_is_reported_for_every_filled_field(self):
        out = run(dict(self.answers), self.fields, self.state, confidence={"seller": 0.99, "total": 0.8, "due": 0.95})
        self.assertEqual(out["confidence"], {"seller": 0.99, "total": 0.8, "due": 0.95})
        self.assertEqual(out["unresolved"], {})

    def test_below_the_top_level_gate_the_value_moves_to_unresolved(self):
        out = run(dict(self.answers), self.fields, self.state, confidence={"seller": 0.99, "total": 0.4, "due": 0.95},
                  min_confidence=0.5)
        self.assertEqual(out["answers"]["total"], None)
        self.assertEqual(out["unresolved"], {"total": {"reason": "low_confidence", "value": 320, "confidence": 0.4}})
        self.assertEqual(out["confidence"], {"seller": 0.99, "due": 0.95})
        self.assertNotIn("total", out["spans"])

    def test_gate_holds_back_a_value_with_no_confidence_reading(self):
        out = run(dict(self.answers), self.fields, self.state, confidence={"seller": 0.99, "due": 0.95}, min_confidence=0.5)
        self.assertEqual(out["answers"]["total"], None)
        self.assertEqual(out["unresolved"], {"total": {"reason": "low_confidence", "value": 320, "confidence": None}})
        no_gate = run(dict(self.answers), self.fields, self.state, confidence={"seller": 0.99, "due": 0.95})
        self.assertEqual(no_gate["answers"]["total"], 320)

    def test_field_gate_overrides_the_top_level_one(self):
        out = run(dict(self.answers), self.fields, self.state, confidence={"seller": 0.99, "total": 0.8, "due": 0.85},
                  min_confidence=0.5)
        self.assertEqual(out["unresolved"], {"due": {"reason": "low_confidence", "value": "2026-08-05", "confidence": 0.85}})
        self.assertEqual(out["answers"]["total"], 320)

    def test_gate_runs_after_conversion_and_a_gated_value_is_the_converted_one(self):
        fields = {"due": {"type": "date", "instructions": "", "format": "%d/%m/%Y"}}
        out = run({"due": "8月5日"}, fields, "8月5日", REFERENCE, confidence={"due": 0.3}, min_confidence=0.5)
        self.assertEqual(out["unresolved"]["due"], {"reason": "low_confidence", "value": "05/08/2026", "confidence": 0.3})
        self.assertEqual((out["spans"], out["inferred"]), ({}, {}))

    def test_threshold_is_exclusive_and_no_gate_by_default(self):
        out = run(dict(self.answers), {"total": NUMBER}, self.state, confidence={"total": 0.5}, min_confidence=0.5)
        self.assertEqual(out["answers"]["total"], 320)
        out = run(dict(self.answers), {"total": NUMBER}, self.state, confidence={"total": 0.01})
        self.assertEqual(out["answers"]["total"], 320)

    def test_null_answers_have_no_confidence(self):
        out = run({"total": 999}, {"total": NUMBER}, "no figures here", confidence={"total": 0.9})
        self.assertEqual((out["answers"], out["confidence"]), ({"total": None}, {}))


class NullReasons(unittest.TestCase):
    def test_every_null_has_exactly_one_reason_and_only_nulls_do(self):
        fields = {"shop": TEXT, "number": TEXT, "meet": TIME, "ghost": TEXT, "tags": {"type": "list", "instructions": ""},
                  "times": {"type": "list", "items": "time", "instructions": ""}}
        answers = {"shop": "金棠飯店", "number": None, "meet": "8點", "ghost": "不在文件裡", "tags": ["不在", "也不在"],
                   "times": ["8點"]}
        out = run(answers, fields, STATE, confidence={"shop": 0.97, "number": 0.82, "ghost": 0.9})
        self.assertEqual(out["null_reasons"], {"number": "not_stated", "meet": "am_pm_unclear", "ghost": "not_in_source",
                                               "tags": "not_in_source", "times": "items_removed"})
        self.assertEqual(out["unresolved"]["times[0]"]["reason"], "am_pm_unclear")
        self.assertEqual(set(out["null_reasons"]), {k for k, v in out["answers"].items() if v is None})

    def test_a_null_the_model_wrote_carries_its_own_probability(self):
        out = run({"number": None, "ghost": "不在文件裡"}, {"number": TEXT, "ghost": TEXT}, STATE,
                  confidence={"number": 0.82, "ghost": 0.9})
        self.assertEqual(out["confidence"], {"number": 0.82})  # a removed value's number says nothing about the null

    def test_the_gate_never_touches_a_null_and_names_itself_as_the_reason(self):
        out = run({"number": None, "shop": "金棠飯店"}, {"number": TEXT, "shop": TEXT}, STATE,
                  confidence={"number": 0.3, "shop": 0.3}, min_confidence=0.5)
        self.assertEqual(out["null_reasons"], {"number": "not_stated", "shop": "low_confidence"})
        self.assertEqual(out["confidence"], {"number": 0.3})

    def test_a_field_the_model_omitted_is_missing_not_not_stated(self):
        out = finish({"number": None}, {"number": "missing"}, {"number": TEXT}, STATE, None)
        self.assertEqual(out["null_reasons"], {"number": "missing"})


class StandardFormDates(unittest.TestCase):
    """Answers as a general-v8-en model writes them: YYYY-MM-DD, --MM-DD (no year stated), YYYY-MM (no day stated)."""
    STATE = "Invoice dated 24 Oct 2021, due 03/04/2022. Meeting on March 5. Period: June 2021."
    DATE = {"type": "date", "instructions": ""}

    def test_a_date_without_a_year_takes_it_from_the_reference_or_says_no_year(self):
        out = finish({"meet": "--03-05"}, {}, {"meet": self.DATE}, self.STATE, date(2026, 7, 20))
        self.assertEqual(out["answers"], {"meet": "2026-03-05"})
        self.assertEqual(out["inferred"]["meet"][0]["reason"], "year_from_reference")
        out = finish({"meet": "--03-05"}, {}, {"meet": self.DATE}, self.STATE, None)
        self.assertEqual(out["null_reasons"], {"meet": "no_year"})
        self.assertEqual(out["unresolved"]["meet"]["parts"], {"month": 3, "day": 5})

    def test_a_year_and_month_stays_as_written_unless_the_format_needs_a_day(self):
        fields = {"period": self.DATE, "formatted": self.DATE | {"format": "%d/%m/%Y"}}
        out = finish({"period": "2021-06", "formatted": "2021-06"}, {}, fields, self.STATE, None)
        self.assertEqual(out["answers"], {"period": "2021-06", "formatted": None})
        self.assertEqual(out["null_reasons"], {"formatted": "no_day"})

    def test_a_date_the_source_writes_in_an_open_order_is_order_unclear_not_missing_from_the_source(self):
        fields = {"due": self.DATE | {"format": "%d/%m/%Y"}, "ghost": self.DATE, "ghost_month": self.DATE, "ghost_day": self.DATE}
        out = finish({"due": "2022-04-03", "ghost": "2020-01-01", "ghost_month": "2019-06", "ghost_day": "--07-09"}, {},
                     fields, self.STATE, None)
        self.assertEqual(out["null_reasons"], {"due": "order_unclear", "ghost": "not_in_source",
                                               "ghost_month": "not_in_source", "ghost_day": "not_in_source"})
        self.assertEqual(out["unresolved"]["due"]["candidates"], ["04/03/2022", "03/04/2022"])
        self.assertNotIn("due", out["dropped"])


class Validate(unittest.TestCase):
    def test_error_codes(self):
        ok = {"state": "x", "fields": {"a": TEXT}}
        self.assertIsNone(validate(ok))
        cases = {
            "invalid_request": [[], {"state": "", "fields": {"a": TEXT}}, {"state": "x", "fields": {}},
                                ok | {"min_confidence": 1.5}, ok | {"min_confidence": True}],
            "invalid_field": [{"state": "x", "fields": {"欄位": TEXT}}, {"state": "x", "fields": {"a": {"type": "blob"}}},
                              {"state": "x", "fields": {"a": TEXT | {"min_confidence": -1}}},
                              {"state": "x", "fields": {"a": {"type": "list", "items": {"c": TEXT | {"min_confidence": 0.5}}}}}],
            "too_many_fields": [{"state": "x", "fields": {f"f{chr(97 + i)}": TEXT for i in range(21)}}],
            "invalid_reference_date": [ok | {"reference_date": "2026-13-01"}, ok | {"reference_date": 5}, ok | {"reference_date": "20260720"}],
        }
        for code, bodies in cases.items():
            for body in bodies:
                self.assertEqual(validate(body)["code"], code, body)
        self.assertEqual(validate({"state": "x", "fields": {"a": {"type": "blob"}}})["field"], "a")
        self.assertIsNone(validate(ok | {"min_confidence": 0.5, "reference_date": "2026-07-20"}))

    def test_non_string_field_and_column_names_use_invalid_field(self):
        extractor = Extractor(object(), object(), "cpu", {})
        message = "field names must be English (ASCII characters), e.g. invoice_number; got: 1"
        for fields in ({1: TEXT}, {"rows": {"type": "list", "items": {1: TEXT}}}):
            with self.subTest(fields=fields):
                error = validate({"state": "x", "fields": fields})
                self.assertEqual((error["code"], error["message"]), ("invalid_field", message))
                with self.assertRaises(ExtractionError) as raised:
                    extractor.extract("x", fields)
                self.assertEqual((raised.exception.status, raised.exception.code, raised.exception.message),
                                 (400, "invalid_field", message))


if __name__ == "__main__":
    unittest.main()
