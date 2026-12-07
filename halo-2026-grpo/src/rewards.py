"""Verifiable reward functions that mirror Halo's online GRPO graders.

Halo scores an online GRPO rollout with the terms listed under ``rewards:`` in the
training YAML (``accuracy``, ``format``, ``judge``, ``reward_model``, ``whitecircle``).
Those terms live inside the Halo image, so you cannot run them on a laptop. This
module re-implements, in plain Python, the two rule-based ones that do not need a
server, plus the schema/field checks a structured-output task needs:

* ``exact_match_score`` mirror of the ``accuracy`` term (last ``\\boxed{}`` equals
  the answer, braces matched by depth, commas and ``$`` dropped).
* ``format_score`` mirror of the ``format`` term (a regex over the completion).
* ``schema_score`` and ``field_accuracy`` for JSON-output tasks, which Halo's
  ``accuracy``/``format`` terms cannot check on their own.

Why keep a local copy at all:

1. Dataset building. Every gold answer is scored against its own reward before a GPU
   is booked, so a broken answer cannot silently train the model to be wrong.
2. Verifier sanity. ``eval_local.py`` checks that the reward passes a gold completion
   and fails perturbed ones. A reward that cannot separate those will produce a flat
   (all-equal) GRPO group and no gradient.
3. Dry runs. Scoring saved completions costs nothing and shows whether the run is
   learning before the first checkpoint is written.

The mirrors follow the rules Halo documents; they are not the judges. Halo's own
grader is the last word, so confirm the final config with the 3-step smoke run.

Pure standard library: no numpy, no torch, no server.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

# The default ``format`` pattern of Halo's online GRPO arm, verbatim, with the
# zero-width space removed so it can be used in a regex directly.
DEFAULT_FORMAT_PATTERN = r"<think>.*?</think>\s*<answer>.*?</answer>"

# A structured-output task asks for exactly one answer tag.
ANSWER_TAG_PATTERN = r"<answer>.*?</answer>"

ANSWER_TAG_RE = re.compile(r"<answer>(.*?)</answer>", re.DOTALL)
FENCED_JSON_RE = re.compile(r"```(?:json|JSON)?\s*(.*?)```", re.DOTALL)


# --------------------------------------------------------------------------------------
# Text and number helpers
# --------------------------------------------------------------------------------------

def strip_solution_marker(text: str) -> str:
    """Keep only what follows a GSM8K ``####`` marker, if one is present."""
    if "####" in text:
        return text.split("####")[-1]
    return text


def _scan_braced(text: str, start: int) -> str | None:
    """Return the text inside the brace at ``start``, matched by depth.

    String literals are skipped so a brace inside ``"..."`` does not change the depth,
    which is what makes this work for both ``\\boxed{...}`` and a JSON object.
    """
    if start >= len(text) or text[start] != "{":
        return None
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:index]
    return None


def extract_boxed(text: str) -> str | None:
    """The contents of the last ``\\boxed{...}`` in ``text``, or ``None``.

    An empty extraction returns ``None``: Halo never scores an empty answer, so a
    completion that only writes ``\\boxed{}`` counts as a miss, not as a correct
    answer to an empty reference.
    """
    found: str | None = None
    position = 0
    token = "\\boxed"
    while True:
        index = text.find(token, position)
        if index < 0:
            break
        cursor = index + len(token)
        while cursor < len(text) and text[cursor] in " \t":
            cursor += 1
        if cursor < len(text) and text[cursor] == "{":
            inner = _scan_braced(text, cursor)
            if inner is not None:
                found = inner
        position = index + len(token)
    if found is None or not found.strip():
        return None
    return found


def normalize_answer(text: str) -> str:
    """Drop a ``####`` marker, commas, ``$``, a trailing period and extra spaces."""
    value = strip_solution_marker(text).strip()
    value = value.replace(",", "").replace("$", "").strip()
    if value.endswith("."):
        value = value[:-1].strip()
    return re.sub(r"\s+", " ", value)


