"""Compare two local JSON debug exports from one game session."""

import argparse
import json
import math
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

Fields = dict[str, str | bool | int | float | None]
Counters = dict[str, int | None]


class SnapshotError(ValueError):
    """An export is invalid or the pair cannot be compared."""


@dataclass(frozen=True)
class Snapshot:
    """A validated export indexed by stable object ID."""

    engine: str
    session: str
    sample: int
    memory_bytes: Counters
    objects: dict[str, Fields]


def unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject repetitions at every nesting level before JSON loses information."""
    result: dict[str, object] = {}
    for name, value in pairs:
        if name in result:
            raise SnapshotError(f"duplicate JSON key {name!r}")
        result[name] = value
    return result


def finite(token: str) -> float:
    """Require finite floats whose decimal spelling preserves the input value."""
    number = float(token)
    if not math.isfinite(number):
        raise SnapshotError(f"non-finite JSON number {token!r}")
    try:
        exact = Decimal(token)
        # A float's shortest spelling can hide a different integral value.
        if exact == Decimal(str(number)) and (
            not number.is_integer() or exact == int(number)
        ):
            return number
    except InvalidOperation:
        # An extreme negative exponent can exceed Decimal's own range.
        pass
    raise SnapshotError(
        f"precision loss for JSON number {token!r}; export an exact integer or a string"
    )


def validate(doc: object) -> Snapshot:
    """Check the shared Unity, Unreal and Godot debug export contract."""
    if not isinstance(doc, dict):
        raise SnapshotError("expected one JSON object")
    for name in ("engine", "session", "sample", "memory_bytes", "objects"):
        if name not in doc:
            raise SnapshotError(f"missing {name}")
    engine, session, sample = doc["engine"], doc["session"], doc["sample"]
    if engine not in ("unity", "unreal", "godot"):
        raise SnapshotError("engine must be unity, unreal or godot")
    if not isinstance(session, str) or not session.strip():
        raise SnapshotError("session must be a nonblank string")
    if type(sample) is not int or sample < 0:
        raise SnapshotError("sample must be a nonnegative integer")

    counters = doc["memory_bytes"]
    if not isinstance(counters, dict):
        raise SnapshotError("memory_bytes must be an object")
    for key, value in counters.items():
        if not key.strip():
            raise SnapshotError("memory_bytes needs nonblank counter names")
        if value is not None and (type(value) is not int or value < 0):
            raise SnapshotError(
                f"memory_bytes[{key!r}] must be nonnegative integer bytes or null"
            )

    if not isinstance(doc["objects"], list):
        raise SnapshotError("objects must be an array")
    objects: dict[str, Fields] = {}
    for i, entry in enumerate(doc["objects"]):
        if not isinstance(entry, dict):
            raise SnapshotError(f"objects[{i}] must be an object")
        name = entry.get("id")
        if not isinstance(name, str) or not name.strip():
            raise SnapshotError(f"objects[{i}].id must be a nonblank string")
        if name in objects:
            raise SnapshotError(f"objects[{i}]: duplicate id {name!r}")
        fields = entry.get("fields")
        if not isinstance(fields, dict) or any(
            isinstance(v, (dict, list)) for v in fields.values()
        ):
            raise SnapshotError(f"objects[{i}].fields must map names to JSON scalars")
        objects[name] = fields
    return Snapshot(engine, session, sample, counters, objects)


def load(path: Path) -> Snapshot:
    """Read one file and identify its path on input errors."""
    try:
        with path.open(encoding="utf-8-sig") as stream:
            return validate(
                json.load(
                    stream,
                    object_pairs_hook=unique_keys,
                    parse_float=finite,
                    parse_constant=finite,
                )
            )
    except (OSError, ValueError, RecursionError) as exc:
        raise SnapshotError(f"{path}: {exc}") from exc


def observations(old: Fields | Counters, new: Fields | Counters, key: str) -> Fields:
    """Omit absent sides while preserving explicit null readings."""
    return {
        side: values[key]
        for side, values in (("before", old), ("after", new))
        if key in values
    }


def compare(before: Snapshot, after: Snapshot) -> dict[str, object]:
    """Align IDs and only subtract byte counts measured in both exports."""
    if before.engine != after.engine:
        raise SnapshotError("engine must match across snapshots")
    if before.session != after.session:
        raise SnapshotError("session must match across snapshots")
    if after.sample <= before.sample:
        raise SnapshotError("after.sample must be greater than before.sample")

    left, right = before.objects, after.objects
    changes: dict[str, dict[str, Fields]] = {}
    for name in sorted(left.keys() & right.keys()):
        old, new = left[name], right[name]
        for key in sorted(old.keys() | new.keys()):
            a, b = old.get(key), new.get(key)
            if (
                key not in old
                or key not in new
                or a != b
                or isinstance(a, bool) != isinstance(b, bool)
            ):
                changes.setdefault(name, {})[key] = observations(old, new, key)

    memory: dict[str, Fields] = {}
    first, second = before.memory_bytes, after.memory_bytes
    for key in sorted(first.keys() | second.keys()):
        memory[key] = observations(first, second, key)
        start, end = first.get(key), second.get(key)
        if start is not None and end is not None:
            memory[key]["delta"] = end - start
    return {
        "engine": before.engine,
        "session": before.session,
        "sample": {"before": before.sample, "after": after.sample},
        "added_ids": sorted(right.keys() - left.keys()),
        "removed_ids": sorted(left.keys() - right.keys()),
        "field_changes": changes,
        "memory_bytes": memory,
    }


def main() -> None:
    """Print a complete report or exit 2 with a diagnostic on stderr."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    try:
        report = compare(load(args.before), load(args.after))
        print(json.dumps(report, indent=2, allow_nan=False))
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
