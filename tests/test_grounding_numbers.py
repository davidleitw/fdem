"""Signed and scientific numeric source checks, source spans, and API handling."""

import unittest
from decimal import Decimal

from fdem.extract import parse_answer
from fdem.grounding import MULTIPLIERS, grounded, numbers_in, source_spans
from fdem.serve import finish


class GroundingNumbers(unittest.TestCase):
    def test_reported_failures_and_sign_dropped_magnitude(self):
        for value, state in (
            (-12.5, "Net loss: -12.5 million"),
            (-3, "Temperature: −3 °C"),
            (-12.5, "Net loss: (12.5) million"),
            (1.2e-5, "Rate 1.2e-5 per hour"),
            (12.5, "Net loss: -12.5 million"),
        ):
            with self.subTest(value=value, state=state):
                self.assertTrue(grounded(value, "number", state))

    def test_minus_sign_boundaries(self):
        for before in ("", " ", "\n", ":", "=", "(", "[", ",", "_", "."):
            for sign in ("-", "−", "－"):
                for space in ("", " "):
                    state = before + sign + space + "12.5"
                    with self.subTest(state=state):
                        self.assertTrue(grounded(-12.5, "number", state))
                        self.assertTrue(grounded(12.5, "number", state))
                        self.assertEqual(source_spans(-12.5, "number", state), [(len(before), len(state))])

    def test_non_sign_hyphens_keep_only_the_unsigned_readings(self):
        for state, magnitudes in (
            ("2024-05-01", (2024, 5, 1)),
            ("10-20", (10, 20)),
            ("349-7508", (349, 7508)),
            ("COVID-19", (19,)),
            ("A-3", (3,)),
            ("A－3", (3,)),
            ("A- 3", (3,)),
            ("A− 3", (3,)),
        ):
            for magnitude in magnitudes:
                with self.subTest(state=state, magnitude=magnitude):
                    self.assertTrue(grounded(magnitude, "number", state))
                    self.assertFalse(grounded(-magnitude, "number", state))
                    self.assertIsNone(source_spans(-magnitude, "number", state))

    def test_ascii_prefix_blocks_signs_but_non_ascii_prefixes_do_not(self):
        for state, value, span in (
            ("氣溫-5度", -5, (2, 4)),
            ("最低溫-3°C", -3, (3, 5)),
            ("淨利-1.2億元", -120000000, (2, 7)),
            ("字-3", -3, (1, 3)),
            ("é−3", -3, (1, 3)),
            ("氣溫－5度", -5, (2, 4)),
        ):
            with self.subTest(state=state):
                self.assertTrue(grounded(value, "number", state))
                self.assertIn(span, source_spans(value, "number", state))

        for state, magnitude in (
            ("x−3", 3),
            ("3−4", 4),
            ("A-12", 12),
            ("A－12", 12),
            ("2024-05-01", 5),
            ("COVID-19", 19),
            ("Tel 349-7508", 7508),
        ):
            with self.subTest(state=state):
                self.assertTrue(grounded(magnitude, "number", state))
                self.assertFalse(grounded(-magnitude, "number", state))
                self.assertIsNone(source_spans(-magnitude, "number", state))

    def test_minus_accepts_at_most_one_ascii_space(self):
        for state in ("-  3", "−  3", "－  3", "-\t3", "−\n3", "－\t3"):
            with self.subTest(state=state):
                self.assertFalse(grounded(-3, "number", state))

    def test_accounting_parentheses_and_spans(self):
        state = "Net loss: (12.5) million"
        self.assertTrue(grounded(12.5, "number", state))
        self.assertEqual(source_spans(-12.5, "number", state), [(10, 16)])

    def test_scientific_notation_with_signed_mantissas(self):
        for expression, value in (
            ("1.2e-5", 1.2e-5),
            ("1.2e－5", 1.2e-5),
            ("1.2E+03", 1200),
            ("1.2 × 10^-5", 1.2e-5),
            ("1.2x10^-5", 1.2e-5),
            ("1.2×10⁻⁵", 1.2e-5),
            ("1.2×10³", 1200),
            ("1.2×10⁻¹²", 1.2e-12),
            ("1.2×10⁺⁰³", 1200),
        ):
            for sign in ("", "-", "−", "－", "- ", "− ", "－ "):
                state = "Rate: " + sign + expression + " per hour"
                wanted = -value if sign else value
                with self.subTest(state=state):
                    self.assertTrue(grounded(wanted, "number", state))
                    self.assertTrue(grounded(value, "number", state))
                    self.assertEqual(source_spans(wanted, "number", state), [(6, 6 + len(sign + expression))])
                    self.assertFalse(grounded(wanted * 2, "number", state))

    def test_scientific_mantissa_obeys_minus_boundaries(self):
        for before in ("A", "9", "_", "."):
            for expression in ("1.2e-5", "1.2×10⁻⁵", "1.2x10^-5"):
                state = before + "-" + expression
                with self.subTest(state=state):
                    self.assertFalse(grounded(1.2e-5, "number", state))
                    self.assertFalse(grounded(-1.2e-5, "number", state))

        for before in ("字", "é"):
            state = before + "-1.2e-5"
            with self.subTest(state=state):
                self.assertTrue(grounded(-1.2e-5, "number", state))
                self.assertIn((1, len(state)), source_spans(-1.2e-5, "number", state))

    def test_scientific_notation_respects_ascii_identifier_boundaries(self):
        for state, magnitude, components in (
            ("a1e5", Decimal("1e5"), {Decimal(1), Decimal(5)}),
            ("SKU-3e4", Decimal("3e4"), {Decimal(3), Decimal(4)}),
            ("0x1e5", Decimal("1e5"), {Decimal(0), Decimal(1), Decimal(5)}),
            ("deadbeef12e3", Decimal("12e3"), {Decimal(12), Decimal(3)}),
            ("5e3rd", Decimal("5e3"), {Decimal(5), Decimal(3)}),
            ("_1e5", Decimal("1e5"), {Decimal(1), Decimal(5)}),
            (".1e5", Decimal("1e5"), {Decimal(1), Decimal(5)}),
            ("A-3e4", Decimal("3e4"), {Decimal(3), Decimal(4)}),
            ("9-3e4", Decimal("3e4"), {Decimal(3), Decimal(4)}),
            ("_-3e4", Decimal("3e4"), {Decimal(3), Decimal(4)}),
            (".-3e4", Decimal("3e4"), {Decimal(3), Decimal(4)}),
            ("1e5a", Decimal("1e5"), {Decimal(1), Decimal(5)}),
            ("1e55x", Decimal("1e55"), {Decimal(1), Decimal(55)}),
            ("1e5_", Decimal("1e5"), {Decimal(1), Decimal(5)}),
            ("1e5million", Decimal("1e5"), {Decimal(1), Decimal(5)}),
        ):
            with self.subTest(state=state):
                found = numbers_in(state)
                self.assertNotIn(magnitude, found)
                self.assertNotIn(-magnitude, found)
                self.assertLessEqual(components, found)

        self.assertIn(Decimal("1e5"), numbers_in("1e5個"))
        self.assertIn(Decimal("1e5"), numbers_in("1e5萬a"))

    def test_legacy_permissive_negative_readings_remain_supported(self):
        for value, state, span in (
            (-10, "5 - 10", (2, 6)),
            (-3, "- 3 items", (0, 3)),
            (-3, "see note (3)", (9, 12)),
            (-2024, "(2024)", (0, 6)),
        ):
            with self.subTest(state=state):
                self.assertTrue(grounded(value, "number", state))
                self.assertIn(span, source_spans(value, "number", state))
        for state in ("Loss –3.5", "Loss —3.5"):
            with self.subTest(state=state):
                self.assertFalse(grounded(-3.5, "number", state))
                self.assertIsNone(source_spans(-3.5, "number", state))

    def test_decimal_overflowing_scaled_readings_do_not_raise(self):
        infinity = Decimal("Infinity")
        for state, overflow in (
            ("1e999999 million", Decimal("1e1000005")),
            ("1e999999999 k", Decimal("1e1000000002")),
            ("1.5e999999 萬", Decimal("1.5e1000003")),
        ):
            with self.subTest(state=state):
                found = numbers_in(state)
                self.assertNotIn(overflow, found)
                self.assertNotIn(infinity, found)
                self.assertFalse(grounded(overflow, "number", state))
                self.assertFalse(grounded(infinity, "number", state))
                self.assertIsNone(source_spans(overflow, "number", state))
                self.assertIsNone(source_spans(infinity, "number", state))

        unrepresentable = "1e999999999999999999999999 k"
        with self.subTest(state=unrepresentable):
            found = numbers_in(unrepresentable)
            self.assertNotIn(infinity, found)
            self.assertFalse(grounded(infinity, "number", unrepresentable))
            self.assertIsNone(source_spans(infinity, "number", unrepresentable))

    def test_scientific_notation_keeps_legacy_component_readings(self):
        for state, legacy in (
            ("1.2e-5", {Decimal("1.2"), Decimal(5)}),
            ("1.2E+03", {Decimal("1.2"), Decimal(3)}),
            ("1.2 × 10^-5", {Decimal("1.2"), Decimal(10), Decimal(5)}),
            ("1.2×10⁻⁵", {Decimal("1.2"), Decimal(10)}),
        ):
            with self.subTest(state=state):
                self.assertLessEqual(legacy, numbers_in(state))

    def test_existing_separators_and_signed_variants(self):
        for expression, readings in (
            ("1,280", (1280,)),
            ("60.000", (60, 60000)),
            ("9.500,00", (9.5, 9500, 0)),
            ("３", (3,)),
        ):
            for value in readings:
                with self.subTest(expression=expression, value=value):
                    self.assertTrue(grounded(value, "number", expression))
            for value in readings[:1]:
                self.assertTrue(grounded(-value, "number", "−" + expression))
        self.assertTrue(grounded(-60000, "number", "−60.000"))

    def test_multiplier_units_and_signed_spans(self):
        for unit, multiplier in MULTIPLIERS.items():
            state = "Amount: -12.5 " + unit
            with self.subTest(unit=unit):
                for value in (12.5, -12.5, 12.5 * multiplier, -12.5 * multiplier):
                    self.assertTrue(grounded(value, "number", state))
                self.assertEqual(source_spans(-12.5 * multiplier, "number", state), [(8, len(state))])

    def test_zero_words_stay_grounded(self):
        for word in ("免", "無", "沒有", "没有", "不收", "不用", "零", "なし", "無料",
                     "free", "waived", "no", "none", "nil", "n/a"):
            with self.subTest(word=word):
                self.assertTrue(grounded(0, "number", word))

    def test_signed_spans_list_every_occurrence(self):
        state = "Values: -3, − 3, (3)"
        spans = source_spans(-3, "number", state)
        self.assertEqual([state[start:end] for start, end in spans], ["-3", "− 3", "(3)"])

    def test_spaced_accounting_parentheses_from_tables(self):
        # Companies House renderings: spaces inside the parentheses, or ")" pushed into the next cell.
        for text, value, span in (("Net assets ( 47,852)", -47852, (11, 20)), ("Net assets (29,863 )", -29863, (11, 20)),
                                  ("| (50,274 | ) |", -50274, (2, 13)), ("equity (6  )", -6, (7, 12)), ("| (374   | ) |", -374, (2, 12)),
                                  ("( 1 234,50 )", Decimal("-1234.50"), (0, 12))):
            with self.subTest(text=text):
                self.assertTrue(grounded(value, "number", text))
                self.assertIn(span, source_spans(value, "number", text))
        for text in ("(5 x)", "(   5)", "(5 | | )", "(5" + " " * 13 + ")"):  # more than two spaces after "(", two cell breaks, over 12 spaces
            with self.subTest(text=text):
                self.assertFalse(grounded(-5, "number", text))