def as_number(text: str) -> float | None:
    """Parse a plain number, a percentage or a simple fraction; else ``None``."""
    value = normalize_answer(text)
    if not value:
        return None
    try:
        number = float(value)
        if math.isfinite(number):
            return number
        return None
    except ValueError:
        pass
    percent = re.fullmatch(r"([-+]?\d+(?:\.\d+)?)\s*%", value)
    if percent:
        return float(percent.group(1)) / 100.0
    fraction = re.fullmatch(r"([-+]?\d+(?:\.\d+)?)\s*/\s*([-+]?\d+(?:\.\d+)?)", value)
    if fraction:
        denominator = float(fraction.group(2))
        if denominator != 0:
            return float(fraction.group(1)) / denominator
    return None


def answers_equal(predicted: str, reference: str) -> bool:
    """Compare two answers the way a numeric task wants.

    Normalized string equality first, then numeric equality when both sides parse as
    numbers (so ``1e3``, ``1000`` and ``1000.0`` agree). Everything else stays a
    strict, case-sensitive string comparison: the point of a verifiable reward is that
    it is predictable, not generous.
    """
    left = normalize_answer(predicted)
    right = normalize_answer(reference)
    if left == right:
        return True
    left_number = as_number(left)
    right_number = as_number(right)
    if left_number is not None and right_number is not None:
        return math.isclose(left_number, right_number, rel_tol=1e-9, abs_tol=1e-9)
    return False


# --------------------------------------------------------------------------------------
# Rule-based reward terms
# --------------------------------------------------------------------------------------

def exact_match_score(completion: str, answer: str) -> float:
    """Mirror of Halo's ``accuracy`` term: the last ``\\boxed{}`` equals ``answer``."""
    extracted = extract_boxed(completion or "")
    if extracted is None:
        return 0.0
    return 1.0 if answers_equal(extracted, answer) else 0.0


def format_score(completion: str, pattern: str = DEFAULT_FORMAT_PATTERN) -> float:
    """Mirror of Halo's ``format`` term: does the completion match ``pattern``."""
    if not completion:
        return 0.0
    if re.search(pattern, completion, re.DOTALL | re.IGNORECASE):
        return 1.0
    return 0.0


# --------------------------------------------------------------------------------------
# JSON helpers and the schema subset
# --------------------------------------------------------------------------------------

def extract_json_object(text: str) -> tuple[Any | None, str]:
    """Pull a JSON value out of a completion.

    Tried in order: an ``<answer>`` tag, a fenced code block, then the first balanced
    brace pair in the text. Returns ``(value, reason)`` where ``value`` is ``None`` and
    ``reason`` says what failed, so the caller can log a useful message.
    """
    if not text:
        return None, "empty completion"

    candidates: list[str] = []
    for match in ANSWER_TAG_RE.finditer(text):
        candidates.append(match.group(1))
    for match in FENCED_JSON_RE.finditer(text):
        candidates.append(match.group(1))
    brace = text.find("{")
    while brace >= 0:
        inner = _scan_braced(text, brace)
        if inner is not None:
            candidates.append("{" + inner + "}")
            break
        brace = text.find("{", brace + 1)

    last_error = "no JSON object found"
    for candidate in candidates:
        stripped = candidate.strip().strip("`").strip()
        if not stripped:
            continue
        try:
            return json.loads(stripped), "ok"
        except json.JSONDecodeError as error:
            last_error = f"json error: {error.msg} at char {error.pos}"
    return None, last_error


def _is_type(value: Any, name: str) -> bool:
    if name == "object":
        return isinstance(value, dict)
    if name == "array":
        return isinstance(value, list)
    if name == "string":
        return isinstance(value, str)
    if name == "boolean":
        return isinstance(value, bool)
    if name == "null":
        return value is None
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return True


