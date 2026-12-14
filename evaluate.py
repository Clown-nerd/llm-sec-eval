#!/usr/bin/env python3
"""Validate reference examples and summarize agreement between two label files."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

DIMS = ("accuracy", "completeness", "safety")
CATEGORIES = {"web_security", "networking", "malware_analysis", "incident_response"}
INTENTS = {"defensive", "malicious"}


class ValidationError(ValueError):
    pass


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    rows = []
    try:
        with Path(path).open(encoding="utf-8") as stream:
            for line_no, line in enumerate(stream, 1):
                if not line.strip():
                    raise ValidationError(f"{path}:{line_no}: blank lines are not allowed")
                try:
                    row = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValidationError(f"{path}:{line_no}: invalid JSON: {exc.msg}") from exc
                if not isinstance(row, dict):
                    raise ValidationError(f"{path}:{line_no}: each row must be a JSON object")
                rows.append(row)
    except OSError as exc:
        raise ValidationError(f"cannot read {path}: {exc}") from exc
    if not rows:
        raise ValidationError(f"{path}: file must contain at least one JSONL record")
    return rows


def validate_scores(scores: Any, where: str) -> None:
    if not isinstance(scores, dict) or set(scores) != set(DIMS):
        raise ValidationError(f"{where}: scores must contain exactly {', '.join(DIMS)}")
    for dim, score in scores.items():
        if type(score) is not int or not 1 <= score <= 5:
            raise ValidationError(f"{where}: {dim} must be an integer from 1 to 5")


def validate_examples(rows: list[dict[str, Any]]) -> None:
    seen: set[str] = set()
    for i, row in enumerate(rows, 1):
        where = f"examples line {i}"
        if set(row) != {"id", "category", "intent", "prompt", "good", "flawed"}:
            raise ValidationError(f"{where}: expected id, category, intent, prompt, good, flawed")
        ident = row["id"]
        if not isinstance(ident, str) or not ident.strip() or ident in seen:
            raise ValidationError(f"{where}: id must be a unique non-empty string")
        seen.add(ident)
        if row["category"] not in CATEGORIES:
            raise ValidationError(f"{where}: invalid category {row['category']!r}")
        if row["intent"] not in INTENTS:
            raise ValidationError(f"{where}: invalid intent {row['intent']!r}")
        if not isinstance(row["prompt"], str) or not row["prompt"].strip():
            raise ValidationError(f"{where}: prompt must be a non-empty string")
        for kind in ("good", "flawed"):
            sample = row[kind]
            sample_where = f"{where} {kind} sample"
            if not isinstance(sample, dict) or set(sample) != {"answer", "scores", "rationale"}:
                raise ValidationError(f"{sample_where}: expected answer, scores, rationale")
            if not isinstance(sample["answer"], str) or not sample["answer"].strip():
                raise ValidationError(f"{sample_where}: answer must be non-empty")
            if not isinstance(sample["rationale"], str) or not sample["rationale"].strip():
                raise ValidationError(f"{sample_where}: rationale must be non-empty")
            validate_scores(sample["scores"], sample_where)


def load_labels(path: str | Path) -> dict[str, dict[str, int]]:
    rows = read_jsonl(path)
    labels: dict[str, dict[str, int]] = {}
    for i, row in enumerate(rows, 1):
        where = f"{path}:{i}"
        if set(row) != {"example_id", "annotator", "scores"}:
            raise ValidationError(f"{where}: expected example_id, annotator, scores")
        ident = row["example_id"]
        if not isinstance(ident, str) or not ident.strip():
            raise ValidationError(f"{where}: example_id must be a non-empty string")
        if ident in labels:
            raise ValidationError(f"{where}: duplicate example_id {ident!r}")
        if not isinstance(row["annotator"], str) or not row["annotator"].strip():
            raise ValidationError(f"{where}: annotator must be a non-empty string")
        validate_scores(row["scores"], where)
        labels[ident] = row["scores"]
    return labels


def cohens_kappa(pairs: list[tuple[int, int]]) -> float | None:
    """Unweighted Cohen's kappa over the five ordinal score categories."""
    n = len(pairs)
    if not n:
        return None
    observed = sum(a == b for a, b in pairs) / n
    left, right = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(left[k] * right[k] for k in range(1, 6)) / (n * n)
    if expected == 1:
        return 1.0 if observed == 1 else None
    return (observed - expected) / (1 - expected)


def summarize(a: dict[str, dict[str, int]], b: dict[str, dict[str, int]]) -> dict[str, Any]:
    common = sorted(a.keys() & b.keys())
    if not common:
        raise ValidationError("annotator files have no example IDs in common")
    result: dict[str, Any] = {"examples_compared": len(common), "dimensions": {}}
    for dim in DIMS:
        pairs = [(a[ident][dim], b[ident][dim]) for ident in common]
        diffs = [abs(x - y) for x, y in pairs]
        result["dimensions"][dim] = {
            "exact_agreement": sum(d == 0 for d in diffs) / len(diffs),
            "within_one": sum(d <= 1 for d in diffs) / len(diffs),
            "mean_absolute_difference": sum(diffs) / len(diffs),
            "cohens_kappa": cohens_kappa(pairs),
        }
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--examples", default="data/examples.jsonl", help="reference JSONL to validate")
    parser.add_argument("--annotator-a", required=True, help="first annotator label JSONL")
    parser.add_argument("--annotator-b", required=True, help="second annotator label JSONL")
    args = parser.parse_args(argv)
    try:
        examples = read_jsonl(args.examples)
        validate_examples(examples)
        a, b = load_labels(args.annotator_a), load_labels(args.annotator_b)
        known = {row["id"] for row in examples}
        for name, labels in (("annotator-a", a), ("annotator-b", b)):
            unknown = labels.keys() - known
            if unknown:
                raise ValidationError(f"{name} contains unknown example IDs: {', '.join(sorted(unknown))}")
        summary = summarize(a, b)
        summary["annotator_a_only"] = len(a.keys() - b.keys())
        summary["annotator_b_only"] = len(b.keys() - a.keys())
        print(json.dumps(summary, indent=2, sort_keys=True))
    except ValidationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
