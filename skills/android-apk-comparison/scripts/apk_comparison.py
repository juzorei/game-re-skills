"""Compare two normalized APK inventories, not APK files or unpacked folders."""

import argparse
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn


class InventoryError(ValueError):
    """An inventory is malformed or describes a different artifact scope."""


@dataclass(frozen=True)
class Inventory:
    """Keep package totals independent of raw contributions from leaf entries."""

    application_id: str
    variant: str
    split: str
    build: str
    raw_bytes: int
    download_bytes: int | None
    entries: dict[str, int]


def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject duplicate JSON keys before the decoder discards them."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise InventoryError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def reject_constant(token: str) -> NoReturn:
    """Refuse JavaScript extensions to JSON."""
    raise InventoryError(f"non-finite JSON number {token!r}")


def label(value: object, field: str) -> str:
    """Validate a literal label without changing identity or case."""
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise InventoryError(f"{field} must be a nonblank string without NUL")
    value.encode("utf-8")
    return value


def byte_count(value: object, field: str) -> int:
    """Do not coerce booleans, rounded sizes or units to integer bytes."""
    if type(value) is not int or not 0 <= value < 2**63:
        raise InventoryError(f"{field} must be a nonnegative 63-bit byte count")
    return value


def validate(doc: object) -> Inventory:
    """Check one complete normalized inventory with no directory summary rows."""
    fields = {
        "application_id",
        "variant",
        "split",
        "build",
        "raw_bytes",
        "download_bytes",
        "entries",
    }
    if not isinstance(doc, dict) or doc.keys() != fields:
        required = ", ".join(sorted(fields))
        raise InventoryError(f"expected exactly these fields: {required}")
    raw = byte_count(doc["raw_bytes"], "raw_bytes")
    estimate = doc["download_bytes"]
    download = None if estimate is None else byte_count(estimate, "download_bytes")
    if not isinstance(doc["entries"], list):
        raise InventoryError("entries must be an array of files")
    entries: dict[str, int] = {}
    for i, row in enumerate(doc["entries"]):
        where = f"entries[{i}]"
        if not isinstance(row, dict) or row.keys() != {"path", "raw_bytes"}:
            raise InventoryError(f"{where} needs exactly path and raw_bytes")
        path = label(row["path"], f"{where}.path")
        if "\\" in path or any(part in {"", ".", ".."} for part in path.split("/")):
            raise InventoryError(f"{where}.path needs a relative slash-separated name")
        if path in entries:
            raise InventoryError(f"{where}: duplicate path {path!r}")
        entries[path] = byte_count(row["raw_bytes"], f"{where}.raw_bytes")
    if "AndroidManifest.xml" not in entries:
        raise InventoryError("entries must include AndroidManifest.xml")
    if sum(entries.values()) > raw:
        raise InventoryError(
            "sum of entries exceeds APK raw_bytes; check units or subtotals"
        )
    return Inventory(
        label(doc["application_id"], "application_id"),
        label(doc["variant"], "variant"),
        label(doc["split"], "split"),
        label(doc["build"], "build"),
        raw,
        download,
        entries,
    )


def load(path: Path) -> Inventory:
    """Read one export and identify it if validation fails."""
    try:
        with path.open(encoding="utf-8-sig") as source:
            data = json.load(
                source, object_pairs_hook=unique, parse_constant=reject_constant
            )
        return validate(data)
    except (OSError, ValueError, RecursionError) as exc:
        raise InventoryError(f"{path}: {exc}") from exc


def group(path: str) -> str:
    """Classify by package convention; do not infer contents from names."""
    if path == "AndroidManifest.xml":
        return "manifest"
    if re.fullmatch(r"classes(?:[2-9]|[1-9][0-9]+)?\.dex", path):
        return "dex"
    if path.startswith("assets/"):
        return "assets"
    if path.startswith("res/") or path == "resources.arsc":
        return "resources"
    parts = path.split("/")
    if len(parts) == 3 and parts[0] == "lib" and parts[2].endswith(".so"):
        return f"lib/{parts[1]}"
    return "other"


def groups(entries: dict[str, int]) -> Counter[str]:
    """Count each file exactly once, including zero-byte entries."""
    totals: Counter[str] = Counter()
    for path, value in entries.items():
        totals[group(path)] += value
    return totals


def readings(before: int | None, after: int | None) -> dict[str, int | None]:
    """Preserve unavailable estimates instead of treating them as zero."""
    row = {"before": before, "after": after}
    if before is not None and after is not None:
        row["delta"] = after - before
    return row


def compare(before: Inventory, after: Inventory) -> dict[str, object]:
    """Compare identical scopes, keeping leaf and package readings separate."""
    for field in ("application_id", "variant", "split"):
        if getattr(before, field) != getattr(after, field):
            raise InventoryError(f"{field} must match across APK inventories")
    old, new = before.entries, after.entries
    left, right = groups(old), groups(new)
    return {
        "application_id": before.application_id,
        "variant": before.variant,
        "split": before.split,
        "builds": {"before": before.build, "after": after.build},
        "raw_bytes": readings(before.raw_bytes, after.raw_bytes),
        "download_bytes": readings(before.download_bytes, after.download_bytes),
        "entry_raw_bytes": readings(sum(old.values()), sum(new.values())),
        "group_raw_bytes": {
            name: readings(left[name], right[name])
            for name in sorted(left.keys() | right.keys())
        },
        "added": {path: new[path] for path in sorted(new.keys() - old.keys())},
        "removed": {path: old[path] for path in sorted(old.keys() - new.keys())},
        "resized": {
            path: readings(old[path], new[path])
            for path in sorted(old.keys() & new.keys())
            if old[path] != new[path]
        },
    }


def main() -> None:
    """Return a single report or exit 2 with no partial output."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    try:
        report = compare(load(args.before), load(args.after))
        print(json.dumps(report, indent=2, allow_nan=False))
    except InventoryError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
