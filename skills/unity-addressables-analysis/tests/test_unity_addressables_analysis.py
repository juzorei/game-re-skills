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


def run_cli(cwd: Path, data: bytes | None) -> subprocess.CompletedProcess[str]:
    """Run outside the skill directory, with read-only input expectations."""
    if data is not None:
        (cwd / "layout.csv").write_bytes(data)
    before = {p.name: p.read_bytes() for p in cwd.iterdir()}
    result = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, "layout.csv"],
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