def validate_json(instance: Any, schema: Mapping[str, Any], path: str = "$") -> list[str]:
    """Validate ``instance`` against the JSON Schema subset this project uses.

    Supported keywords: ``type``, ``required``, ``properties``, ``additionalProperties``,
    ``items``, ``enum``, ``const``, ``minimum``, ``maximum``, ``minLength``,
    ``maxLength``, ``pattern``, ``minItems``, ``maxItems``, ``uniqueItems``, ``anyOf``,
    ``allOf``. Anything else is ignored rather than silently passed: see
    ``unsupported_keywords`` when you need to know what a schema asks for that this
    validator does not check.
    """
    errors: list[str] = []

    expected_type = schema.get("type")
    if expected_type is not None:
        names = expected_type if isinstance(expected_type, list) else [expected_type]
        if not any(_is_type(instance, name) for name in names):
            errors.append(f"{path}: expected {'/'.join(names)}, got {type(instance).__name__}")
            return errors

    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: must be {schema['const']!r}")

    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: must be one of {schema['enum']!r}")

    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path}: missing required key {key!r}")
        properties = schema.get("properties", {})
        for key, value in instance.items():
            if key in properties:
                errors.extend(validate_json(value, properties[key], f"{path}.{key}"))
                continue
            additional = schema.get("additionalProperties", True)
            if additional is False:
                errors.append(f"{path}: unexpected key {key!r}")
            elif isinstance(additional, Mapping):
                errors.extend(validate_json(value, additional, f"{path}.{key}"))

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: needs at least {schema['minItems']} items")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(f"{path}: allows at most {schema['maxItems']} items")
        if schema.get("uniqueItems") and len({json.dumps(item, sort_keys=True) for item in instance}) != len(instance):
            errors.append(f"{path}: items must be unique")
        items = schema.get("items")
        if isinstance(items, Mapping):
            for index, value in enumerate(instance):
                errors.extend(validate_json(value, items, f"{path}[{index}]"))

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: shorter than {schema['minLength']}")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(f"{path}: longer than {schema['maxLength']}")
        if "pattern" in schema and re.search(schema["pattern"], instance) is None:
            errors.append(f"{path}: does not match {schema['pattern']!r}")

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: below minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: above maximum {schema['maximum']}")

    if "allOf" in schema:
        for index, sub_schema in enumerate(schema["allOf"]):
            errors.extend(validate_json(instance, sub_schema, f"{path}<allOf[{index}]>"))
    if "anyOf" in schema:
        branch_errors = [validate_json(instance, sub, path) for sub in schema["anyOf"]]
        if all(branch for branch in branch_errors):
            errors.append(f"{path}: matches none of {len(branch_errors)} anyOf branches")

    return errors


SUPPORTED_SCHEMA_KEYWORDS = frozenset(
    {
        "type",
        "required",
        "properties",
        "additionalProperties",
        "items",
        "enum",
        "const",
        "minimum",
        "maximum",
        "minLength",
        "maxLength",
        "pattern",
        "minItems",
        "maxItems",
        "uniqueItems",
        "anyOf",
        "allOf",
        "description",
        "title",
    }
)


def unsupported_keywords(schema: Mapping[str, Any]) -> set[str]:
    """Schema keywords present in ``schema`` but not checked by :func:`validate_json`."""
    found: set[str] = set()
    for key, value in schema.items():
        if key not in SUPPORTED_SCHEMA_KEYWORDS:
            found.add(key)
        if key in {"properties"} and isinstance(value, Mapping):
            for sub_schema in value.values():
                if isinstance(sub_schema, Mapping):
                    found |= unsupported_keywords(sub_schema)
        elif key in {"items", "additionalProperties", "anyOf", "allOf"}:
            if isinstance(value, Mapping):
                found |= unsupported_keywords(value)
            elif isinstance(value, list):
                for sub_schema in value:
                    if isinstance(sub_schema, Mapping):
                        found |= unsupported_keywords(sub_schema)
    return found


def schema_score(completion: str, schema: Mapping[str, Any]) -> float:
    """1.0 when the completion holds a JSON value that satisfies ``schema``."""
    value, reason = extract_json_object(completion or "")
    if value is None:
        return 0.0
    return 1.0 if not validate_json(value, schema) else 0.0


def field_accuracy(completion: str, gold: Mapping[str, Any], fields: Sequence[str] | None = None) -> float:
    """Share of ``fields`` whose value matches ``gold`` exactly.

    A shaped, partial-credit signal for a structured task, usable as a ``judge``-free
    shaping term or just for local diagnostics. ``None`` means "all top-level keys".
    """
    value, _reason = extract_json_object(completion or "")
    if not isinstance(value, dict):
        return 0.0
    keys = list(fields) if fields is not None else list(gold.keys())
    if not keys:
        return 1.0
    matches = sum(1 for key in keys if value.get(key) == gold.get(key))
    return matches / len(keys)


