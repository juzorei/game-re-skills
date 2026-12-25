"""Compare two JSON saves and optionally flag changes seen without the action."""

import argparse
import json
import math
import re
from collections.abc import Iterator
from decimal import Decimal, InvalidOperation
from itertools import zip_longest
from pathlib import Path

MISSING = object()
Change = dict[str, object]
ItemId = str | int


class MatchError(ValueError):
    """An array cannot be resolved or matched unambiguously by ID."""


def unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject duplicate keys rather than silently discarding a value."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def finite_number(token: str) -> float:
    """Require finite floats whose decimal spelling preserves the input value."""
    value = float(token)
    if not math.isfinite(value):
        raise ValueError(f"non-finite JSON number {token!r}")
    try:
        exact = Decimal(token)
        # A float's shortest spelling can hide a different integral value.
        if exact == Decimal(str(value)) and (
            not value.is_integer() or exact == int(value)
        ):
            return value
    except InvalidOperation:
        # An extreme negative exponent can exceed Decimal's own range.
        pass
    raise ValueError(
        f"precision loss for JSON number {token!r}; export an exact integer or a string"
    )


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


def index_items(
    items: list[object], key: str
) -> tuple[dict[str, object], list[ItemId]]:
    """Index by typed ID, retaining original IDs and order for the order report."""
    index: dict[str, object] = {}
    order: list[ItemId] = []
    for position, item in enumerate(items):
        if not isinstance(item, dict):
            raise MatchError(f"item {position} must be an object")
        ident = item.get(key)
        if isinstance(ident, str) and ident.strip():
            token = f"s:{ident}"
        elif type(ident) is int:
            token = f"i:{ident}"
        else:
            raise MatchError(
                f"item {position} needs a nonblank string or integer at key {key!r}"
            )
        if token in index:
            raise MatchError(f"item {position}: duplicate {key!r} value {ident!r}")
        index[token] = item
        order.append(ident)
    return index, order


def project_array(
    doc: object, tokens: list[str], key: str
) -> tuple[object, list[ItemId], list[str | int]]:
    """Index one array in memory, recording object keys vs. array indices."""
    target = doc
    parent: object = None
    route: list[str | int] = []
    token = ""
    for token in tokens:
        parent = target
        if isinstance(parent, dict) and token in parent:
            route.append(token)
            target = parent[token]
        elif (
            isinstance(parent, list)
            and re.fullmatch(r"0|[1-9][0-9]*", token)
            and (position := int(token)) < len(parent)
        ):
            route.append(position)
            target = parent[position]
        else:
            raise MatchError(f"cannot resolve token {token!r}")
    if not isinstance(target, list):
        raise MatchError("expected an array")
    index, order = index_items(target, key)
    if isinstance(parent, dict):
        parent[token] = index
    elif isinstance(parent, list):
        parent[int(token)] = index
    else:
        doc = index  # The empty pointer selects the root.
    return doc, order, route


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


def compare_by_id(paths: dict[str, Path], pointer: str, key: str) -> dict[str, object]:
    """Compare projected views; keep reorders out of path overlap detection."""
    if (pointer and not pointer.startswith("/")) or re.search(r"~(?![01])", pointer):
        raise MatchError(f"invalid JSON Pointer {pointer!r}")
    if not key.strip():
        raise MatchError("--match-by-id requires a nonblank key")

    tokens = [
        raw.replace("~1", "/").replace("~0", "~") for raw in pointer.split("/")[1:]
    ]
    expected: list[str | int] | None = None
    docs: dict[str, object] = {}
    orders: dict[str, list[ItemId]] = {}
    for side, path in paths.items():
        doc = load(path)
        try:
            docs[side], orders[side], route = project_array(doc, tokens, key)
            if expected is not None and route != expected:
                raise MatchError(
                    "array indices and object keys must match the baseline"
                )
            expected = route
        except ValueError as exc:
            raise MatchError(f"{path}: JSON Pointer {pointer!r}: {exc}") from exc

    report = compare(**docs)
    report["match_by_id"] = {"pointer": pointer, "key": key}
    order_changes: dict[str, Change] = {}
    baseline = orders.pop("before")
    for side, order in orders.items():
        # Only shared IDs have a relative order on both sides.
        shared = set(baseline).intersection(order)
        old = [ident for ident in baseline if ident in shared]
        new = [ident for ident in order if ident in shared]
        if old != new:
            order_changes[side] = {"before": old, "after": new}
    report["order_changes"] = order_changes
    return report


def main() -> None:
    """Print one complete JSON report or exit 2 with an input diagnostic."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--control", type=Path, help="idle save from the same baseline")
    parser.add_argument(
        "--match-by-id",
        nargs=2,
        metavar=("POINTER", "KEY"),
        action="append",
        help="match one array at a JSON Pointer by a unique string or integer field",
    )
    args = parser.parse_args()
    try:
        if args.match_by_id:
            if len(args.match_by_id) != 1:
                parser.error("use --match-by-id only once")
            paths = {"before": args.before, "after": args.after}
            if args.control:
                paths["control"] = args.control
            report = compare_by_id(paths, *args.match_by_id[0])
        else:
            control = load(args.control) if args.control else MISSING
            report = compare(load(args.before), load(args.after), control)
        print(json.dumps(report, allow_nan=False, indent=2))
    except (ValueError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
