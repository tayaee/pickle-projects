"""Build the GRPO training datasets this project trains on, or check them.

Two task families, each verifiable without a judge model:

``arithmetic``
    Short word problems with a numeric answer. The prompt asks for the final number in
    ``\\boxed{}``, so Halo's ``accuracy`` term scores it directly (this is the family the
    Qwen3 template trains on).

``structured``
    A messy invoice message that has to become one canonical JSON object, with a date
    to reformat and a total that must add up. The answer is checked with
    :mod:`rewards`' schema validator locally and, on Halo, with a ``judge`` term (the
    ``structured`` config) because Halo's ``accuracy`` term only reads ``\\boxed{}``
    numbers.

Every row writes only ``prompt`` and ``answer``: the two columns Halo's online GRPO
loader needs. Task metadata (the JSON schema, counts, hashes) goes to sibling files so
it never becomes a stray dataset column.

Writes, per family, under ``--out``::

    data/<family>/train.jsonl
    data/<family>/test.jsonl
    data/<family>/schema.json      (structured only)
    data/<family>/manifest.json

Usage::

    python3 src/build_dataset.py --family all
    python3 src/build_dataset.py --family arithmetic --train-samples 200 --seed 11
    python3 src/build_dataset.py --check
    python3 src/build_dataset.py --list

Standard library only.
"""

from __future__ import annotations

import argparse
import calendar
import hashlib
import json
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))

import rewards  # noqa: E402  (same directory, imported after sys.path fix)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = PROJECT_ROOT / "data"

BOXED_INSTRUCTION = (
    "Solve the problem step by step. Put the final answer in \\boxed{} and nothing else "
    "inside the braces."
)
JSON_INSTRUCTION = (
    "Reply with one JSON object inside <answer></answer> and nothing after it. Keys and "
    "value types must match the instructions; do not add extra keys."
)


# --------------------------------------------------------------------------------------
# Task family: arithmetic
# --------------------------------------------------------------------------------------

def _money(value: float) -> str:
    return f"{value:,.2f}"


def _arith_discount(rng: random.Random) -> tuple[str, str]:
    item = rng.choice(["backpack", "desk lamp", "coffee grinder", "office chair", "tent", "kettle"])
    price = round(rng.uniform(20, 400), 2)
    percent = rng.choice([5, 10, 12.5, 15, 20, 25])
    answer = round(price * (1 - percent / 100), 2)
    prompt = (
        f"A {item} costs ${_money(price)} before tax. The store takes {percent}% off during a sale. "
        f"What does the {item} cost after the discount, in dollars?"
    )
    return prompt, f"{answer:.2f}"


def _arith_unit_price(rng: random.Random) -> tuple[str, str]:
    count = rng.choice([3, 4, 5, 6, 8, 12])
    unit = round(rng.uniform(1.5, 40), 2)
    total = round(unit * count, 2)
    answer = round(total / count, 2)
    prompt = (
        f"A pack of {count} identical notebooks costs ${_money(total)} in total. "
        f"What is the price of a single notebook, in dollars?"
    )
    return prompt, f"{answer:.2f}"


def _arith_distance(rng: random.Random) -> tuple[str, str]:
    speed = rng.choice([45, 52, 60, 68, 72, 80, 95, 110])
    hours = rng.choice([1.5, 2, 2.5, 3, 3.5, 4])
    answer = speed * hours
    prompt = (
        f"A bus drives at a steady {speed} km/h for {hours:g} hours without stopping. "
        f"How many kilometres does it cover?"
    )
    text = f"{answer:.0f}" if float(answer).is_integer() else f"{answer:.1f}"
    return prompt, text


def _arith_tank(rng: random.Random) -> tuple[str, str]:
    capacity = rng.choice([120, 180, 240, 300, 450, 600])
    percent = rng.choice([12.5, 25, 37.5, 40, 62.5, 75])
    answer = round(capacity * percent / 100, 1)
    prompt = (
        f"A water tank holds {capacity} litres when full. It is currently {percent:g}% full. "
        f"How many litres of water are in the tank?"
    )
    return prompt, f"{answer:.1f}"


def _arith_mean(rng: random.Random) -> tuple[str, str]:
    scores = [rng.randint(55, 100) for _ in range(3)]
    answer = round(sum(scores) / 3, 2)
    prompt = (
        f"Three exam scores were {scores[0]}, {scores[1]} and {scores[2]}. "
        f"What is their mean, in points?"
    )
    return prompt, f"{answer:.2f}"


ARITHMETIC_TEMPLATES: tuple[tuple[str, Callable[[random.Random], tuple[str, str]]], ...] = (
    ("discount", _arith_discount),
    ("unit_price", _arith_unit_price),
    ("distance", _arith_distance),
    ("tank", _arith_tank),
    ("mean", _arith_mean),
)


