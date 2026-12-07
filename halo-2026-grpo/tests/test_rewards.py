"""Unit tests for the reward mirrors in src/rewards.py."""

from __future__ import annotations

import json
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import rewards  # noqa: E402
from build_dataset import INVOICE_SCHEMA  # noqa: E402

GOOD_INVOICE = {
    "vendor": "Northwind Supply",
    "invoice_id": "INV-4821",
    "amount_usd": 1284.5,
    "due_date": "2026-11-30",
    "line_items": [
        {"sku": "ABC-120", "qty": 4, "unit_price_usd": 96.0},
        {"sku": "XYZ-004", "qty": 1, "unit_price_usd": 900.5},
    ],
}


class BoxedExtractionTest(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(rewards.extract_boxed(r"so \boxed{42} done"), "42")

    def test_last_one_wins(self):
        self.assertEqual(rewards.extract_boxed(r"\boxed{1} then \boxed{2}"), "2")

    def test_space_before_brace(self):
        self.assertEqual(rewards.extract_boxed(r"\boxed {7}"), "7")

    def test_nested_braces(self):
        self.assertEqual(rewards.extract_boxed(r"\boxed{1{2}3}"), "1{2}3")

    def test_empty_box_scores_nothing(self):
        self.assertIsNone(rewards.extract_boxed(r"\boxed{}"))
        self.assertIsNone(rewards.extract_boxed(r"\boxed{   }"))

    def test_unclosed(self):
        self.assertIsNone(rewards.extract_boxed(r"\boxed{42"))

    def test_missing(self):
        self.assertIsNone(rewards.extract_boxed("the answer is 42"))


class NormalizationTest(unittest.TestCase):
    def test_commas_and_dollars(self):
        self.assertEqual(rewards.normalize_answer("$1,284.50"), "1284.50")

    def test_solution_marker(self):
        self.assertEqual(rewards.normalize_answer("work\n#### 18"), "18")

    def test_trailing_period(self):
        self.assertEqual(rewards.normalize_answer("18."), "18")

    def test_percent(self):
        self.assertAlmostEqual(rewards.as_number("12.5%"), 0.125)

    def test_fraction(self):
        self.assertAlmostEqual(rewards.as_number("3/4"), 0.75)

    def test_scientific(self):
        self.assertAlmostEqual(rewards.as_number("1e+3"), 1000.0)

    def test_not_a_number(self):
        self.assertIsNone(rewards.as_number("twelve"))

    def test_equal_by_number(self):
        self.assertTrue(rewards.answers_equal("1000", "1e3"))
        self.assertTrue(rewards.answers_equal("$1,284.50", "1284.5"))

    def test_not_equal(self):
        self.assertFalse(rewards.answers_equal("18", "19"))


class ExactMatchTest(unittest.TestCase):
    def test_correct_answer(self):
        self.assertEqual(rewards.exact_match_score(r"reasoning \boxed{18}", "18"), 1.0)

    def test_wrong_answer(self):
        self.assertEqual(rewards.exact_match_score(r"reasoning \boxed{19}", "18"), 0.0)

    def test_no_box(self):
        self.assertEqual(rewards.exact_match_score("18", "18"), 0.0)

    def test_empty_completion(self):
        self.assertEqual(rewards.exact_match_score("", "18"), 0.0)

    def test_answer_from_solution_marker(self):
        self.assertEqual(rewards.exact_match_score(r"\boxed{18}", "step\n#### 18"), 1.0)


class FormatTest(unittest.TestCase):
    def test_default_pattern(self):
        completion = "<think>work</think>\n<answer>\\boxed{18}</answer>"
        self.assertEqual(rewards.format_score(completion), 1.0)

    def test_missing_think_block(self):
        self.assertEqual(rewards.format_score("<answer>\\boxed{18}</answer>"), 0.0)

    def test_order_matters(self):
        completion = "<answer>18</answer><think>late</think>"
        self.assertEqual(rewards.format_score(completion), 0.0)

    def test_multiline_answer_matches(self):
        completion = "<think>a\nb</think>\n<answer>{\n\"a\": 1\n}</answer>"
        self.assertEqual(rewards.format_score(completion), 1.0)

    def test_answer_only_pattern(self):
        self.assertEqual(
            rewards.format_score("<answer>{}</answer>", rewards.ANSWER_TAG_PATTERN), 1.0
        )


class JsonExtractionTest(unittest.TestCase):
    def test_answer_tag(self):
        value, reason = rewards.extract_json_object('<answer>{"a": 1}</answer>')
        self.assertEqual(value, {"a": 1})
        self.assertEqual(reason, "ok")

    def test_fenced_block(self):
        value, _ = rewards.extract_json_object('here:\n```json\n{"a": [1, 2]}\n```\n')
        self.assertEqual(value, {"a": [1, 2]})

    def test_bare_object(self):
        value, _ = rewards.extract_json_object('The record is {"a": {"b": 2}} as asked.')
        self.assertEqual(value, {"a": {"b": 2}})

    def test_brace_inside_string_does_not_confuse_depth(self):
        value, _ = rewards.extract_json_object('<answer>{"a": "}"}</answer>')
        self.assertEqual(value, {"a": "}"})

    def test_broken(self):
        value, reason = rewards.extract_json_object("<answer>{\"a\": }</answer>")
        self.assertIsNone(value)
        self.assertIn("json error", reason)

    def test_none(self):
        value, reason = rewards.extract_json_object("no json here")
        self.assertIsNone(value)
        self.assertTrue(reason)


class SchemaValidationTest(unittest.TestCase):
    def test_gold_passes(self):
        self.assertEqual(rewards.validate_json(GOOD_INVOICE, INVOICE_SCHEMA), [])

    def test_missing_key(self):
        broken = {key: value for key, value in GOOD_INVOICE.items() if key != "vendor"}
        errors = rewards.validate_json(broken, INVOICE_SCHEMA)
        self.assertTrue(any("missing required key" in error for error in errors))

    def test_extra_key_refused(self):
        broken = dict(GOOD_INVOICE, note="hi")
        errors = rewards.validate_json(broken, INVOICE_SCHEMA)
        self.assertTrue(any("unexpected key" in error for error in errors))

    def test_wrong_type(self):
        broken = dict(GOOD_INVOICE, amount_usd="1284.50")
        errors = rewards.validate_json(broken, INVOICE_SCHEMA)
        self.assertTrue(any("expected number" in error for error in errors))

    def test_integer_is_not_boolean(self):
        self.assertFalse(rewards._is_type(True, "integer"))
        self.assertTrue(rewards._is_type(3, "integer"))
        self.assertTrue(rewards._is_type(3.5, "number"))

    def test_pattern(self):
        broken = dict(GOOD_INVOICE, due_date="11/30/2026")
        errors = rewards.validate_json(broken, INVOICE_SCHEMA)
        self.assertTrue(any("does not match" in error for error in errors))

    def test_nested_item_error_names_path(self):
        broken = dict(
            GOOD_INVOICE,
            line_items=[{"sku": "abc", "qty": 0, "unit_price_usd": -1}],
        )
        errors = rewards.validate_json(broken, INVOICE_SCHEMA)
        joined = "\n".join(errors)
        self.assertIn("$.line_items[0].sku", joined)
        self.assertIn("$.line_items[0].qty", joined)

    def test_minimum(self):
        errors = rewards.validate_json({"amount": -5}, {"type": "object", "properties": {}})
        self.assertEqual(errors, [])
        errors = rewards.validate_json(-5, {"type": "number", "minimum": 0})
        self.assertTrue(errors)

    def test_any_of(self):
        schema = {"anyOf": [{"type": "string"}, {"type": "integer"}]}
        self.assertEqual(rewards.validate_json("a", schema), [])
        self.assertEqual(rewards.validate_json(3, schema), [])
        self.assertTrue(rewards.validate_json(3.5, schema))

    def test_unsupported_keywords_reported(self):
        schema = {"type": "object", "oneOf": [{"type": "object"}]}
        self.assertIn("oneOf", rewards.unsupported_keywords(schema))


class SchemaAndFieldScoresTest(unittest.TestCase):
    def test_gold_schema_score(self):
        completion = "<answer>" + json.dumps(GOOD_INVOICE) + "</answer>"
        self.assertEqual(rewards.schema_score(completion, INVOICE_SCHEMA), 1.0)

    def test_broken_schema_score(self):
        self.assertEqual(rewards.schema_score("<answer>nope</answer>", INVOICE_SCHEMA), 0.0)

    def test_field_accuracy_full(self):
        completion = "<answer>" + json.dumps(GOOD_INVOICE) + "</answer>"
        self.assertEqual(rewards.field_accuracy(completion, GOOD_INVOICE), 1.0)

    def test_field_accuracy_partial(self):
        broken = dict(GOOD_INVOICE, due_date="2026-12-24")
        completion = "<answer>" + json.dumps(broken) + "</answer>"
        self.assertAlmostEqual(rewards.field_accuracy(completion, GOOD_INVOICE), 0.8)

    def test_field_accuracy_unparseable(self):
        self.assertEqual(rewards.field_accuracy("nothing", GOOD_INVOICE), 0.0)


class TermPricingTest(unittest.TestCase):
    def test_default_price(self):
        term = rewards.RewardTerm(source="accuracy", name="exact_match")
        self.assertEqual(term.price(1.0), 1.0)
        self.assertEqual(term.price(0.0), 0.0)

    def test_weight(self):
        term = rewards.RewardTerm(source="format", name="tagged", weight=0.2)
        self.assertAlmostEqual(term.price(1.0), 0.2)

    def test_exponent(self):
        term = rewards.RewardTerm(source="schema", name="fields", weight=1.0, exponent=2.0)
        self.assertAlmostEqual(term.price(0.5), 0.25)

    def test_score_is_clamped(self):
        term = rewards.RewardTerm(source="accuracy", name="exact_match")
        self.assertEqual(term.price(2.0), 1.0)
        self.assertEqual(term.price(-1.0), 0.0)

    def test_composite(self):
        terms = [
            rewards.RewardTerm(source="accuracy", name="exact_match", weight=1.0),
            rewards.RewardTerm(source="format", name="tagged", weight=0.2),
        ]
        self.assertAlmostEqual(
            rewards.composite_score(terms, {"exact_match": 1.0, "tagged": 1.0}), 1.2
        )
        self.assertAlmostEqual(
            rewards.composite_score(terms, {"exact_match": 1.0, "tagged": 0.0}), 1.0
        )

    def test_missing_score_raises(self):
        terms = [rewards.RewardTerm(source="accuracy", name="exact_match")]
        with self.assertRaises(KeyError):
            rewards.composite_score(terms, {})


class GroupStatisticsTest(unittest.TestCase):
    def test_advantages_centered(self):
        advantages = rewards.group_advantages([0.0, 1.0, 1.0, 0.0])
        self.assertAlmostEqual(sum(advantages), 0.0, places=6)
        self.assertGreater(max(advantages), 0.9)

    def test_degenerate_group_is_flat(self):
        for rewards_list in ([0.0, 0.0, 0.0], [1.0, 1.0, 1.0]):
            advantages = rewards.group_advantages(rewards_list)
            self.assertTrue(all(abs(value) < 1e-6 for value in advantages))

    def test_no_division_by_zero(self):
        advantages = rewards.group_advantages([2.0])
        self.assertTrue(math.isfinite(advantages[0]))

    def test_none_mode_is_identity(self):
        self.assertEqual(rewards.group_advantages([0.2, 0.9], mode="none"), [0.2, 0.9])

    def test_unknown_mode(self):
        with self.assertRaises(ValueError):
            rewards.group_advantages([1.0], mode="median")

    def test_degenerate_fraction(self):
        self.assertEqual(
            rewards.degenerate_group_fraction([[0, 0], [0, 1], [1, 1], [0.5, 0.2]]), 0.5
        )
        self.assertEqual(rewards.degenerate_group_fraction([]), 0.0)

    def test_summary(self):
        summary = rewards.ScoreSummary.from_scores([0.0, 1.0, 1.0, 0.0])
        self.assertEqual(summary.n, 4)
        self.assertAlmostEqual(summary.mean, 0.5)
        self.assertAlmostEqual(summary.pass_rate, 0.5)
        self.assertAlmostEqual(summary.std, 0.5)


if __name__ == "__main__":
    unittest.main()
