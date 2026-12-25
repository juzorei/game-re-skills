"""Compare exported native import names with one target's package manifest."""

import argparse
import json
from pathlib import Path

UNMATCHED = {
    "package": "missing_from_package",
    "system": "system_unverified",
    "unknown": "unknown_provider",
}


def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject duplicate JSON keys, including in individual import rows."""
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate JSON key")
    return data


def label(value: object, field: str) -> str:
    """Keep loader names exact rather than normalizing them as host paths."""
    if (
        not isinstance(value, str)
        or not value
        or not value.isprintable()
        or value.strip() != value
    ):
        raise ValueError(f"{field} must be a nonempty, unpadded printable string")
    return value


def read(path: Path, keys: set[str]) -> dict[str, object]:
    """Read one regular UTF-8 JSON file and enforce its top-level schema."""
    if not path.is_file():
        raise ValueError("expected a regular file")
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(data, dict) or set(data) != keys:
        raise ValueError(f"expected exactly these keys: {sorted(keys)}")
    return data


def read_imports(path: Path) -> tuple[str, str, dict[str, str]]:
    """Read one module and its explicitly classified direct requirements."""
    doc = read(path, {"module", "target", "imports"})
    rows = doc["imports"]
    if not isinstance(rows, list):
        raise TypeError("imports must be a list")
    imports: dict[str, str] = {}
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) != {"name", "source"}:
            raise ValueError(f"imports[{i}] requires name and source")
        name = label(row["name"], f"imports[{i}].name")
        source = label(row["source"], f"imports[{i}].source")
        if source not in UNMATCHED:
            raise ValueError(f"imports[{i}].source must be package, system or unknown")
        if name in imports:
            raise ValueError(f"duplicate import: {name!r}")
        imports[name] = source
    return label(doc["module"], "module"), label(doc["target"], "target"), imports


def read_package(path: Path, target: str) -> set[str]:
    """Validate the package's build target and explicitly provided names."""
    doc = read(path, {"target", "provides"})
    if doc["target"] != target:
        raise ValueError(f"expected target {target!r}")
    names = doc["provides"]
    if not isinstance(names, list):
        raise TypeError("provides must be a list")
    provided = {label(name, "provides entry") for name in names}
    if len(provided) != len(names):
        raise ValueError("duplicate provided name")
    return provided


def classify(imports: dict[str, str], provided: set[str]) -> dict[str, list[str]]:
    """Partition direct imports without consulting a filesystem or a loader."""
    groups: dict[str, list[str]] = {k: [] for k in ("matched", *UNMATCHED.values())}
    for name, source in sorted(imports.items()):
        group = "matched" if name in provided else UNMATCHED[source]
        groups[group].append(name)
    return groups


def main() -> None:
    """Print one JSON comparison, or name the invalid input and exit 2."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("imports", type=Path)
    parser.add_argument("package", type=Path)
    args = parser.parse_args()
    path = args.imports
    try:
        module, target, imports = read_imports(path)
        path = args.package
        package = read_package(path, target)
    except (OSError, TypeError, ValueError, RecursionError) as exc:
        parser.error(f"{path}: {exc}")
    report = {"module": module, "target": target, **classify(imports, package)}
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
