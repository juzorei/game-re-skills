"""Compare two build inventories without opening the artifacts named in them."""

import argparse
import json
import re
from pathlib import Path

FIELDS = ("size", "sha256", "mode", "mtime")
Inventory = dict[str, dict[str, str | int]]


def unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON field")
    return obj


def label(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip()) and value.isprintable()


def load(path: Path, sizes: dict[str, int]) -> tuple[str, Inventory]:
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)
    if not isinstance(data, dict) or set(data) != {"build", "artifacts"}:
        raise ValueError("expected exactly build and artifacts")
    if not label(data["build"]) or not isinstance(data["artifacts"], list):
        raise ValueError("expected a nonblank build label and an artifacts array")
    records: Inventory = {}
    for i, row in enumerate(data["artifacts"]):
        if not isinstance(row, dict) or set(row) != {"path", *FIELDS}:
            raise ValueError(f"artifacts[{i}]: expected path, size, sha256, mode, mtime")
        name = row["path"]
        if (not label(name) or ":" in name or "\\" in name
                or any(part in {"", ".", ".."} for part in name.split("/"))):
            raise ValueError(f"artifacts[{i}]: expected a relative slash-separated path")
        if name in records:
            raise ValueError(f"duplicate path: {name}")
        for field in ("size", "mtime"):
            if type(row[field]) is not int or row[field] < 0:
                raise ValueError(f"{name}: expected a nonnegative integer for {field}")
        if not isinstance(row["mode"], str) or not re.fullmatch(r"0[0-7]{3}", row["mode"]):
            raise ValueError(f"{name}: expected mode such as 0644")
        digest = row["sha256"]
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
            raise ValueError(f"{name}: expected 64 hexadecimal digits for sha256")
        digest = digest.lower()
        if sizes.setdefault(digest, row["size"]) != row["size"]:
            raise ValueError(f"{name}: conflicting sizes for the same digest")
        records[name] = {**row, "sha256": digest}
    return data["build"], records


def compare(left: Inventory, right: Inventory) -> dict[str, list]:
    report = {
        "added": sorted(right.keys() - left.keys()),
        "removed": sorted(left.keys() - right.keys()),
        "unchanged": [],
        "content_changed": [],
        "metadata_only": [],
    }
    for name in sorted(left.keys() & right.keys()):
        a, b = left[name], right[name]
        changes = {k: [a[k], b[k]] for k in FIELDS if a[k] != b[k]}
        if not changes:
            report["unchanged"].append(name)
            continue
        group = "content_changed" if "sha256" in changes else "metadata_only"
        report[group].append({"path": name, "changes": changes})
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    args = parser.parse_args()
    sizes: dict[str, int] = {}
    inventories = []
    for path in (args.left, args.right):
        try:
            inventories.append(load(path, sizes))
        except (OSError, ValueError, RecursionError) as exc:
            parser.error(f"{path}: {exc}")
    (first, left), (second, right) = inventories
    print(json.dumps({"builds": [first, second], **compare(left, right)}, indent=2))


if __name__ == "__main__":
    main()
