"""Compare two JSON saves and optionally flag changes seen without the action."""

import argparse
import json
import math
from collections.abc import Iterator
from itertools import zip_longest
from pathlib import Path

MISSING = object()
Change = dict[str, object]


def unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject duplicate keys rather than silently discarding a value."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def finite_number(token: str) -> float:
    """Reject both nonstandard constants and exponents that overflow a float."""
    value = float(token)
    if not math.isfinite(value):
        raise ValueError(f"non-finite JSON number {token!r}")
    return value


def load(path: Path) -> object:
    """Read one UTF-8 export and identify it in any diagnostic."""
    try:
        return json.loads(
            path.read_text(encoding="utf-8-sig"),
            object_pairs_hook=unique_keys,
            parse_constant=finite_number,
            parse_float=finite_number,
        )
    except (OSError, ValueError, RecursionError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def changes(old: object, new: object, path: str = "") -> Iterator[tuple[str, Change]]:
    """Yield JSON Pointer deltas; keep inserted or removed subtrees together."""
    if isinstance(old, dict) and isinstance(new, dict):
        for key in sorted(old.keys() | new.keys()):
            token = key.replace("~", "~0").replace("/", "~1")
            yield from changes(
                old.get(key, MISSING), new.get(key, MISSING), f"{path}/{token}"
            )
    elif isinstance(old, list) and isinstance(new, list):
        for i, (a, b) in enumerate(zip_longest(old, new, fillvalue=MISSING)):
            yield from changes(a, b, f"{path}/{i}")
    elif old != new or isinstance(old, bool) != isinstance(new, bool):
        delta: Change = {}
        if old is not MISSING:
            delta["before"] = old
        if new is not MISSING:
            delta["after"] = new
        yield path, delta


def prefixes(path: str) -> Iterator[str]:
    """Include the pointer itself and all ancestors up to the document root."""
    yield path
    while path:
        path = path.rpartition("/")[0]
        yield path


def compare(
    before: object, after: object, control: object = MISSING
) -> dict[str, object]:
    """Separate action deltas from those overlapping a control delta."""
    used = control is not MISSING
    background = dict(changes(before, control)) if used else {}
    roots = {prefix for key in background for prefix in prefixes(key)}
    candidates: dict[str, Change] = {}
    ambiguous: dict[str, Change] = {}
    for path, delta in changes(before, after):
        if path in roots or any(p in background for p in prefixes(path)):
            ambiguous[path] = delta
        else:
            candidates[path] = delta
    return {
        "control_used": used,
        "candidates": candidates,
        "ambiguous": ambiguous,
        "control_changes": background,
    }


def main() -> None:
    """Print one complete JSON report or exit 2 with an input diagnostic."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--control", type=Path, help="idle save from the same baseline")
    args = parser.parse_args()
    try:
        control = load(args.control) if args.control else MISSING
        report = compare(load(args.before), load(args.after), control)
        print(json.dumps(report, allow_nan=False, indent=2))
    except (ValueError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
