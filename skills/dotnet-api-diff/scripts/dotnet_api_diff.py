"""Compare two canonical public .NET API exports without loading an assembly."""

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

CONTEXT = ("assembly", "target", "profile")


@dataclass(frozen=True)
class Surface:
    """An exact signature set plus the context needed to compare it."""

    context: dict[str, str]
    signatures: frozenset[str]


def unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Fail on shadowed fields rather than comparing the last occurrence."""
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate JSON key")
    return fields


def text(value: object, key: str) -> str:
    """Reject empty, padded and multiline labels without rewriting signatures."""
    if (
        not isinstance(value, str)
        or not value
        or not value.isprintable()
        or value != value.strip()
    ):
        raise ValueError(f"{key} must be a nonempty, unpadded printable string")
    return value


def read_surface(path: Path) -> Surface:
    """Load the export envelope; the producer owns canonicalization and visibility."""
    try:
        if not path.is_file():
            raise ValueError("expected a regular file")
        doc = json.loads(
            path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys
        )
        if not isinstance(doc, dict) or set(doc) != {*CONTEXT, "signatures"}:
            raise ValueError("expected assembly, target, profile and signatures")
        context = {key: text(doc[key], key) for key in CONTEXT}
        rows = doc["signatures"]
        if not isinstance(rows, list):
            raise TypeError("signatures must be a list")
        signatures = frozenset(
            text(row, f"signatures[{i}]") for i, row in enumerate(rows)
        )
        if len(rows) != len(signatures):
            raise ValueError("duplicate signature")
        return Surface(context, signatures)
    except (OSError, TypeError, ValueError, RecursionError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def compare(before: Surface, after: Surface) -> dict[str, object]:
    """Compare contracts in the old-to-new direction without guessing renames."""
    for key in CONTEXT:
        if before.context[key] != after.context[key]:
            raise ValueError(f"incomparable {key}: expected {before.context[key]!r}")
    old, new = before.signatures, after.signatures
    return {
        **before.context,
        "removed": sorted(old - new),
        "added": sorted(new - old),
        "unchanged_count": len(old & new),
    }


def main() -> None:
    """Return JSON for comparable inputs; reserve exit 2 for invalid comparisons."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    try:
        old, new = read_surface(args.before), read_surface(args.after)
    except ValueError as exc:
        parser.error(str(exc))
    try:
        report = compare(old, new)
    except ValueError as exc:
        parser.error(f"{args.after}: {exc}")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
