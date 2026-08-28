"""Shared helpers for the agent golden-output tests.

Extracted so the per-agent suites do not each carry their own copy of the
canonicalizer and the golden read/write/compare logic.
"""

import json
import math
import os

import pytest

# NaN is not equal to itself, so a raw comparison of two NaN-bearing outputs
# would fail even when the implementations agree. Canonicalizing to a sentinel
# keeps NaN visible in the golden file and makes it compare correctly.
NAN_SENTINEL = "__NaN__"
INF_SENTINEL = "__Infinity__"
NEG_INF_SENTINEL = "__-Infinity__"


def canonical(value):
    """Convert agent output into plain, comparable, JSON-safe Python.

    Handles the numpy scalar types pandas hands back, and replaces non-finite
    floats with sentinels so equality is well-defined.
    """
    if isinstance(value, dict):
        return {str(k): canonical(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [canonical(v) for v in value]
    if isinstance(value, bool):
        return value
    # numpy bool_/int64/float64 and pandas scalars all expose .item()
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        try:
            value = value.item()
        except (ValueError, AttributeError):
            return str(value)
    if isinstance(value, float):
        if math.isnan(value):
            return NAN_SENTINEL
        if value == math.inf:
            return INF_SENTINEL
        if value == -math.inf:
            return NEG_INF_SENTINEL
        return value
    if isinstance(value, (int, str, type(None))):
        return value
    return str(value)


def read_golden(golden_dir, name):
    path = golden_dir / f"{name}.json"
    if not path.exists():
        pytest.fail(
            f"No golden file at {path}. If this is a new fixture, generate it with "
            f"UPDATE_GOLDEN=1 and review the diff before committing."
        )
    return json.loads(path.read_text(encoding="utf-8"))


def write_golden(golden_dir, name, data):
    golden_dir.mkdir(parents=True, exist_ok=True)
    path = golden_dir / f"{name}.json"
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def structural_diff(actual, expected, limit=8):
    """Readable list of the first differences, rather than two dumped blobs."""
    diffs = []

    def walk(path, a, b):
        if len(diffs) >= limit:
            return
        if isinstance(a, dict) and isinstance(b, dict):
            for key in sorted(set(a) | set(b)):
                if key not in a:
                    diffs.append(f"{path}.{key}: missing in actual")
                elif key not in b:
                    diffs.append(f"{path}.{key}: unexpected in actual")
                else:
                    walk(f"{path}.{key}", a[key], b[key])
        elif isinstance(a, list) and isinstance(b, list):
            if len(a) != len(b):
                diffs.append(f"{path}: length {len(a)} != golden {len(b)}")
            for i, (x, y) in enumerate(zip(a, b)):
                walk(f"{path}[{i}]", x, y)
        elif a != b:
            diffs.append(f"{path}: {a!r} != golden {b!r}")

    walk("", actual, expected)
    return diffs


def assert_matches_golden(golden_dir, name, actual):
    """Compare against the committed golden.

    Rewrites the golden only when UPDATE_GOLDEN=1 is set explicitly; a missing
    or mismatched golden fails the run rather than being silently refreshed.
    """
    if os.environ.get("UPDATE_GOLDEN") == "1":
        write_golden(golden_dir, name, actual)
        pytest.skip(f"UPDATE_GOLDEN=1: rewrote golden for {name}")

    expected = read_golden(golden_dir, name)
    if actual == expected:
        return

    pytest.fail(
        f"Output for {name} diverged from the golden file:\n  "
        + "\n  ".join(structural_diff(actual, expected))
        + "\n\nIf this change is intended, regenerate with UPDATE_GOLDEN=1 and "
        "review the diff. Do not edit the golden by hand to make the test pass."
    )
