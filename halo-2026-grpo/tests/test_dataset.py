"""Tests for the dataset builder: schema, determinism, leakage and the checker."""

from __future__ import annotations

import json
import random
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import build_dataset  # noqa: E402
import rewards  # noqa: E402


class BuilderTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def build(self, family: str, train: int = 12, test: int = 4, seed: int = 3) -> dict:
        return build_dataset.build_family(family, self.root, train, test, seed)

    def test_arithmetic_rows_have_required_columns(self):
        manifest = self.build("arithmetic")
        self.assertTrue(manifest["validation"]["ok"], manifest["validation"]["problems"])
        rows = build_dataset.read_jsonl(self.root / "arithmetic" / "train.jsonl")
        self.assertEqual(len(rows), 12)
        for row in rows:
            self.assertEqual(set(row), {"id", "task", "prompt", "answer"})
            self.assertIsNotNone(rewards.as_number(row["answer"]))
            self.assertIn("\\boxed{}", row["prompt"])

    def test_arithmetic_answers_are_boxed_correctly(self):
        self.build("arithmetic", train=6, test=2)
        for split in ("train", "test"):
            for row in build_dataset.read_jsonl(self.root / "arithmetic" / f"{split}.jsonl"):
                completion = f"<think>x</think><answer>\\boxed{{{row['answer']}}}</answer>"
                self.assertEqual(rewards.exact_match_score(completion, row["answer"]), 1.0)

    def test_structured_answers_validate_against_the_schema(self):
        manifest = self.build("structured")
        self.assertTrue(manifest["validation"]["ok"], manifest["validation"]["problems"])
        schema = json.loads((self.root / "structured" / "schema.json").read_text())
        for split in ("train", "test"):
            for row in build_dataset.read_jsonl(self.root / "structured" / f"{split}.jsonl"):
                parsed = json.loads(row["answer"])
                self.assertEqual(rewards.validate_json(parsed, schema), [])
                expected = round(
                    sum(item["qty"] * item["unit_price_usd"] for item in parsed["line_items"]), 2
                )
                self.assertAlmostEqual(parsed["amount_usd"], expected, places=2)

    def test_structured_prompt_asks_for_json_answer_tag(self):
        self.build("structured", train=4, test=2)
        row = build_dataset.read_jsonl(self.root / "structured" / "train.jsonl")[0]
        self.assertIn("<answer>", row["prompt"])
        self.assertIn("due_date", row["prompt"])

    def test_split_has_no_overlap(self):
        self.build("arithmetic", train=20, test=6)
        train = build_dataset.read_jsonl(self.root / "arithmetic" / "train.jsonl")
        test = build_dataset.read_jsonl(self.root / "arithmetic" / "test.jsonl")
        self.assertEqual({row["prompt"] for row in train} & {row["prompt"] for row in test}, set())
        self.assertEqual({row["id"] for row in train} & {row["id"] for row in test}, set())

    def test_build_is_deterministic(self):
        first = Path(tempfile.mkdtemp())
        second = Path(tempfile.mkdtemp())
        try:
            build_dataset.build_family("arithmetic", first, 10, 3, 5)
            build_dataset.build_family("arithmetic", second, 10, 3, 5)
            for name in ("train.jsonl", "test.jsonl"):
                self.assertEqual(
                    (first / "arithmetic" / name).read_bytes(),
                    (second / "arithmetic" / name).read_bytes(),
                )
        finally:
            shutil.rmtree(first, ignore_errors=True)
            shutil.rmtree(second, ignore_errors=True)

    def test_different_seed_gives_different_rows(self):
        self.build("arithmetic", train=10, test=2, seed=1)
        first = build_dataset.read_jsonl(self.root / "arithmetic" / "train.jsonl")
        self.build("arithmetic", train=10, test=2, seed=2)
        second = build_dataset.read_jsonl(self.root / "arithmetic" / "train.jsonl")
        self.assertNotEqual([row["prompt"] for row in first], [row["prompt"] for row in second])

    def test_manifest_records_hashes(self):
        manifest = self.build("arithmetic")
        train_path = self.root / "arithmetic" / "train.jsonl"
        self.assertEqual(manifest["splits"]["train"]["sha256"], build_dataset._sha256(train_path))
        self.assertEqual(manifest["halo_dataset"], "./data/arithmetic/train.jsonl")

    def test_check_passes_on_a_clean_build(self):
        self.build("arithmetic")
        self.build("structured")
        self.assertEqual(build_dataset.check_family(self.root, "arithmetic"), [])
        self.assertEqual(build_dataset.check_family(self.root, "structured"), [])

    def test_check_catches_a_bad_row(self):
        self.build("arithmetic")
        path = self.root / "arithmetic" / "train.jsonl"
        rows = build_dataset.read_jsonl(path)
        rows.append({"id": "broken", "task": "x", "prompt": rows[0]["prompt"], "answer": "twelve"})
        build_dataset.write_jsonl(path, rows)
        problems = build_dataset.check_family(self.root, "arithmetic")
        joined = "\n".join(problems)
        self.assertIn("duplicate prompt", joined)
        self.assertIn("not a number", joined)
        self.assertIn("manifest says", joined)

    def test_check_catches_train_test_leakage(self):
        self.build("arithmetic")
        train_path = self.root / "arithmetic" / "train.jsonl"
        test_path = self.root / "arithmetic" / "test.jsonl"
        train = build_dataset.read_jsonl(train_path)
        test = build_dataset.read_jsonl(test_path)
        test.append(dict(train[0], id="leaked"))
        build_dataset.write_jsonl(test_path, test)
        problems = build_dataset.check_family(self.root, "arithmetic")
        self.assertTrue(
            any("appear in both train and test" in problem for problem in problems), problems
        )

    def test_missing_family_is_reported(self):
        problems = build_dataset.check_family(self.root, "structured")
        self.assertTrue(problems)
        self.assertIn("no manifest", problems[0])


class GeneratorHelpersTest(unittest.TestCase):
    def test_arithmetic_templates_are_distinct(self):
        prompts = set()
        for _name, template in build_dataset.ARITHMETIC_TEMPLATES:
            prompt, answer = template(random.Random(0))
            self.assertTrue(prompt)
            self.assertIsNotNone(rewards.as_number(answer))
            prompts.add(prompt)
        self.assertEqual(len(prompts), len(build_dataset.ARITHMETIC_TEMPLATES))

    def test_invoice_total_adds_up(self):
        prompt, record = build_dataset.build_invoice_record(random.Random(11))
        self.assertIn("Invoice", prompt)
        expected = round(
            sum(item["qty"] * item["unit_price_usd"] for item in record["line_items"]), 2
        )
        self.assertAlmostEqual(record["amount_usd"], expected, places=2)
        self.assertEqual(rewards.validate_json(record, build_dataset.INVOICE_SCHEMA), [])


if __name__ == "__main__":
    unittest.main()