class NumberAnswerHandling(unittest.TestCase):
    def test_parse_and_api_preserve_negative_and_scientific_values(self):
        fields = {"value": {"type": "number", "instructions": ""}}
        for literal, value, expression in (
            ("-12.5", -12.5, "-12.5"),
            ("-3", -3, "−3"),
            ("-12.5", -12.5, "(12.5)"),
            ("1.2e-5", 1.2e-5, "1.2e-5"),
            ("-1.2e-5", -1.2e-5, "−1.2×10⁻⁵"),
            ("-1.2E+03", -1200, "-1.2E+03"),
        ):
            with self.subTest(literal=literal, expression=expression):
                answers, errors, dropped = parse_answer('{"value": ' + literal + '}', fields)
                self.assertEqual((answers, errors, dropped), ({"value": value}, [], {}))
                out = finish(answers, dropped, fields, "Value: " + expression, None)
                self.assertEqual(out["answers"], {"value": value})
                self.assertEqual(out["dropped"], {})
                self.assertEqual(out["unresolved"], {})
                self.assertEqual(out["spans"], {"value": [[7, 7 + len(expression)]]})

    def test_api_decimal_rounding_keeps_sign_and_original_span(self):
        for value, expression, decimals, expected in (
            (-12.55, "−12.55", 1, -12.6),
            (-12.5, "-12.5", 0, -13),
            (-1.25e-5, "-1.25e-5", 6, -0.000013),
        ):
            with self.subTest(expression=expression, decimals=decimals):
                fields = {"value": {"type": "number", "decimals": decimals}}
                out = finish({"value": value}, {}, fields, expression, None)
                self.assertEqual(out["answers"], {"value": expected})
                self.assertEqual(out["spans"], {"value": [[0, len(expression)]]})


if __name__ == "__main__":
    unittest.main()