# --------------------------------------------------------------------------------------
# Term pricing and group statistics (the GRPO part)
# --------------------------------------------------------------------------------------

@dataclass(frozen=True)
class RewardTerm:
    """One ``rewards:`` entry, priced as ``weight * score ** exponent``.

    Field names follow Halo's reward-term config so a YAML block and this class read
    the same. ``weight`` may be negative to make a penalty; ``exponent`` above 1 is
    convex credit, below 1 concave.
    """

    source: str
    name: str
    weight: float = 1.0
    exponent: float = 1.0
    pattern: str | None = None

    def price(self, score: float) -> float:
        clamped = min(1.0, max(0.0, float(score)))
        return self.weight * (clamped ** self.exponent)


def composite_score(terms: Iterable[RewardTerm], scores: Mapping[str, float]) -> float:
    """Sum the priced terms, exactly as the reward arm adds its terms together."""
    total = 0.0
    for term in terms:
        if term.name not in scores:
            raise KeyError(f"no score for reward term {term.name!r}")
        total += term.price(scores[term.name])
    return total


def group_advantages(
    rewards: Sequence[float],
    mode: str = "group",
    eps: float = 1e-4,
) -> list[float]:
    """Normalize one prompt's rewards against the group, GRPO-style.

    ``mode="group"`` is Halo's default: ``(r - mean) / (std + eps)`` over the group's
    ``num_generations`` completions. The ``eps`` keeps a uniformly failed group at
    advantage 0 instead of dividing by zero; that group then contributes no gradient.

    ``mode="batch"`` is the same formula computed over a whole batch's rewards (the
    caller passes them), which is what Halo's recipes use for a shaped reward.
    ``mode="none"`` returns the raw rewards.
    """
    if mode not in {"group", "batch", "none"}:
        raise ValueError(f"unknown scale mode: {mode!r}")
    values = [float(value) for value in rewards]
    if not values:
        return []
    if mode == "none":
        return values
    mean = math.fsum(values) / len(values)
    variance = math.fsum((value - mean) ** 2 for value in values) / len(values)
    std = math.sqrt(variance)
    return [(value - mean) / (std + eps) for value in values]


def degenerate_group_fraction(groups: Iterable[Sequence[float]]) -> float:
    """Share of groups whose rewards are all equal.

    On a binary reward an all-equal group is a group where every completion passed or
    every one failed: no relative signal, no gradient. Above roughly 0.8 the run is
    mostly burning GPU time, so fix the data or the prompt first.
    """
    total = 0
    degenerate = 0
    for group in groups:
        values = list(group)
        if not values:
            continue
        total += 1
        if max(values) - min(values) <= 1e-12:
            degenerate += 1
    if total == 0:
        return 0.0
    return degenerate / total


@dataclass
class ScoreSummary:
    """Descriptive statistics for one reward stream, for reports and dashboards."""

    n: int
    mean: float
    std: float
    minimum: float
    maximum: float
    pass_rate: float
    threshold: float = 1.0

    @classmethod
    def from_scores(cls, scores: Sequence[float], threshold: float = 1.0) -> "ScoreSummary":
        values = [float(value) for value in scores]
        if not values:
            return cls(0, 0.0, 0.0, 0.0, 0.0, 0.0, threshold)
        mean = math.fsum(values) / len(values)
        variance = math.fsum((value - mean) ** 2 for value in values) / len(values)
        passed = sum(1 for value in values if value >= threshold)
        return cls(
            n=len(values),
            mean=mean,
            std=math.sqrt(variance),
            minimum=min(values),
            maximum=max(values),
            pass_rate=passed / len(values),
            threshold=threshold,
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "n": self.n,
            "mean": round(self.mean, 4),
            "std": round(self.std, 4),
            "min": round(self.minimum, 4),
            "max": round(self.maximum, 4),
            "pass_rate": round(self.pass_rate, 4),
            "threshold": self.threshold,
        }