def build_arithmetic_rows(count: int, seed: int) -> list[dict[str, str]]:
    rng = random.Random(seed)
    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    guard = 0
    while len(rows) < count:
        guard += 1
        if guard > count * 200:
            raise RuntimeError("could not generate enough distinct arithmetic prompts")
        name, template = ARITHMETIC_TEMPLATES[len(rows) % len(ARITHMETIC_TEMPLATES)]
        body, answer = template(rng)
        if body in seen:
            continue
        seen.add(body)
        prompt = f"{body}\n\n{BOXED_INSTRUCTION}"
        rows.append(
            {
                "id": f"arith-{len(rows):05d}",
                "task": name,
                "prompt": prompt,
                "answer": answer,
            }
        )
    return rows


# --------------------------------------------------------------------------------------
# Task family: structured (invoice to JSON)
# --------------------------------------------------------------------------------------

INVOICE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["vendor", "invoice_id", "amount_usd", "due_date", "line_items"],
    "properties": {
        "vendor": {"type": "string", "minLength": 2},
        "invoice_id": {"type": "string", "pattern": r"^INV-\d{4}$"},
        "amount_usd": {"type": "number", "minimum": 0},
        "due_date": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"},
        "line_items": {
            "type": "array",
            "minItems": 1,
            "maxItems": 4,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["sku", "qty", "unit_price_usd"],
                "properties": {
                    "sku": {"type": "string", "pattern": r"^[A-Z]{3}-\d{3}$"},
                    "qty": {"type": "integer", "minimum": 1, "maximum": 99},
                    "unit_price_usd": {"type": "number", "minimum": 0},
                },
            },
        },
    },
}

VENDORS = ("Northwind Supply", "Cobalt Tools", "Harbor Lighting", "Ridgeway Paper", "Lumen Parts")
SKU_PREFIXES = ("ABC", "QRS", "TLM", "HBR", "ZED", "KIT")
MONTH_NAMES = tuple(calendar.month_name[month] for month in range(1, 13))

_DATE_BASE = date(2026, 11, 1)


def _ordinal(day: int) -> str:
    if 11 <= day % 100 <= 13:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
    return f"{day}{suffix}"


def _pretty_date(value: date) -> str:
    return f"{MONTH_NAMES[value.month - 1]} {_ordinal(value.day)}, {value.year}"


def build_invoice_record(rng: random.Random) -> tuple[str, dict[str, Any]]:
    vendor = rng.choice(VENDORS)
    invoice_id = f"INV-{rng.randint(1000, 9999)}"
    issued = _DATE_BASE + timedelta(days=rng.randint(0, 60))
    due = issued + timedelta(days=rng.choice([15, 30, 45]))
    item_count = rng.randint(1, 4)
    used_skus: set[str] = set()
    line_items: list[dict[str, Any]] = []
    for _ in range(item_count):
        while True:
            sku = f"{rng.choice(SKU_PREFIXES)}-{rng.randint(100, 999)}"
            if sku not in used_skus:
                used_skus.add(sku)
                break
        qty = rng.randint(1, 24)
        unit_price = round(rng.uniform(1.25, 180.0), 2)
        line_items.append({"sku": sku, "qty": qty, "unit_price_usd": unit_price})
    amount = round(sum(item["qty"] * item["unit_price_usd"] for item in line_items), 2)
    record = {
        "vendor": vendor,
        "invoice_id": invoice_id,
        "amount_usd": amount,
        "due_date": due.isoformat(),
        "line_items": line_items,
    }

    # The message is deliberately messier than the JSON: fields out of order, a date as
    # words, per-line prices, and a total that has to be recomputed to be trusted.
    lines = [
        f"From: billing@{vendor.split()[0].lower()}-supply.example",
        f"Subject: Invoice {invoice_id} from {vendor}",
        "",
        f"Hi, thanks for the order. Invoice {invoice_id} for {vendor} was issued on {_pretty_date(issued)}.",
        f"Payment is due on {_pretty_date(due)}.",
        "",
        "Lines:",
    ]
    for item in line_items:
        lines.append(
            f"- {item['sku']}: {item['qty']} units at ${_money(item['unit_price_usd'])} each"
        )
    lines += [
        "",
        f"Total on our side says ${_money(amount)} USD, but please check the per-line prices.",
        "Billed to: accounts payable, Vienna office.",
        "",
        JSON_INSTRUCTION,
        'Required keys: vendor (string), invoice_id (string like INV-1234), amount_usd (number),',
        'due_date (string YYYY-MM-DD), line_items (array of {sku, qty, unit_price_usd}).',
    ]
    return "\n".join(lines), record


