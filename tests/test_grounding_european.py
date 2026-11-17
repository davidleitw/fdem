"""Additive European numeric readings, source spans, and extraction handling."""

import unittest
from decimal import Decimal, localcontext

from fdem.extract import ground
from fdem.grounding import MULTIPLIERS, grounded, numbers_in, source_spans
from fdem.serve import finish


class EuropeanNumbers(unittest.TestCase):
    def test_space_grouped_examples_positive_and_negative(self):
        for expression, value in (("350 000", 350000), ("1 234 567", 1234567),
                                  ("2 500", 2500)):
            for sign in ("", "-", "−", "－", "- ", "− ", "－ "):
                state = "Amount: " + sign + expression + " EUR"
                wanted = -value if sign else value
                with self.subTest(state=state):
                    self.assertTrue(grounded(wanted, "number", state))
                    self.assertTrue(grounded(value, "number", state))
                    self.assertIn((8, 8 + len(sign + expression)), source_spans(wanted, "number", state))

    def test_comma_decimal_examples_positive_and_negative(self):
        for expression, literal in (
            ("500,50", "500.50"), ("12,5", "12.5"), ("3,50", "3.50"),
            ("12 500,50", "12500.50"), ("12.500,50", "12500.50"),
            ("1.234.567,8", "1234567.8"), ("350 000,00", "350000.00"),
            ("1 234 567,89", "1234567.89"), ("3 500,00", "3500.00"),
        ):
            value = Decimal(literal)
            for sign in ("", "-", "−", "－", "- ", "− ", "－ "):
                state = "Amount: " + sign + expression + " EUR"
                wanted = value.copy_negate() if sign else value
                with self.subTest(state=state):
                    self.assertTrue(grounded(wanted, "number", state))
                    self.assertTrue(grounded(value, "number", state))
                    self.assertIn((8, 8 + len(sign + expression)), source_spans(wanted, "number", state))

    def test_reported_extraction_failures_keep_the_answer(self):
        fields = {"value": {"type": "number"}}
        for state, value, expression in (
            ("Estimated value excluding VAT: 350 000,00 EUR", 350000, "350 000,00"),
            ("1 234 567,89 EUR", 1234567.89, "1 234 567,89"),
            ("12 500,50", 12500.5, "12 500,50"),
            ("12.500,50 €", 12500.5, "12.500,50"),
            ("Value: 3 500,00 EUR and 2 lots", 3500, "3 500,00"),
        ):
            with self.subTest(state=state):
                self.assertEqual(ground({"value": value}, fields, state), ({"value": value}, []))
                out = finish({"value": value}, {}, fields, state, None)
                self.assertEqual(out["answers"], {"value": value})
                self.assertEqual(out["dropped"], {})
                start = state.index(expression)
                self.assertEqual(out["spans"], {"value": [[start, start + len(expression)]]})

    def test_each_supported_space_separator(self):
        for separator in (" ", "\u00a0", "\u202f", "\u2009"):
            for tail, value in (("", 1234567), (",89", Decimal("1234567.89"))):
                expression = separator.join(("1", "234", "567")) + tail
                for prefix in ("", "− "):
                    state = "Value: " + prefix + expression + " EUR"
                    wanted = -value if prefix else value
                    with self.subTest(state=state):
                        self.assertTrue(grounded(wanted, "number", state))
                        self.assertIn((7, len(state) - 4), source_spans(wanted, "number", state))

    def test_mixed_supported_separators(self):
        self.assertIn(Decimal("1234567.89"), numbers_in("1\u00a0234\u202f567,89"))
        self.assertIn(Decimal(1234567), numbers_in("1\u2009234 567"))

    def test_exactly_one_supported_space_is_required(self):
        for separator in ("  ", "\t", "\n", "\r", "\u2002", " \u00a0"):
            for suffix, value in (("", 350000), (",50", Decimal("350000.50"))):
                with self.subTest(separator=repr(separator), suffix=suffix):
                    self.assertNotIn(value, numbers_in("350" + separator + "000" + suffix))

    def test_group_sizes_and_attached_prefix_boundaries(self):
        for state, forbidden in (
            ("1234 567", 1234567), ("1 23", 123), ("1 2345", 1234),
            ("12 3456", 12345), ("1 234 567", 1234),
            ("A350 000", 350000), ("9350 000", 350000),
            (".350 000", 350000), (",350 000", 350000),
            ("A350 000,50", Decimal("350000.50")),
            (".12.500,50", Decimal("12500.50")),
            ("A500,50", Decimal("500.50")),
            ("12.50,50", Decimal("1250.50")),
            ("12 500,500", Decimal("12500.5")),
            ("500,5000", Decimal("500.5")),
            ("1 234５", 1234), ("500,50５", Decimal("500.5")),
        ):
            with self.subTest(state=state):
                self.assertNotIn(Decimal(forbidden), numbers_in(state))
        # The prefix rule blocks ASCII letters only, even with case-insensitive units.
        for prefix in ("字", "é", "K", "ſ", "İ", "ı"):
            with self.subTest(prefix=prefix):
                self.assertIn(Decimal(350000), numbers_in(prefix + "350 000"))
                self.assertIn(Decimal("12500.5"), numbers_in(prefix + "12.500,50"))

    def test_years_and_numeric_date_add_nothing(self):
        self.assertEqual(numbers_in("2024 2025"), {Decimal(2024), Decimal(2025)})
        self.assertEqual(numbers_in("01 02 2025"), {Decimal(1), Decimal(2), Decimal(2025)})

    def test_legacy_readings_are_kept(self):
        for state, legacy in (
            ("3,50", {Decimal(350)}),
            ("350 000", {Decimal(350), Decimal(0)}),
            ("1 234 567,89", {Decimal(1), Decimal(234), Decimal(56789)}),
            ("12 500,50", {Decimal(12), Decimal(50050)}),
        ):
            with self.subTest(state=state):
                self.assertLessEqual(legacy, numbers_in(state))

    def test_accepted_telephone_looseness(self):
        self.assertIn(Decimal(1234), numbers_in("Tel +353 1 234 5678"))

    def test_accepted_lot_number_looseness(self):
        found = numbers_in("Lot 2 500 000 EUR")
        self.assertLessEqual({Decimal(2500000), Decimal(500000)}, found)

    def test_three_decimal_digits_stay_thousands(self):
        for state, expected, forbidden in (("1,234", 1234, "1.234"),
                                           ("12,500", 12500, "12.5"),
                                           ("500,500", 500500, "500.5")):
            with self.subTest(state=state):
                self.assertEqual(numbers_in(state), {Decimal(expected)})
                self.assertNotIn(Decimal(forbidden), numbers_in(state))

    def test_english_and_cjk_readings_are_unchanged(self):
        for state, expected in (
            ("1,234", {Decimal(1234)}), ("1,234.5", {Decimal("1234.5")}),
            ("1.5", {Decimal("1.5")}), ("60.000", {Decimal(60), Decimal(60000)}),
            ("月薪4.5萬", {Decimal("4.5"), Decimal(45000)}),
            ("価格は1.2万円です", {Decimal("1.2"), Decimal(12000)}),
            ("３千円", {Decimal(3), Decimal(3000)}),
            ("about $1.2 million", {Decimal("1.2"), Decimal(1200000)}),
        ):
            with self.subTest(state=state):
                self.assertEqual(numbers_in(state), expected)

    def test_multipliers_and_full_signed_spans(self):
        for expression, literal in (("1,5", "1.5"), ("2 500", "2500"),
                                    ("12.500,50", "12500.50"),
                                    ("1 234,5", "1234.5")):
            for unit, multiplier in MULTIPLIERS.items():
                value = Decimal(literal) * multiplier
                for sign in ("", "− "):
                    state = "Amount: " + sign + expression + " " + unit
                    wanted = -value if sign else value
                    with self.subTest(state=state):
                        self.assertTrue(grounded(wanted, "number", state))
                        self.assertIn((8, len(state)), source_spans(wanted, "number", state))

    def test_sign_boundaries_and_spacing_follow_existing_rule(self):
        for expression, literal in (("12 500,50", "12500.50"), ("1,5", "1.5")):
            negative = -Decimal(literal)
            for prefix in ("A-", "9−", "x－ ", "-  ", "−\t", "－\n", "–", "—"):
                with self.subTest(prefix=prefix, expression=expression):
                    self.assertNotIn(negative, numbers_in(prefix + expression))
            for prefix in ("字-", "é−", "_-", ".－ "):
                with self.subTest(prefix=prefix, expression=expression):
                    self.assertIn(negative, numbers_in(prefix + expression))

    def test_accounting_parentheses_include_full_expression(self):
        for expression, literal in (("350 000", "350000"), ("500,50", "500.50"),
                                    ("12.500,50", "12500.50"),
                                    ("1 234 567,89", "1234567.89"),
                                    ("1,5 million", "1500000"), ("2 500 k", "2500000")):
            state = "Loss: (" + expression + ") EUR"
            with self.subTest(state=state):
                value = Decimal(literal)
                self.assertTrue(grounded(value, "number", state))
                self.assertTrue(grounded(-value, "number", state))
                self.assertIn((6, len(state) - 4), source_spans(-value, "number", state))
        state = "Loss: (1,5) million"
        self.assertEqual(source_spans(-1.5, "number", state), [(6, 11)])
        self.assertFalse(grounded(-1500000, "number", state))

    def test_every_occurrence_has_a_full_span(self):
        state = "Values: 12 500,50; −12.500,50; (12500,50)"
        spans = source_spans(12500.5, "number", state)
        self.assertEqual([state[s:e] for s, e in spans], ["12 500,50", "12.500,50", "12500,50"])
        spans = source_spans(-12500.5, "number", state)
        self.assertEqual([state[s:e] for s, e in spans], ["−12.500,50", "(12500,50)"])

    def test_decimal_exceptions_do_not_escape(self):
        with localcontext() as context:
            context.Emax = 5
            for expression in ("1,5 million", "2 500 k", "(1 234,5 million)"):
                with self.subTest(expression=expression):
                    found = numbers_in(expression)
                    self.assertNotIn(Decimal("Infinity"), found)
                    self.assertFalse(grounded(Decimal("Infinity"), "number", expression))
                    self.assertIsNone(source_spans(Decimal("Infinity"), "number", expression))

    def test_long_run_of_groups_stays_fast_and_gives_no_reading(self):
        # Review 2026-11-08: unbounded groups made each start position scan to the end of the run (22 s on 100k
        # characters). Runs longer than 7 groups give no reading; amounts never have more than 21 digits.
        import time
        state = " ".join(["123"] * 25000)
        started = time.perf_counter()
        found = numbers_in(state)
        self.assertLess(time.perf_counter() - started, 1.0)
        self.assertNotIn(Decimal("123123123123123123123123"), found)
        self.assertTrue(grounded(123456789012345678901, "number", "Total 123 456 789 012 345 678 901 EUR"))

    def test_decimal_after_a_space_run_is_not_cut_off(self):
        # "12 500,50" is 12500.50; a model that drops the cents must not have 12500 kept.
        for state in ("Amount: 12 500,50 EUR", "Amount: 1 234 567,89 EUR", "Amount: 12 500.50"):
            with self.subTest(state=state):
                self.assertNotIn(Decimal("12500"), numbers_in(state))
                self.assertNotIn(Decimal("1234567"), numbers_in(state))

    def test_accepted_comma_looseness(self):
        # Pinned: a decimal comma is also read from times and short lists.
        self.assertTrue(grounded(10.3, "number", "Opening at 10,30 Uhr"))
        self.assertTrue(grounded(1.2, "number", "Options 1,2,3"))


if __name__ == "__main__":
    unittest.main()
