"""Exercise the standalone scanner using synthetic Addressables placements."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "unity_addressables_analysis.py"
DEMO = ROOT / "assets" / "layout.csv"
HEADER = "build,bundle,guid,asset_path,inclusion,serialized_bytes\n"
GUID = "abcdef0123456789abcdef0123456789"
ROW = f"build1,shop,{GUID},Assets/UI/Badge.png,implicit,200\n"


def run_cli(cwd: Path, data: bytes | None, *options: str) -> subprocess.CompletedProcess[str]:
    """Run outside the skill directory, with read-only input expectations."""
    name = "buildlayout.json" if options else "layout.csv"
    if data is not None:
        (cwd / name).write_bytes(data)
    before = {p.name: p.read_bytes() for p in cwd.iterdir()}
    result = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, *options, name],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert {p.name: p.read_bytes() for p in cwd.iterdir()} == before
    return result


def report(cwd: Path, data: bytes) -> dict[str, Any]:
    """Read one successful JSON report without stderr noise."""
    result = run_cli(cwd, data)
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    return json.loads(result.stdout)


def test_demo_only_flags_the_shared_implicit_source(tmp_path: Path) -> None:
    assert report(tmp_path, DEMO.read_bytes()) == {
        "format": "addressables-placements/v1",
        "build": "client-17-win64",
        "placements": 6,
        "duplicate_implicit_assets": [
            {
                "guid": "a" * 32,
                "asset_path": "Assets/UI/Badge.png",
                "bundles": [
                    {"bundle": "inventory_ui.bundle", "serialized_bytes": 4352},
                    {"bundle": "shop_ui.bundle", "serialized_bytes": 4096},
                ],
                "extra_placements": 1,
                "total_serialized_bytes": 8448,
            }
        ],
    }


def test_deduplicate_repeated_owners_and_ignore_explicit_placements(
    tmp_path: Path,
) -> None:
    extra = ROW.replace("shop", "market").replace("implicit", "explicit")
    rows = ROW + ROW.replace(GUID, GUID.upper()) + extra
    data = report(tmp_path, (HEADER + rows).encode("utf-8-sig"))
    assert data["placements"] == 2
    assert data["duplicate_implicit_assets"] == []


def test_count_distinct_bundles_not_rows_and_preserve_exact_bytes(
    tmp_path: Path,
) -> None:
    second = (
        ROW.replace("shop", "hub").replace(GUID, GUID.upper()).replace(",200", ",0")
    )
    third = ROW.replace("shop", "zone").replace(",200", ",9007199254740993")
    explicit = ROW.replace("shop", "common").replace("implicit", "explicit")
    rows = [third, second, ROW, second, explicit]
    ordered = report(tmp_path, (HEADER + "".join(rows)).encode())
    reversed_rows = report(tmp_path, (HEADER + "".join(reversed(rows))).encode())
    assert ordered == reversed_rows
    assert ordered["placements"] == 4
    (asset,) = ordered["duplicate_implicit_assets"]
    assert asset["guid"] == GUID
    assert [x["bundle"] for x in asset["bundles"]] == ["hub", "shop", "zone"]
    assert asset["extra_placements"] == 2
    assert asset["total_serialized_bytes"] == 9007199254741193


def test_keep_distinct_guids_and_quoted_paths_separate(tmp_path: Path) -> None:
    first = ROW.replace("Assets/UI/Badge.png", '"Packages/demo/UI,Art/Badge.png"')
    second = ROW.replace(GUID, "1" * 32)
    rows = first + second + (first + second).replace("shop", "inventory")
    data = report(tmp_path, (HEADER + rows).encode())
    a, b = data["duplicate_implicit_assets"]
    assert [a["guid"], b["guid"]] == ["1" * 32, GUID]
    assert b["asset_path"] == "Packages/demo/UI,Art/Badge.png"


@pytest.mark.parametrize(
    ("extra", "hint"),
    [
        (ROW.replace("build1", "build2"), "build"),
        (ROW.replace("shop", " "), "bundle"),
        (ROW.replace(GUID, "a" * 31), "guid"),
        (ROW.replace(GUID, "0" * 32), "guid"),
        (ROW.replace(GUID, "x" * 32), "guid"),
        (ROW.replace("implicit", "reference"), "inclusion"),
        (ROW.replace("implicit", "explicit"), "conflict"),
        (ROW.replace("200", "201"), "conflict"),
        (ROW.replace("shop", "hub").replace("UI", "Other"), "asset_path"),
        (ROW.replace("shop", "hub").replace(GUID, "f" * 32), "guid"),
        (ROW.replace("Assets/UI", "../UI"), "asset_path"),
        (ROW.replace("Assets/UI", "Assets/.."), "asset_path"),
        (ROW.replace("200", "-1"), "serialized_bytes"),
        (ROW.replace("200", "20.5"), "serialized_bytes"),
        (ROW.replace("200", "9223372036854775808"), "serialized_bytes"),
    ],
)
def test_mixed_builds_and_conflicting_placements_fail_closed(
    tmp_path: Path, extra: str, hint: str
) -> None:
    result = run_cli(tmp_path, (HEADER + ROW + extra).encode())
    assert result.returncode == 2 and result.stdout == ""
    assert "layout.csv" in result.stderr and hint in result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "data",
    [
        None,
        b"",
        b"\xff",
        HEADER.encode(),
        (HEADER.replace("guid", "bundle") + ROW).encode(),
        (HEADER + ROW + '"open').encode(),
        (HEADER + ROW + "short,row\n").encode(),
        (HEADER + ROW.replace("shop", "sh\x00op")).encode(),
    ],
)
def test_bad_csv_does_not_return_partial_results(
    tmp_path: Path, data: bytes | None
) -> None:
    result = run_cli(tmp_path, data)
    assert result.returncode == 2 and result.stdout == ""
    assert "layout.csv" in result.stderr and "Traceback" not in result.stderr


def unity_layout() -> dict[str, Any]:
    """Invented, reduced 1.21.20 SerializeReference v2 graph; IDs are not indices."""
    entries = []

    def ref(rid):
        return {"rid": rid}

    def add(rid, kind, **fields):
        entries.append({
            "rid": rid,
            "type": {"class": "BuildLayout/" + kind,
                     "ns": "UnityEditor.AddressableAssets.Build.Layout",
                     "asm": "Unity.Addressables.Editor"},
            "data": fields,
        })

    def obj(local_id, size, refs=None):
        return {"LocalIdentifierInFile": local_id, "SerializedSize": size,
                "StreamedSize": 1000, "References": refs or []}

    add(1000, "Group", Name="UI", Bundles=[ref(1200), ref(1100)])
    for rid, name in ((1100, "hub.bundle"), (1200, "shop.bundle"), (1300, "engine.bundle")):
        add(rid, "Bundle", Name=name, Files=[ref(rid + 1)], Group=ref(1000),
            AssetCount=int(rid != 1300), Dependencies=[ref(1200)] if rid == 1100 else [])
        add(rid + 1, "File", Name=f"archive:/CAB-{rid}", Bundle=ref(rid),
            Assets=[ref(rid + 2)] if rid != 1300 else [], OtherAssets=[ref(rid + 3)],
            ExternalReferences=[ref(1202)] if rid == 1100 else [])
        if rid == 1300:
            add(1303, "DataFromOtherAsset", AssetGuid="0000000000000000f000000000000000",
                AssetPath="Resources/unity_builtin_extra", File=ref(1301),
                ObjectCount=1, SerializedSize=8, Objects=[obj(7, 8)])
            continue
        edges = [{"AssetId": 0, "ObjectIds": [0, 1]}]
        if rid == 1100:
            edges.append({"AssetId": 2, "ObjectIds": [0]})
        add(rid + 2, "ExplicitAsset", Guid=("1" if rid == 1100 else "2") * 32,
            AssetPath=f"Assets/{rid}.prefab", Bundle=ref(rid), File=ref(rid + 1),
            SerializedSize=24, Objects=[obj(1, 24, edges)],
            InternalReferencedOtherAssets=[ref(rid + 3)])
        size = 100 if rid == 1100 else 9007199254740993
        add(rid + 3, "DataFromOtherAsset", AssetGuid=GUID if rid == 1100 else GUID.upper(),
            AssetPath="Assets/UI/Badge.png", File=ref(rid + 1), ObjectCount=2,
            SerializedSize=size, StreamedSize=2000, ReferencingAssets=[ref(rid + 2)],
            Objects=[obj(-5, size - 4), obj(9, 4)])
    return {"PackageVersion": "com.unity.addressables: 1.21.20", "BuildType": 0,
            "BuildError": "", "BuildResultHash": "f" * 32, "BuildTarget": 19,
            "DefaultGroup": ref(1000), "Groups": [ref(1000)], "BuiltInBundles": [ref(1300)],
            "references": {"version": 2, "RefIds": entries}}


def test_real_layout_resolves_containment_not_reference_edges(tmp_path: Path) -> None:
    layout = unity_layout()
    layout["references"]["RefIds"].reverse()
    raw = json.dumps(layout, indent=2).encode("utf-8-sig")
    result = run_cli(tmp_path, raw, "--build-layout")
    assert result.returncode == 0 and not result.stderr, result.stderr
    assert json.loads(result.stdout) == {
        "format": "addressables-placements/v1", "build": "f" * 32, "placements": 4,
        "excluded_builtin_records": 1,
        "duplicate_implicit_assets": [{
            "asset_path": "Assets/UI/Badge.png", "guid": GUID, "extra_placements": 1,
            "total_serialized_bytes": 9007199254741093,
            "bundles": [{"bundle": "hub.bundle", "serialized_bytes": 100},
                        {"bundle": "shop.bundle", "serialized_bytes": 9007199254740993}],
        }],
    }
    assert run_cli(tmp_path, raw).returncode == 2  # no format sniffing by default


@pytest.mark.parametrize("mutate", [
    lambda d, r: d.update(PackageVersion="com.unity.addressables: 2.2.2"),
    lambda d, r: d.update(BuildError="failed"),
    lambda d, r: d.update(BuildType=1),
    lambda d, r: d.update(BuildType=False),
    lambda d, r: d.update(BuildResultHash=""),
    lambda d, r: d["references"].update(version=1),
    lambda d, r: d["references"]["RefIds"].append(d["references"]["RefIds"][0]),
    lambda d, r: d["references"]["RefIds"][0]["type"].update(asm="Other.Editor"),
    lambda d, r: d.update(Groups=[{"rid": True}]),
    lambda d, r: d.update(Groups=[{"rid": 1212}]),
    lambda d, r: d.update(Groups=[{"rid": 1100}]),
    lambda d, r: d.update(BuiltInBundles=[]),
    lambda d, r: r[1000]["Bundles"].append({"rid": 1200}),
    lambda d, r: r[1100].update(Name="shop.bundle"),
    lambda d, r: r[1100].update(AssetCount=2),
    lambda d, r: r[1101].update(Bundle={"rid": 1200}),
    lambda d, r: r[1101].update(OtherAssets=[{"rid": 1102}]),
    lambda d, r: r[1101].update(ExternalReferences=[{"rid": 12345}]),
    lambda d, r: r[1102].update(File={"rid": 1201}),
    lambda d, r: r[1102]["Objects"][0]["References"][1].update(AssetId=-1),
    lambda d, r: r[1102]["Objects"][0]["References"][0].update(ObjectIds=[2]),
    lambda d, r: r[1203].update(AssetGuid="0" * 32),
    lambda d, r: r[1203].update(AssetPath="Assets/Other.png"),
    lambda d, r: r[1203].update(AssetGuid="b" * 32),
    lambda d, r: r[1203].update(SerializedSize=True),
    lambda d, r: r[1203].update(SerializedSize="9007199254740993"),
    lambda d, r: r[1203].update(SerializedSize=999),
    lambda d, r: r[1203].update(ObjectCount=1),
    lambda d, r: r[1203]["Objects"][0].update(LocalIdentifierInFile=9),
    lambda d, r: r[1203]["Objects"][0].update(SerializedSize=-1),
    lambda d, r: r[1303].update(AssetGuid="b" * 32),
])
def test_untrusted_or_ambiguous_build_layout_fails_closed(tmp_path, mutate) -> None:
    layout = unity_layout()
    records = {e["rid"]: e["data"] for e in layout["references"]["RefIds"]}
    mutate(layout, records)
    result = run_cli(tmp_path, json.dumps(layout).encode(), "--build-layout")
    assert result.returncode == 2 and result.stdout == ""
    assert "buildlayout.json" in result.stderr and "Traceback" not in result.stderr
    assert "unrecognized arguments" not in result.stderr


@pytest.mark.parametrize("raw", [None, b"[]", b"\xff", b"{}", b"{" + b'"BuildType":0,',
                                 b'{"Groups":[],"Groups":[]}', b"[" * 3000])
def test_invalid_native_input_is_atomic(tmp_path: Path, raw: bytes | None) -> None:
    result = run_cli(tmp_path, raw, "--build-layout")
    assert result.returncode == 2 and not result.stdout
    assert "buildlayout.json" in result.stderr and "Traceback" not in result.stderr
    assert "unrecognized arguments" not in result.stderr
