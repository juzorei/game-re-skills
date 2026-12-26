"""Verify the public API diff through its CLI using canonical export fixtures."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "dotnet_api_diff.py"
PROFILE = {"assembly": "Trail.Grid", "target": "net8.0", "profile": "public-v1"}


def run(
    cwd: Path, old: Path, new: Path, *options: str
) -> subprocess.CompletedProcess[str]:
    """Use a fresh isolated interpreter and never load a managed assembly."""
    assert SCRIPT.is_file(), f"Missing standalone CLI: {SCRIPT}"
    return subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, *options, old, new],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )


def test_example_retains_overload_and_reports_both_sides_of_a_change(
    tmp_path: Path,
) -> None:
    assets = ROOT / "assets"
    result = run(tmp_path, assets / "before.json", assets / "after.json")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report == {
        **PROFILE,
        "removed": ["method instance System.Int32 Trail.Grid.Tile::Cost(System.Int32)"],
        "added": [
            "method instance System.Int64 Trail.Grid.Tile::Cost(System.Int32)",
            "property instance System.String Trail.Grid.Tile::Name {get;}",
        ],
        "unchanged_count": 2,
    }


def test_preserve_case_parameter_mode_and_direction(tmp_path: Path) -> None:
    ref = "method static System.Void N.C::Set(ref System.Int32)"
    val = "method static System.Void N.C::Set(System.Int32)"
    old, new = tmp_path / "v1.json", tmp_path / "v2.json"
    old.write_bytes(json.dumps({**PROFILE, "signatures": [ref, "type N.C"]}).encode())
    new.write_bytes(json.dumps({**PROFILE, "signatures": ["type N.c", val]}).encode())
    copies = {p: p.read_bytes() for p in (old, new)}
    for left, right, removed, added in (
        (old, new, [ref, "type N.C"], [val, "type N.c"]),
        (new, old, [val, "type N.c"], [ref, "type N.C"]),
    ):
        result = run(tmp_path, left, right)
        assert result.returncode == 0 and result.stderr == ""
        report = json.loads(result.stdout)
        assert report["removed"] == removed and report["added"] == added
        assert report["unchanged_count"] == 0
    assert {p: p.read_bytes() for p in tmp_path.iterdir()} == copies


@pytest.mark.parametrize("items", [[], ["type N.A", "type N.B"]])
def test_order_and_utf8_bom_are_not_api_changes(
    tmp_path: Path, items: list[str]
) -> None:
    old, new = tmp_path / "old", tmp_path / "new"
    old.write_bytes(json.dumps({**PROFILE, "signatures": items}).encode("utf-8-sig"))
    new.write_bytes(json.dumps({**PROFILE, "signatures": items[::-1]}).encode())
    result = run(tmp_path, old, new)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["removed"] == report["added"] == []
    assert report["unchanged_count"] == len(items)


@pytest.mark.parametrize(
    "changes",
    [
        {"assembly": "Trail.World"},
        {"profile": "public-v2"},
        {"target": "net9.0"},
        {"target": 8},
        {"signatures": "type N.A"},
        {"signatures": [None]},
        {"signatures": ["type N.A", "type N.A"]},
        {"signatures": [""]},
        {"signatures": [" type N.A"]},
        {"signatures": ["type N.A\ntype N.B"]},
    ],
)
def test_invalid_or_incomparable_export_never_implies_removals(
    tmp_path: Path, changes: dict[str, object]
) -> None:
    bad = tmp_path / "invalid.json"
    bad.write_bytes(json.dumps({**PROFILE, "signatures": [], **changes}).encode())
    result = run(tmp_path, ROOT / "assets" / "before.json", bad)
    assert result.returncode == 2 and not result.stdout
    assert "invalid.json" in result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "data", [None, b"\xff", b"{", b"null", b"{}", b'{"assembly":1,"assembly":2}']
)
def test_bad_baseline_is_not_an_empty_surface(
    tmp_path: Path, data: bytes | None
) -> None:
    bad = tmp_path / "baseline.json"
    if data is not None:
        bad.write_bytes(data)
    result = run(tmp_path, bad, ROOT / "assets" / "after.json")
    assert result.returncode == 2 and not result.stdout
    assert "baseline.json" in result.stderr and "Traceback" not in result.stderr


def test_publicapi_shipped_keeps_overloads_and_return_annotations(tmp_path: Path) -> None:
    old = ROOT / "assets/before.PublicAPI.Shipped.txt"
    new = ROOT / "assets/after.PublicAPI.Shipped.txt"
    result = run(tmp_path, old, new, "--format", "publicapi")
    assert result.returncode == 0 and not result.stderr, result.stderr
    assert json.loads(result.stdout) == {
        "format": "publicapi",
        "nullable": "enable",
        "removed": ["Trail.Grid.Tile.Cost(int steps) -> int"],
        "added": ["Trail.Grid.Tile.Cost(int steps) -> long", "Trail.Grid.Tile.Name.get -> string!"],
        "unchanged_count": 2,
    }
    assert run(tmp_path, old, new).returncode == 2


def test_publicapi_without_directives_ignores_order_but_not_case(tmp_path: Path) -> None:
    old, new = tmp_path / "old", tmp_path / "new"
    old.write_bytes(b"\xef\xbb\xbfN.C\r\n\r\nstatic N.C.Run(ref int x) -> void\r\nN.D")
    new.write_bytes(b"N.D\nN.C\nstatic N.C.Run(ref int X) -> void\n")
    result = run(tmp_path, old, new, "--format", "publicapi")
    assert result.returncode == 0 and not result.stderr, result.stderr
    report = json.loads(result.stdout)
    assert report["nullable"] == "unspecified" and report["unchanged_count"] == 2
    assert report["removed"] == ["static N.C.Run(ref int x) -> void"]
    assert report["added"] == ["static N.C.Run(ref int X) -> void"]


@pytest.mark.parametrize("data", [
    b"", b"\xff", b"#nullable enable\n", b"N.C", b"N.C\n#nullable enable",
    b"#nullable enable\n#nullable enable\nN.C", b"#nullable disable\nN.C",
    b"#nullable enable\nN.C\nN.C", b"#nullable enable\n N.C",
    b"#nullable enable\n*REMOVED*N.C", b"#nullable enable\nN.C.M() -> ",
    b"#nullable enable\nN.C\x00", b"#nullable enable\nnot an API", b'{"api":"N.C"}',
])
def test_publicapi_rejects_unusable_or_incomparable_baselines(tmp_path: Path, data: bytes) -> None:
    bad = tmp_path / "bad.txt"
    bad.write_bytes(data)
    result = run(tmp_path, ROOT / "assets/before.PublicAPI.Shipped.txt", bad, "--format", "publicapi")
    assert result.returncode == 2 and not result.stdout
    assert "bad.txt" in result.stderr and "Traceback" not in result.stderr
