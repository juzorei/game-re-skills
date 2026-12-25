"""Audit a one-to-one inventory migration using local JSON exports and a key map."""

import argparse
import json
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

MAX_BYTES = 1 << 20
MAX_NUMBER = (1 << 63) - 1
T = TypeVar("T")
Issue = dict[str, object]


@dataclass(frozen=True)
class Item:
    """A normalized, independently identifiable inventory stack."""

    kind: str
    quantity: int


@dataclass(frozen=True)
class Save:
    """Projected save data; slot names are stable across the migration."""

    profile: str
    version: int
    items: dict[str, Item]
    slots: dict[str, str | None]

    def totals(self) -> Counter[str]:
        """Aggregate exact units by kind, independently of the ID map."""
        totals: Counter[str] = Counter()
        for item in self.items.values():
            totals[item.kind] += item.quantity
        return totals


@dataclass(frozen=True)
class Mapping:
    """Owner-provided expected identity changes, not inferred correspondences."""

    profile: str
    from_version: int
    to_version: int
    keys: dict[str, str]


def unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Refuse shadowed object members at every level, including the key map."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON member")
        result[key] = value
    return result


def reject_constant(token: str) -> None:
    """Disallow non-JSON numeric constants accepted by the standard decoder."""
    raise ValueError(f"invalid JSON constant {token}")


def read(path: Path, parse: Callable[[object], T]) -> T:
    """Read a bounded local document and include its name in all diagnostics."""
    try:
        if not path.is_file():
            raise ValueError("expected a local JSON file")
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError(f"input exceeds {MAX_BYTES} bytes")
        data = json.loads(
            raw.decode("utf-8-sig"),
            object_pairs_hook=unique_object,
            parse_constant=reject_constant,
        )
        return parse(data)
    except (ValueError, TypeError, OSError, RecursionError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def fields(value: object, *names: str) -> dict[str, object]:
    """Require a complete projection, refusing to ignore unrecognized fields."""
    if not isinstance(value, dict) or value.keys() != set(names):
        raise ValueError(f"expected object with fields {', '.join(names)}")
    return value


def label(value: object, field: str) -> str:
    """Keep exact string identities, including significant leading zeros."""
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= 128
        or not value.isprintable()
        or value.strip() != value
    ):
        raise ValueError(
            f"expected a nonblank printable {field} string of at most 128 characters"
        )
    return value


def number(value: object, field: str) -> int:
    """Keep JSON integer tokens distinct from booleans and fractional numbers."""
    if type(value) is not int or not 0 <= value <= MAX_NUMBER:
        raise ValueError(f"expected nonnegative 63-bit integer {field}")
    return value


def parse_save(data: object) -> Save:
    """Validate item identities and slot types before inspecting relationships."""
    doc = fields(data, "profile", "version", "items", "slots")
    rows, links = doc["items"], doc["slots"]
    if not isinstance(rows, list):
        raise TypeError("items must be an array")
    if not isinstance(links, dict):
        raise TypeError("slots must be an object")
    items: dict[str, Item] = {}
    for row in rows:
        entry = fields(row, "id", "kind", "quantity")
        key = label(entry["id"], "item id")
        if key in items:
            raise ValueError(f"duplicate item id {key!r}")
        items[key] = Item(
            label(entry["kind"], "kind"), number(entry["quantity"], "quantity")
        )
    slots = {
        label(name, "slot name"): None if ref is None else label(ref, "slot reference")
        for name, ref in links.items()
    }
    return Save(
        label(doc["profile"], "profile"),
        number(doc["version"], "version"),
        items,
        slots,
    )


def parse_mapping(data: object) -> Mapping:
    """Check injectivity before comparing the map with either export."""
    doc = fields(data, "profile", "from_version", "to_version", "keys")
    pairs = doc["keys"]
    if not isinstance(pairs, dict):
        raise TypeError("keys must be an object")
    keys = {
        label(old, "keys source"): label(new, "keys target")
        for old, new in pairs.items()
    }
    if len(set(keys.values())) != len(keys):
        raise ValueError("keys must describe a one-to-one mapping")
    return Mapping(
        label(doc["profile"], "profile"),
        number(doc["from_version"], "from_version"),
        number(doc["to_version"], "to_version"),
        keys,
    )


def audit(source: Save, target: Save, mapping: Mapping) -> dict[str, object]:
    """Compare identities, references and conserved quantities, never row offsets."""
    keys = mapping.keys
    if not source.profile == mapping.profile == target.profile:
        raise ValueError("profile mismatch across exports and mapping")
    if (source.version, target.version) != (
        mapping.from_version,
        mapping.to_version,
    ) or source.version == target.version:
        raise ValueError("expected distinct versions matching the mapping direction")
    if source.items.keys() != keys.keys():
        raise ValueError("mapping keys must cover exactly the source item ids")
    for slot, ref in source.slots.items():
        if ref is not None and ref not in source.items:
            raise ValueError(f"source slot {slot!r} already has a dangling reference")

    issues: list[Issue] = []
    for old, new in sorted(keys.items()):
        item = source.items[old]
        migrated = target.items.get(new)
        if migrated is None:
            issues.append({"code": "missing_item", "source": old, "target": new})
            continue
        for field in ("kind", "quantity"):
            expected, actual = getattr(item, field), getattr(migrated, field)
            if expected != actual:
                issues.append(
                    {
                        "code": f"changed_{field}",
                        "source": old,
                        "target": new,
                        "expected": expected,
                        "actual": actual,
                    }
                )
    for new in sorted(target.items.keys() - set(keys.values())):
        issues.append({"code": "unexpected_item", "target": new})

    for slot in sorted(source.slots.keys() | target.slots.keys()):
        if slot not in target.slots:
            issues.append({"code": "missing_slot", "slot": slot})
            continue
        ref = target.slots[slot]
        if ref is not None and ref not in target.items:
            issues.append({"code": "dangling_slot", "slot": slot, "actual": ref})
        if slot not in source.slots:
            issues.append({"code": "unexpected_slot", "slot": slot})
            continue
        original = source.slots[slot]
        wanted = None if original is None else keys[original]
        if wanted != ref:
            issues.append(
                {
                    "code": "retargeted_slot",
                    "slot": slot,
                    "expected": wanted,
                    "actual": ref,
                }
            )

    before, after = source.totals(), target.totals()
    for kind in sorted(before.keys() | after.keys()):
        if before[kind] != after[kind]:
            issues.append(
                {
                    "code": "quantity_total",
                    "kind": kind,
                    "expected": before[kind],
                    "actual": after[kind],
                }
            )
    return {
        "profile": source.profile,
        "from_version": source.version,
        "to_version": target.version,
        "mapped_items": len(keys),
        "source_slots": len(source.slots),
        "status": "violations" if issues else "consistent",
        "issues": issues,
    }


def main() -> None:
    """Return findings as JSON or reject incomparable inputs with exit 2."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("mapping", type=Path)
    args = parser.parse_args()
    try:
        report = audit(
            read(args.source, parse_save),
            read(args.target, parse_save),
            read(args.mapping, parse_mapping),
        )
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