def build_structured_rows(count: int, seed: int) -> list[dict[str, str]]:
    rng = random.Random(seed)
    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    guard = 0
    while len(rows) < count:
        guard += 1
        if guard > count * 200:
            raise RuntimeError("could not generate enough distinct invoice prompts")
        prompt, record = build_invoice_record(rng)
        if prompt in seen:
            continue
        seen.add(prompt)
        rows.append(
            {
                "id": f"invoice-{len(rows):05d}",
                "task": "invoice",
                "prompt": prompt,
                "answer": json.dumps(record, sort_keys=True, separators=(",", ":")),
            }
        )
    return rows


# --------------------------------------------------------------------------------------
# Writing, validation and manifests
# --------------------------------------------------------------------------------------

BUILDERS: dict[str, Callable[[int, int], list[dict[str, str]]]] = {
    "arithmetic": build_arithmetic_rows,
    "structured": build_structured_rows,
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            text = line.strip()
            if not text:
                continue
            try:
                rows.append(json.loads(text))
            except json.JSONDecodeError as error:
                raise ValueError(f"{path}:{number}: not JSON ({error.msg})") from error
    return rows


def validate_rows(rows: Sequence[dict[str, Any]], family: str, label: str) -> list[str]:
    """Check one split. Returns human-readable problems; an empty list means clean."""
    problems: list[str] = []
    if not rows:
        problems.append(f"{label}: no rows")
        return problems
    seen_ids: set[str] = set()
    seen_prompts: set[str] = set()
    for index, row in enumerate(rows):
        where = f"{label}[{index}]"
        if not isinstance(row.get("prompt"), str) or not row["prompt"].strip():
            problems.append(f"{where}: prompt is missing or empty")
        if not isinstance(row.get("answer"), str) or not row["answer"].strip():
            problems.append(f"{where}: answer is missing or empty")
            continue
        if "id" in row:
            if row["id"] in seen_ids:
                problems.append(f"{where}: duplicate id {row['id']!r}")
            seen_ids.add(row["id"])
        prompt = row.get("prompt", "")
        if prompt in seen_prompts:
            problems.append(f"{where}: duplicate prompt")
        seen_prompts.add(prompt)

        if family == "arithmetic":
            if rewards.as_number(row["answer"]) is None:
                problems.append(f"{where}: answer is not a number: {row['answer']!r}")
            if "\\boxed{}" not in prompt:
                problems.append(f"{where}: prompt does not ask for a boxed answer")
        elif family == "structured":
            try:
                parsed = json.loads(row["answer"])
            except json.JSONDecodeError:
                problems.append(f"{where}: answer is not JSON")
                continue
            errors = rewards.validate_json(parsed, INVOICE_SCHEMA)
            for error in errors:
                problems.append(f"{where}: answer fails schema: {error}")
            if not errors and "line_items" in parsed:
                expected = round(
                    sum(item["qty"] * item["unit_price_usd"] for item in parsed["line_items"]), 2
                )
                if not math.isclose(parsed["amount_usd"], expected, abs_tol=0.005):
                    problems.append(
                        f"{where}: amount_usd {parsed['amount_usd']} != sum of lines {expected}"
                    )
    return problems


def check_family(out_root: Path, family: str) -> list[str]:
    """Validate an already-built family on disk, including train/test overlap."""
    directory = out_root / family
    problems: list[str] = []
    manifest_path = directory / "manifest.json"
    if not manifest_path.exists():
        return [f"{family}: no manifest at {manifest_path}"]
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        return [f"{family}: manifest is not JSON ({error.msg})"]

    splits: dict[str, list[dict[str, Any]]] = {}
    for split in ("train", "test"):
        path = directory / f"{split}.jsonl"
        if not path.exists():
            problems.append(f"{family}: missing {path.name}")
            continue
        rows = read_jsonl(path)
        splits[split] = rows
        problems.extend(validate_rows(rows, family, f"{family}/{split}.jsonl"))
        recorded = manifest.get("splits", {}).get(split, {})
        if recorded.get("rows") != len(rows):
            problems.append(
                f"{family}/{split}: manifest says {recorded.get('rows')} rows, file has {len(rows)}"
            )
        if recorded.get("sha256") and recorded["sha256"] != _sha256(path):
            problems.append(f"{family}/{split}: sha256 in manifest does not match the file")

    if len(splits) == 2:
        train_prompts = {row.get("prompt") for row in splits["train"]}
        overlap = [row.get("prompt") for row in splits["test"] if row.get("prompt") in train_prompts]
        if overlap:
            problems.append(
                f"{family}: {len(overlap)} prompt(s) appear in both train and test "
                f"(first: {overlap[0][:60]!r})"
            )
        train_ids = {row.get("id") for row in splits["train"]}
        shared_ids = [row.get("id") for row in splits["test"] if row.get("id") in train_ids]
        if shared_ids:
            problems.append(f"{family}: {len(shared_ids)} id(s) appear in both splits")

    if family == "structured":
        schema_path = directory / "schema.json"
        if not schema_path.exists():
            problems.append(f"{family}: missing schema.json")
        else:
            on_disk = json.loads(schema_path.read_text(encoding="utf-8"))
            if on_disk != INVOICE_SCHEMA:
                problems.append(f"{family}: schema.json differs from the schema in this script")
    return problems


def build_family(family: str, out_root: Path, train_samples: int, test_samples: int, seed: int) -> dict[str, Any]:
    builder = BUILDERS[family]
    # The test split draws from a different seed stream so it is not a subset of train
    # by construction; the overlap check below still proves it.
    train_rows = builder(train_samples, seed)
    test_rows = builder(test_samples, seed + 1)

    # Drop any prompt that leaked between the two draws, then top the split back up.
    train_prompts = {row["prompt"] for row in train_rows}
    test_rows = [row for row in test_rows if row["prompt"] not in train_prompts]
    while len(test_rows) < test_samples:
        extra = builder(test_samples, seed + 2 + len(test_rows))
        for row in extra:
            if row["prompt"] in train_prompts or any(row["prompt"] == kept["prompt"] for kept in test_rows):
                continue
            test_rows.append(row)
            if len(test_rows) >= test_samples:
                break

    for index, row in enumerate(test_rows):
        row["id"] = f"{family[:4]}-t{index:05d}"

    problems = validate_rows(train_rows, family, f"{family}/train")
    problems += validate_rows(test_rows, family, f"{family}/test")

    directory = out_root / family
    directory.mkdir(parents=True, exist_ok=True)
    write_jsonl(directory / "train.jsonl", train_rows)
    write_jsonl(directory / "test.jsonl", test_rows)
    if family == "structured":
        (directory / "schema.json").write_text(
            json.dumps(INVOICE_SCHEMA, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    manifest = {
        "family": family,
        "seed": seed,
        "rows_checked_with": "rewards.py",
        "instruction": BOXED_INSTRUCTION if family == "arithmetic" else JSON_INSTRUCTION,
        "splits": {
            "train": {
                "rows": len(train_rows),
                "file": f"./data/{family}/train.jsonl",
                "sha256": _sha256(directory / "train.jsonl"),
            },
            "test": {
                "rows": len(test_rows),
                "file": f"./data/{family}/test.jsonl",
                "sha256": _sha256(directory / "test.jsonl"),
            },
        },
        "validation": {
            "problems": problems,
            "ok": not problems,
        },
        "halo_dataset": f"./data/{family}/train.jsonl",
    }
    (directory / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build or check the GRPO datasets.")
    parser.add_argument(
        "--family",
        default="all",
        choices=["all", *BUILDERS],
        help="which task family to build (default: all)",
    )
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="output root (default: ./data)")
    parser.add_argument("--train-samples", type=int, default=120, help="train rows per family")
    parser.add_argument("--test-samples", type=int, default=30, help="test rows per family")
    parser.add_argument("--seed", type=int, default=7, help="generation seed")
    parser.add_argument("--check", action="store_true", help="validate what is on disk, write nothing")
    parser.add_argument("--list", action="store_true", help="print the task families and exit")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args(argv)

    if args.list:
        for name in BUILDERS:
            print(name)
        return 0

    out_root = Path(args.out).resolve()
    families = list(BUILDERS) if args.family == "all" else [args.family]

    if args.check:
        problems: list[str] = []
        for family in families:
            problems.extend(check_family(out_root, family))
        if args.json:
            print(json.dumps({"ok": not problems, "problems": problems}, indent=2))
        else:
            if problems:
                print(f"CHECK FAILED ({len(problems)} problem(s))")
                for problem in problems:
                    print(f"  - {problem}")
            else:
                print(f"CHECK OK ({', '.join(families)}) under {out_root}")
        return 0 if not problems else 1

    manifests = []
    failed = False
    for family in families:
        manifest = build_family(family, out_root, args.train_samples, args.test_samples, args.seed)
        manifests.append(manifest)
        problems = manifest["validation"]["problems"]
        if problems:
            failed = True
        if not args.json:
            print(
                f"{family}: train {manifest['splits']['train']['rows']} rows, "
                f"test {manifest['splits']['test']['rows']} rows -> {out_root / family}"
            )
            for problem in problems[:5]:
                print(f"  ! {problem}")
            if len(problems) > 5:
                print(f"  ! ... and {len(problems) - 5} more")
    if args.json:
        print(json.dumps({"manifests": manifests}, indent=2))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
