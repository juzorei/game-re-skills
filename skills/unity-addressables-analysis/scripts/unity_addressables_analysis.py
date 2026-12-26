"""Find source GUIDs placed implicitly in distinct bundles of one Addressables build."""

import argparse
import csv
import json
import re
from collections.abc import Iterable, Iterator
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
    """Read the original CSV contract without probing for other formats."""
    if not path.is_file():
        raise ValueError("expected a local CSV file")
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        if tuple(next(reader, [])) != HEADER:
            raise ValueError(f"expected header {','.join(HEADER)}")
        return summarize((reader.line_num, row) for row in reader)


def summarize(rows: Iterable[tuple[int, list[str]]]) -> dict[str, object]:
    """Group actual placements, collapsing repeated identical owner rows."""
    build = None
    paths: dict[str, str] = {}
    guids: dict[str, str] = {}
    placements: dict[str, dict[str, Placement]] = {}
    for line, row in rows:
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
            raise ValueError(f"line {line}: conflicting placement for {guid} in {bundle}")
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


def distinct_keys(pairs: list[tuple[str, object]]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def invalid_number(token: str) -> None:
    raise ValueError(f"non-JSON number: {token}")


def record(value: object, field: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"expected object for {field}")
    return value


def array(data: dict, field: str) -> list:
    value = data.get(field)
    if not isinstance(value, list):
        raise ValueError(f"expected array for {field}")
    return value


def integer(data: dict, field: str, minimum: int = 0) -> int:
    value = data.get(field)
    if type(value) is not int or not minimum <= value < 2**63:
        raise ValueError(f"invalid integer for {field}")
    return value


def text(data: dict, field: str) -> str:
    value = data.get(field)
    if not isinstance(value, str) or not value.isprintable() or not value.strip() or value != value.strip():
        raise ValueError(f"invalid text for {field}")
    return value


class BuildLayout:
    """Read the 1.21.20 managed-reference table, not a recursive dependency tree."""

    PLACEMENT_TYPES = {"Group", "Bundle", "File", "ExplicitAsset", "DataFromOtherAsset"}
    BUILTIN_GUID = "0000000000000000f000000000000000"

    def __init__(self, document: object):
        self.root = record(document, "Build Layout")
        if (self.root.get("PackageVersion") != "com.unity.addressables: 1.21.20"
                or integer(self.root, "BuildType") != 0 or self.root.get("BuildError") != ""):
            raise ValueError("expected a successful Addressables 1.21.20 new build")
        self.build = text(self.root, "BuildResultHash")
        if not re.fullmatch(r"[0-9a-fA-F]{32}", self.build) or self.build == "0" * 32:
            raise ValueError("invalid BuildResultHash")
        registry = record(self.root.get("references"), "references")
        if integer(registry, "version") != 2:
            raise ValueError("expected managed references version 2")
        self.types: dict[int, str] = {}
        self.data: dict[int, dict] = {}
        self.owned: set[int] = set()
        self.excluded = 0
        for entry in array(registry, "RefIds"):
            rid = integer(record(entry, "RefIds entry"), "rid", 1)
            if rid in self.data:
                raise ValueError(f"duplicate rid {rid}")
            tag = record(entry.get("type"), "type")
            kind = text(tag, "class").removeprefix("BuildLayout/")
            if (tag["class"] != "BuildLayout/" + kind or tag.get("asm") != "Unity.Addressables.Editor"
                    or tag.get("ns") != "UnityEditor.AddressableAssets.Build.Layout"
                    or kind not in self.PLACEMENT_TYPES | {"SubFile", "SchemaData"}):
                raise ValueError(f"unsupported managed type at rid {rid}")
            self.types[rid] = kind
            self.data[rid] = record(entry.get("data"), "data")

    def resolve(self, link: object, expected: str, *, own: bool = False) -> int:
        rid = integer(record(link, expected), "rid", 1)
        if len(link) != 1 or self.types.get(rid) != expected:
            raise ValueError(f"unresolved or mistyped {expected} reference: rid {rid}")
        if own:
            if rid in self.owned:
                raise ValueError(f"repeated containment of rid {rid}")
            self.owned.add(rid)
        return rid

    def links(self, owner: dict, field: str, kind: str, *, own: bool = False) -> list[int]:
        return [self.resolve(link, kind, own=own) for link in array(owner, field)]

    def checked_size(self, asset: dict, targets: list[int], implicit: bool) -> int:
        """Check object evidence without adding it to the inclusive asset total."""
        objects = array(asset, "Objects")
        if not objects or (implicit and integer(asset, "ObjectCount") != len(objects)):
            raise ValueError("missing Objects or inconsistent ObjectCount")
        ids = set()
        total = 0
        for obj in objects:
            local_id = integer(record(obj, "object"), "LocalIdentifierInFile", -(2**63))
            if local_id in ids:
                raise ValueError("duplicate LocalIdentifierInFile")
            ids.add(local_id)
            total += integer(obj, "SerializedSize")
            for edge in array(obj, "References"):
                index = integer(record(edge, "object reference"), "AssetId")
                if index >= len(targets):
                    raise ValueError("AssetId outside file reference table")
                count = len(array(self.data[targets[index]], "Objects"))
                indices = array(edge, "ObjectIds")
                if not indices or any(type(i) is not int or not 0 <= i < count for i in indices):
                    raise ValueError("invalid ObjectIds reference")
        if total != integer(asset, "SerializedSize"):
            raise ValueError("SerializedSize disagrees with object total")
        return total

    def bundle_rows(self, rid: int, group: int) -> Iterator[tuple[int, list[str]]]:
        bundle = self.data[rid]
        name = text(bundle, "Name")
        if self.resolve(bundle.get("Group"), "Group") != group:
            raise ValueError("inconsistent bundle Group")
        for field in ("Dependencies", "DependentBundles", "ExpandedDependencies"):
            if field in bundle:
                self.links(bundle, field, "Bundle")
        files = self.links(bundle, "Files", "File", own=True)
        if not files:
            raise ValueError(f"missing Files in {name}")
        seen = set()
        count = 0
        for file_id in files:
            file = self.data[file_id]
            if self.resolve(file.get("Bundle"), "Bundle") != rid:
                raise ValueError("inconsistent File.Bundle")
            explicit = self.links(file, "Assets", "ExplicitAsset", own=True)
            implicit = self.links(file, "OtherAssets", "DataFromOtherAsset", own=True)
            external = self.links(file, "ExternalReferences", "ExplicitAsset")
            # Unity's AssetId index space: implicit, then explicit, then external.
            targets = implicit + explicit + external
            count += len(explicit)
            for asset_id in implicit + explicit:
                asset = self.data[asset_id]
                other = self.types[asset_id] == "DataFromOtherAsset"
                if self.resolve(asset.get("File"), "File") != file_id:
                    raise ValueError("inconsistent asset File")
                if not other and self.resolve(asset.get("Bundle"), "Bundle") != rid:
                    raise ValueError("inconsistent ExplicitAsset.Bundle")
                for field in ("ReferencingAssets", "InternalReferencedExplicitAssets",
                              "ExternallyReferencedAssets", "InternalReferencedOtherAssets"):
                    if field in asset:
                        kind = "DataFromOtherAsset" if field == "InternalReferencedOtherAssets" else "ExplicitAsset"
                        self.links(asset, field, kind)
                guid = text(asset, "AssetGuid" if other else "Guid").lower()
                path = text(asset, "AssetPath")
                size = self.checked_size(asset, targets, other)
                if guid in seen:
                    raise ValueError(f"ambiguous multiple records for {guid} in {name}")
                seen.add(guid)
                if guid == self.BUILTIN_GUID:
                    if not other or path != "Resources/unity_builtin_extra":
                        raise ValueError("unrecognized built-in asset")
                    self.excluded += 1
                    continue
                inclusion = "implicit" if other else "explicit"
                yield asset_id, [self.build, name, guid, path, inclusion, str(size)]
        if count != integer(bundle, "AssetCount"):
            raise ValueError(f"inconsistent AssetCount in {name}")

    def rows(self) -> Iterator[tuple[int, list[str]]]:
        groups = self.links(self.root, "Groups", "Group", own=True)
        default = self.resolve(self.root.get("DefaultGroup"), "Group")
        if default not in groups:
            raise ValueError("DefaultGroup outside Groups")
        bundles = [(rid, group) for group in groups
                   for rid in self.links(self.data[group], "Bundles", "Bundle", own=True)]
        bundles.extend((rid, default) for rid in self.links(self.root, "BuiltInBundles", "Bundle", own=True))
        names = set()
        for rid, group in bundles:
            name = text(self.data[rid], "Name")
            if name in names:
                raise ValueError(f"ambiguous bundle Name: {name}")
            names.add(name)
            yield from self.bundle_rows(rid, group)
        if any(rid not in self.owned and kind in self.PLACEMENT_TYPES for rid, kind in self.types.items()):
            raise ValueError("unowned placement record in RefIds")


def analyze_layout(path: Path) -> dict[str, object]:
    if not path.is_file():
        raise ValueError("expected a local Build Layout JSON file")
    with path.open(encoding="utf-8-sig") as source:
        layout = BuildLayout(json.load(source, object_pairs_hook=distinct_keys, parse_constant=invalid_number))
    result = summarize(layout.rows())
    result["excluded_builtin_records"] = layout.excluded
    return result


def main() -> None:
    """Print one JSON document or report invalid input with status 2."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("csv", type=Path, help="local placements CSV or selected Build Layout JSON")
    parser.add_argument("--build-layout", action="store_true", help="read Addressables 1.21.20 new-build JSON")
    args = parser.parse_args()
    try:
        result = analyze_layout(args.csv) if args.build_layout else analyze(args.csv)
    except (OSError, ValueError, csv.Error, RecursionError) as exc:
        parser.error(f"{args.csv}: {exc}")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
