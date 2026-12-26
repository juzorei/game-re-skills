"""Compare two canonical public .NET API exports without loading an assembly."""

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path

CONTEXT = ("assembly", "target", "profile")
IDENTIFIER = r"[A-Za-z_][A-Za-z_0-9]*"
QUALIFIED = rf"{IDENTIFIER}(?:\.{IDENTIFIER})+"
SHIPPED_ROW = re.compile(
    rf"{QUALIFIED}|(?:static |abstract |virtual |override )?{QUALIFIED}(?:\(.*\))? -> \S.*"
)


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


def parse_shipped(contents: str) -> Surface:
    """Recognize a narrow PublicAPI.Shipped.txt shape, not the C# type grammar."""
    signatures: set[str] = set()
    nullable = "unspecified"
    for number, line in enumerate(contents.split("\n"), 1):
        if not line:
            continue
        if line == "#nullable enable" and not signatures and nullable == "unspecified":
            nullable = "enable"
            continue
        text(line, f"line {number}")
        if not SHIPPED_ROW.fullmatch(line):
            raise ValueError(f"line {number}: unsupported PublicAPI.Shipped.txt row")
        if line in signatures:
            raise ValueError(f"line {number}: duplicate signature")
        signatures.add(line)
    if not signatures:
        raise ValueError("no shipped declarations")
    return Surface({"format": "publicapi", "nullable": nullable}, frozenset(signatures))


def read_surface(path: Path, *, publicapi: bool = False) -> Surface:
    """Load the export; the producer owns canonicalization and visibility."""
    try:
        if not path.is_file():
            raise ValueError("expected a regular file")
        contents = path.read_text(encoding="utf-8-sig")
        if publicapi:
            return parse_shipped(contents)
        doc = json.loads(contents, object_pairs_hook=unique_keys)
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
    for key in before.context:
        if before.context[key] != after.context.get(key):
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
    parser.add_argument("--format", choices=("json", "publicapi"), default="json",
                        help="both inputs: JSON or PublicAPI.Shipped.txt snapshots")
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    publicapi = args.format == "publicapi"
    try:
        old = read_surface(args.before, publicapi=publicapi)
        new = read_surface(args.after, publicapi=publicapi)
    except ValueError as exc:
        parser.error(str(exc))
    try:
        report = compare(old, new)
    except ValueError as exc:
        parser.error(f"{args.after}: {exc}")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
