"""Local dry run for the GRPO setup: check the reward stack, then score completions.

Three modes, none of which needs a GPU, Docker or Halo:

``probes`` (default)
    Feed each dataset's own gold answers, and a handful of deliberately broken
    completions, through :mod:`rewards`. A reward that cannot tell them apart produces
    an all-equal GRPO group, which trains nothing, so this runs before any GPU is
    booked. Exits non-zero on any mismatch.

``score --predictions file.jsonl``
    Score saved completions against the dataset's gold answers. Each row is
    ``{"id": ..., "completion": ...}``; several rows may share an ``id`` (one GRPO
    group), and group statistics are reported when they do.

``summary``
    Print each built family's manifest: row counts, hashes, recorded validation.

Usage::

    python3 src/eval_local.py
    python3 src/eval_local.py --mode score --predictions runtime/completions.jsonl
    python3 src/eval_local.py --mode summary --json

Standard library only.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))

import rewards  # noqa: E402
from build_dataset import INVOICE_SCHEMA, read_jsonl  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA = PROJECT_ROOT / "data"
FAMILIES = ("arithmetic", "structured")


def load_family(data_root: Path, family: str, split: str = "train") -> list[dict[str, Any]]:
    path = data_root / family / f"{split}.jsonl"
    if not path.exists():
        return []
    return read_jsonl(path)


def _check(name: str, expected: float, actual: float, kind: str = "eq") -> dict[str, Any]:
    if kind == "gt":
        ok = actual > expected
    elif kind == "lt":
        ok = actual < expected
    else:
        ok = abs(actual - expected) <= 1e-9
    return {"case": name, "expected": expected, "actual": round(actual, 4), "ok": ok, "kind": kind}


def probe_arithmetic(rows: Sequence[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    for row in list(rows)[:limit]:
        answer = row["answer"]
        number = rewards.as_number(answer) or 0.0
        wrong = f"{number + 1:g}"
        good = f"<think>Work the arithmetic through.</think>\n<answer>\\boxed{{{answer}}}</answer>"
        cases = [
            ("gold_answer", 1.0, rewards.exact_match_score(good, answer), "eq"),
            ("wrong_number", 0.0, rewards.exact_match_score(f"\\boxed{{{wrong}}}", answer), "eq"),
            ("no_boxed", 0.0, rewards.exact_match_score("It is about that much.", answer), "eq"),
            ("empty_boxed", 0.0, rewards.exact_match_score("\\boxed{}", answer), "eq"),
            (
                "gold_format_ok",
                1.0,
                rewards.format_score(good),
                "eq",
            ),
            (
                "format_missing_think",
                0.0,
                rewards.format_score(f"<answer>\\boxed{{{answer}}}</answer>"),
                "eq",
            ),
            (
                "trailing_prose_still_ok",
                1.0,
                rewards.exact_match_score(
                    f"Reasoning here.\n\\boxed{{{answer}}} which is the requested value.", answer
                ),
                "eq",
            ),
        ]
        for case, expected, actual, kind in cases:
            result = _check(f"{row['id']}/{case}", expected, actual, kind)
            checks.append(result)
    return checks


def probe_structured(rows: Sequence[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    for row in list(rows)[:limit]:
        gold = json.loads(row["answer"])
        canonical = json.dumps(gold, sort_keys=True, separators=(",", ":"))
        missing_vendor = {key: value for key, value in gold.items() if key != "vendor"}
        bad_date = dict(gold)
        bad_date["due_date"] = "30/11/2026"

        cases = [
            (
                "gold_schema_ok",
                1.0,
                rewards.schema_score(f"<answer>{canonical}</answer>", INVOICE_SCHEMA),
            ),
            (
                "gold_fenced_ok",
                1.0,
                rewards.schema_score(f"```json\n{canonical}\n```", INVOICE_SCHEMA),
            ),
            (
                "missing_required_key",
                0.0,
                rewards.schema_score(
                    f"<answer>{json.dumps(missing_vendor, sort_keys=True)}</answer>", INVOICE_SCHEMA
                ),
            ),
            (
                "bad_date_format",
                0.0,
                rewards.schema_score(
                    f"<answer>{json.dumps(bad_date, sort_keys=True)}</answer>", INVOICE_SCHEMA
                ),
            ),
            ("broken_json", 0.0, rewards.schema_score("<answer>{\"vendor\": </answer>", INVOICE_SCHEMA)),
            ("no_json_at_all", 0.0, rewards.schema_score("Invoice received, thanks.", INVOICE_SCHEMA)),
            (
                "gold_field_accuracy",
                1.0,
                rewards.field_accuracy(f"<answer>{canonical}</answer>", gold),
            ),
            (
                "partial_field_accuracy",
                0.8,
                rewards.field_accuracy(
                    f"<answer>{json.dumps(bad_date, sort_keys=True)}</answer>", gold
                ),
            ),
        ]
        for case, expected, actual in cases:
            checks.append(_check(f"{row['id']}/{case}", expected, actual))
    return checks


def run_probes(data_root: Path, limit: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    used: dict[str, int] = {}
    for family in FAMILIES:
        rows = load_family(data_root, family)
        if not rows:
            checks.append(
                {
                    "case": f"{family}/dataset_present",
                    "expected": 1.0,
                    "actual": 0.0,
                    "ok": False,
                    "kind": "eq",
                }
            )
            continue
        used[family] = min(limit, len(rows))
        if family == "arithmetic":
            checks.extend(probe_arithmetic(rows, limit))
        else:
            checks.extend(probe_structured(rows, limit))

    # The composite pricing has to reproduce a hand-computed sum.
    terms = [
        rewards.RewardTerm(source="accuracy", name="exact_match", weight=1.0),
        rewards.RewardTerm(source="format", name="tagged", weight=0.2, exponent=1.0),
    ]
    checks.append(
        _check(
            "composite_weighting",
            1.2,
            rewards.composite_score(terms, {"exact_match": 1.0, "tagged": 1.0}),
        )
    )
    # A uniformly failed group must stay at advantage zero, not divide by zero.
    flat = rewards.group_advantages([0.0, 0.0, 0.0, 0.0])
    checks.append(_check("degenerate_group_flat", 0.0, max(abs(value) for value in flat)))
    mixed = rewards.group_advantages([0.0, 1.0, 0.0, 1.0])
    checks.append(_check("group_advantage_positive", 0.99, max(mixed), "gt"))
    checks.append(_check("group_advantage_negative", -0.99, min(mixed), "lt"))
    checks.append(
        _check("degenerate_group_fraction", 0.5, rewards.degenerate_group_fraction([[0, 0], [0, 1]]))
    )

    summary = {
        "checks": len(checks),
        "passed": sum(1 for check in checks if check["ok"]),
        "failed": sum(1 for check in checks if not check["ok"]),
        "rows_used": used,
    }
    return checks, summary


def score_predictions(
    data_root: Path, predictions_path: Path
) -> dict[str, Any]:
    predictions = read_jsonl(predictions_path)
    gold: dict[str, tuple[str, str]] = {}
    for family in FAMILIES:
        for split in ("train", "test"):
            for row in load_family(data_root, family, split):
                gold[row["id"]] = (family, row["answer"])

    grouped: dict[str, list[float]] = {}
    per_term: dict[str, list[float]] = {"accuracy": [], "schema": [], "field": []}
    unknown = 0
    for row in predictions:
        identifier = row.get("id")
        completion = row.get("completion", "")
        if identifier not in gold:
            unknown += 1
            continue
        family, answer = gold[identifier]
        if family == "arithmetic":
            accuracy = rewards.exact_match_score(completion, answer)
            score = accuracy
            per_term["accuracy"].append(accuracy)
        else:
            record = json.loads(answer)
            schema = rewards.schema_score(completion, INVOICE_SCHEMA)
            field = rewards.field_accuracy(completion, record)
            score = schema
            per_term["schema"].append(schema)
            per_term["field"].append(field)
        grouped.setdefault(identifier, []).append(score)

    groups = list(grouped.values())
    multi = [group for group in groups if len(group) > 1]
    report = {
        "predictions": len(predictions),
        "scored": sum(len(group) for group in groups),
        "unknown_ids": unknown,
        "terms": {
            name: rewards.ScoreSummary.from_scores(values).as_dict()
            for name, values in per_term.items()
            if values
        },
        "groups": {
            "count": len(groups),
            "multi_completion": len(multi),
            "single_completion": len(groups) - len(multi),
            "size_mean": round(sum(len(group) for group in groups) / len(groups), 2) if groups else 0.0,
            # Only groups with two or more completions can be called flat or spread: a
            # lone completion has no relative signal by construction.
            "degenerate_fraction": round(rewards.degenerate_group_fraction(multi), 4),
        },
        "all_scores": rewards.ScoreSummary.from_scores(
            [value for group in groups for value in group]
        ).as_dict(),
    }
    return report


def summarize(data_root: Path) -> dict[str, Any]:
    summary: dict[str, Any] = {"data_root": str(data_root), "families": {}}
    for family in FAMILIES:
        path = data_root / family / "manifest.json"
        if not path.exists():
            summary["families"][family] = {"present": False}
            continue
        manifest = json.loads(path.read_text(encoding="utf-8"))
        summary["families"][family] = {
            "present": True,
            "train_rows": manifest.get("splits", {}).get("train", {}).get("rows"),
            "test_rows": manifest.get("splits", {}).get("test", {}).get("rows"),
            "halo_dataset": manifest.get("halo_dataset"),
            "validation_ok": manifest.get("validation", {}).get("ok"),
        }
    return summary


def _print_checks(checks: Sequence[dict[str, Any]]) -> None:
    width = max((len(check["case"]) for check in checks), default=10)
    print(f"{'case'.ljust(width)}  {'expect':>7}  {'actual':>7}  result")
    print(f"{'-' * width}  {'-' * 7}  {'-' * 7}  ------")
    for check in checks:
        mark = "PASS" if check["ok"] else "FAIL"
        print(
            f"{check['case'].ljust(width)}  {check['expected']:>7.2f}  "
            f"{check['actual']:>7.2f}  {mark}"
        )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Local dry run for the GRPO reward stack.")
    parser.add_argument("--mode", default="probes", choices=["probes", "score", "summary"])
    parser.add_argument("--data", default=str(DEFAULT_DATA), help="dataset root (default: ./data)")
    parser.add_argument("--predictions", help="completions JSONL for --mode score")
    parser.add_argument("--limit", type=int, default=3, help="rows per family used by probes")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    parser.add_argument("--report", help="also write the JSON report to this path")
    args = parser.parse_args(argv)

    data_root = Path(args.data).resolve()
    exit_code = 0

    if args.mode == "probes":
        checks, summary = run_probes(data_root, args.limit)
        payload = {"mode": "probes", "summary": summary, "checks": checks}
        if not args.json:
            _print_checks(checks)
            print()
            print(
                f"{summary['passed']}/{summary['checks']} checks passed "
                f"across families {summary['rows_used']}"
            )
        exit_code = 0 if summary["failed"] == 0 else 1

    elif args.mode == "score":
        if not args.predictions:
            parser.error("--mode score needs --predictions")
        payload = {"mode": "score", **score_predictions(data_root, Path(args.predictions).resolve())}
        if not args.json:
            print(json.dumps(payload, indent=2))
        if payload["scored"] == 0:
            exit_code = 1

    else:
        payload = {"mode": "summary", **summarize(data_root)}
        if not args.json:
            for family, info in payload["families"].items():
                if not info["present"]:
                    print(f"{family}: not built")
                else:
                    print(
                        f"{family}: train {info['train_rows']} / test {info['test_rows']} rows, "
                        f"validation_ok={info['validation_ok']}, dataset={info['halo_dataset']}"
                    )
        for family, info in payload["families"].items():
            if not info["present"]:
                exit_code = 1

    if args.json:
        print(json.dumps(payload, indent=2, default=str))
    if args.report:
        report_path = Path(args.report).resolve()
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
