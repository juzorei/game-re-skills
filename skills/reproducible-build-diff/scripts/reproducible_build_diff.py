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


def relative_path(name: object) -> bool:
    return (isinstance(name, str) and label(name) and ":" not in name and "\\" not in name
            and all(part not in {"", ".", ".."} for part in name.split("/")))


def load_sums(path: Path) -> Inventory:
    """Read unescaped GNU sha256sum rows without opening the named artifacts."""
    if not path.is_file():
        raise ValueError("expected a regular file")
    records: Inventory = {}
    with path.open(encoding="utf-8-sig") as source:
        for number, line in enumerate(source, 1):
            match = re.fullmatch(r"([0-9a-fA-F]{64}) [ *](.+)", line.removesuffix("\n"))
            if not match:
                raise ValueError(f"line {number}: expected an unescaped sha256sum row")
            digest, filename = match.groups()
            name = filename.removeprefix("./")
            if name == "-" or not relative_path(name):
                raise ValueError(f"line {number}: expected a relative artifact path")
            if name in records:
                raise ValueError(f"line {number}: duplicate path: {name}")
            records[name] = {"sha256": digest.lower()}
    if not records:
        raise ValueError("empty sha256sum report")
    return records


def load(path: Path, sizes: dict[str, int]) -> tuple[str, Inventory]:
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)
    build, records = validate_inventory(data, sizes)
    sizes.update((row["sha256"], row["size"]) for row in records.values())
    return build, records


def validate_inventory(data: object, sizes: dict[str, int]) -> tuple[str, Inventory]:
    """Check decoded JSON against known digest sizes without I/O or input mutation."""
    sizes = sizes.copy()
    if not isinstance(data, dict) or set(data) != {"build", "artifacts"}:
        raise ValueError("expected exactly build and artifacts")
    if not label(data["build"]) or not isinstance(data["artifacts"], list):
        raise ValueError("expected a nonblank build label and an artifacts array")
    records: Inventory = {}
    for i, row in enumerate(data["artifacts"]):
        if not isinstance(row, dict) or set(row) != {"path", *FIELDS}:
            raise ValueError(f"artifacts[{i}]: expected path, size, sha256, mode, mtime")
        name = row["path"]
        if not relative_path(name):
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


def compare(left: Inventory, right: Inventory, *, sums_only: bool = False) -> dict[str, list]:
    fields = ("sha256",) if sums_only else FIELDS
    same = "matching_sha256" if sums_only else "unchanged"
    report = {
        "added": sorted(right.keys() - left.keys()),
        "removed": sorted(left.keys() - right.keys()),
        same: [],
        "content_changed": [],
    }
    if not sums_only:
        report["metadata_only"] = []
    for name in sorted(left.keys() & right.keys()):
        a, b = left[name], right[name]
        changes = {k: [a[k], b[k]] for k in fields if a[k] != b[k]}
        if not changes:
            report[same].append(name)
            continue
        group = "content_changed" if "sha256" in changes else "metadata_only"
        report[group].append({"path": name, "changes": changes})
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=("json", "sha256sum"), default="json",
                        help="both inputs: JSON inventories or GNU sha256sum text")
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    args = parser.parse_args()
    sums_only = args.format == "sha256sum"
    sizes: dict[str, int] = {}
    builds = []
    inventories = []
    for path in (args.left, args.right):
        try:
            if sums_only:
                inventories.append(load_sums(path))
            else:
                build, records = load(path, sizes)
                builds.append(build)
                inventories.append(records)
        except (OSError, ValueError, RecursionError) as exc:
            parser.error(f"{path}: {exc}")
    context = (
        {"format": "sha256sum", "unavailable": ["size", "mode", "mtime"]}
        if sums_only else {"builds": builds}
    )
    print(json.dumps({**context, **compare(*inventories, sums_only=sums_only)}, indent=2))


if __name__ == "__main__":
    main()
