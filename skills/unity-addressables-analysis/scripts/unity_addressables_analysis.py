"""Find source GUIDs placed implicitly in distinct bundles of one Addressables build."""

import argparse
import csv
import json
import re
from dataclasses import dataclass
from pathlib import Path

HEADER = ("build", "bundle", "guid", "asset_path", "inclusion", "serialized_bytes")


@dataclass(frozen=True)
class Placement:
    """One source asset's aggregated contribution to one bundle."""

    inclusion: str
    size: int


def validate_row(row: list[str], line: int) -> tuple[str, str, str, str, Placement]:
    """Validate identifiers as text without resolving project paths on disk."""
    if len(row) != len(HEADER):
        raise ValueError(f"line {line}: expected {len(HEADER)} fields")
    for field, value in zip(HEADER, row):
        if not value or not value.isprintable() or value != value.strip():
            raise ValueError(f"line {line}: blank or invalid {field}")
    build, bundle, guid, asset_path, inclusion, size = row
    if not re.fullmatch(r"[0-9a-fA-F]{32}", guid) or guid == "0" * 32:
        raise ValueError(f"line {line}: expected nonzero 32-hex guid")
    parts = asset_path.split("/")
    if (
        len(parts) < 2
        or parts[0] not in {"Assets", "Packages"}
        or "\\" in asset_path
        or any(part in {"", ".", ".."} for part in parts)
    ):
        raise ValueError(f"line {line}: expected project-relative asset_path")
    if inclusion not in {"explicit", "implicit"}:
        raise ValueError(f"line {line}: inclusion must be implicit or explicit")
    if not re.fullmatch(r"[0-9]{1,19}", size) or int(size) >= 2**63:
        raise ValueError(
            f"line {line}: expected serialized_bytes in 0..2^63-1 (decimal)"
        )
    return build, bundle, guid.lower(), asset_path, Placement(inclusion, int(size))


def analyze(path: Path) -> dict[str, object]:
    """Group actual placements, collapsing repeated identical owner rows."""
    if not path.is_file():
        raise ValueError("expected a local CSV file")
    build = None
    paths: dict[str, str] = {}
    guids: dict[str, str] = {}
    placements: dict[str, dict[str, Placement]] = {}
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        if tuple(next(reader, [])) != HEADER:
            raise ValueError(f"expected header {','.join(HEADER)}")
        for row in reader:
            line = reader.line_num
            current, bundle, guid, asset_path, entry = validate_row(row, line)
            if build is None:
                build = current
            if build != current:
                raise ValueError(f"line {line}: mixed build identifiers")
            if paths.setdefault(guid, asset_path) != asset_path:
                raise ValueError(f"line {line}: conflicting asset_path for guid {guid}")
            if guids.setdefault(asset_path, guid) != guid:
                raise ValueError(f"line {line}: conflicting guid for {asset_path}")
            bundles = placements.setdefault(guid, {})
            if bundles.setdefault(bundle, entry) != entry:
                raise ValueError(
                    f"line {line}: conflicting placement for {guid} in {bundle}"
                )
    if build is None:
        raise ValueError("expected data rows")

    duplicates = []
    for guid, bundles in sorted(placements.items()):
        implicit = {
            name: item.size
            for name, item in bundles.items()
            if item.inclusion == "implicit"
        }
        if len(implicit) < 2:
            continue
        duplicates.append(
            {
                "guid": guid,
                "asset_path": paths[guid],
                "bundles": [
                    {"bundle": name, "serialized_bytes": size}
                    for name, size in sorted(implicit.items())
                ],
                "extra_placements": len(implicit) - 1,
                "total_serialized_bytes": sum(implicit.values()),
            }
        )
    return {
        "format": "addressables-placements/v1",
        "build": build,
        "placements": sum(len(group) for group in placements.values()),
        "duplicate_implicit_assets": duplicates,
    }


def main() -> None:
    """Print one JSON document or report invalid input with status 2."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("csv", type=Path, help="local addressables-placements/v1 CSV")
    args = parser.parse_args()
    try:
        result = analyze(args.csv)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(f"{args.csv}: {exc}")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
