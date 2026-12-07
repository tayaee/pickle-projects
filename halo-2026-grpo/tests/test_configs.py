"""Tests for the training configs and the submission scaffold.

These check shape, not correctness of the training: a key Halo does not declare makes a
run fail at launch, so the cheapest place to catch a typo is here.
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "configs"

try:
    import yaml
except ImportError:  # pragma: no cover - PyYAML is optional for the local checks
    yaml = None

REQUIRED_KEYS = {
    "model_name_or_path",
    "dataset",
    "rewards",
    "num_generations",
    "learning_rate",
    "max_completion_length",
    "output_dir",
    "use_vllm",
    "vllm_mode",
}

REWARD_SOURCES = {"accuracy", "format", "judge", "reward_model", "whitecircle", "environment"}


def load_config(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def config_paths() -> list[Path]:
    return sorted(CONFIG_DIR.glob("*.yaml"))


@unittest.skipIf(yaml is None, "PyYAML is not installed")
class ConfigShapeTest(unittest.TestCase):
    def test_found_configs(self):
        self.assertGreaterEqual(len(config_paths()), 3)

    def test_required_keys_and_types(self):
        for path in config_paths():
            with self.subTest(config=path.name):
                config = load_config(path)
                self.assertIsInstance(config, dict)
                missing = REQUIRED_KEYS - set(config)
                self.assertFalse(missing, f"{path.name} is missing {sorted(missing)}")

                self.assertIsInstance(config["model_name_or_path"], str)
                self.assertIsInstance(config["learning_rate"], (int, float))
                self.assertIsInstance(config["num_generations"], int)
                self.assertGreaterEqual(config["num_generations"], 2)
                self.assertEqual(config["num_generations"] % 2, 0)
                self.assertIsInstance(config["max_completion_length"], int)
                self.assertGreater(config["max_completion_length"], 0)
                self.assertIsInstance(config["output_dir"], str)
                self.assertTrue(config["output_dir"])
                self.assertIs(config["use_vllm"], True)
                self.assertEqual(config["vllm_mode"], "server")

    def test_dataset_is_a_local_path(self):
        for path in config_paths():
            with self.subTest(config=path.name):
                dataset = load_config(path)["dataset"]
                # A bare "data/x" is read as a Hub repo id; the ./ prefix keeps it local.
                self.assertTrue(
                    dataset.startswith("./data/"), f"{path.name}: dataset {dataset!r} is not local"
                )
                self.assertTrue(dataset.endswith(".jsonl"), f"{path.name}: dataset must name a jsonl file")

    def test_reward_terms(self):
        for path in config_paths():
            with self.subTest(config=path.name):
                rewards = load_config(path)["rewards"]
                self.assertIsInstance(rewards, list)
                self.assertTrue(rewards)
                names = []
                for term in rewards:
                    self.assertIn(term["source"], REWARD_SOURCES)
                    if term["source"] in {"judge", "reward_model"}:
                        self.assertIn("name", term)
                        names.append(term["name"])
                    if term["source"] == "format" and "pattern" in term:
                        re.compile(term["pattern"])
                self.assertEqual(len(names), len(set(names)), "duplicate reward term names")

    def test_judge_requirements_are_named_and_unique(self):
        path = CONFIG_DIR / "grpo_qwen3_4b_structured_judge.yaml"
        config = load_config(path)
        judge = [term for term in config["rewards"] if term["source"] == "judge"]
        self.assertEqual(len(judge), 1)
        requirements = judge[0]["requirements"]
        self.assertGreaterEqual(len(requirements), 2)
        names = [requirement["name"] for requirement in requirements]
        self.assertEqual(len(names), len(set(names)))
        for requirement in requirements:
            self.assertTrue(requirement["description"].strip())

    def test_experiment_names_are_distinct(self):
        outputs = [load_config(path)["output_dir"] for path in config_paths()]
        self.assertEqual(len(outputs), len(set(outputs)))

    def test_models_are_halo_supported_families(self):
        allowed = ("Qwen/", "google/gemma-4", "unsloth/gpt-oss", "mistralai/", "meta-models/", "nvidia/")
        for path in config_paths():
            with self.subTest(config=path.name):
                model = load_config(path)["model_name_or_path"]
                self.assertTrue(model.startswith(allowed), f"{path.name}: unexpected model {model!r}")


@unittest.skipIf(yaml is None, "PyYAML is not installed")
class SubmissionScaffoldTest(unittest.TestCase):
    def setUp(self):
        self.manifest = load_config(ROOT / "competition" / "submission.yaml")

    def test_top_level_keys(self):
        expected = {
            "schema",
            "track",
            "partner_tracks",
            "title",
            "description",
            "base_commit",
            "run",
            "result",
            "optimization",
            "finetune",
            "partner",
            "final_review",
            "trajectories",
            "builds_on",
            "writeup",
            "artifacts",
            "agents",
            "notes",
            "limitations",
            "extra",
        }
        self.assertEqual(set(self.manifest), expected)

    def test_schema_and_unfilled_scaffold(self):
        self.assertEqual(self.manifest["schema"], 1)
        self.assertIsInstance(self.manifest["track"], str)
        self.assertEqual(self.manifest["track"], "")
        self.assertEqual(self.manifest["base_commit"], "")
        self.assertEqual(self.manifest["partner_tracks"], [])
        self.assertIs(self.manifest["final_review"], False)

    def test_run_section_types(self):
        run = self.manifest["run"]
        self.assertEqual(set(run), {"command", "config", "gpus", "hardware", "minutes"})
        self.assertIsInstance(run["gpus"], int)
        self.assertTrue(1 <= run["gpus"] <= 8)
        self.assertIsNone(run["minutes"])

    def test_result_section_types(self):
        result = self.manifest["result"]
        self.assertEqual(
            set(result),
            {"metric", "unit", "baseline", "value", "repeats", "seed", "conditions", "points"},
        )
        self.assertIsNone(result["baseline"])
        self.assertIsNone(result["value"])
        self.assertIsNone(result["repeats"])
        self.assertEqual(result["points"], [])

    def test_finetune_section_types(self):
        finetune = self.manifest["finetune"]
        self.assertEqual(
            set(finetune),
            {
                "checkpoint",
                "recipe",
                "command",
                "dataset",
                "dataset_code",
                "generated_with",
                "eval_command",
                "eval_data",
                "post",
            },
        )
        self.assertEqual(finetune["generated_with"], [])
        for value in finetune.values():
            self.assertIsInstance(value, (str, list))

    def test_extra_values_are_strings(self):
        extra = self.manifest["extra"]
        self.assertIsInstance(extra, dict)
        for key, value in extra.items():
            self.assertIsInstance(key, str)
            self.assertIsInstance(value, str)


if __name__ == "__main__":
    unittest.main()
