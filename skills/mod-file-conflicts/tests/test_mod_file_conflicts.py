"""Exercise the manifest CLI from an unrelated working directory."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "mod_file_conflicts.py"


def run(cwd: Path, *args: str | Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", SCRIPT, *args],
        cwd=cwd,
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )


def manifest(
    folder: Path, mod: str, files: list[str], priority: int | None = None
) -> Path:
    path = folder / f"{mod}.json"
    data = {"mod": mod, "files": files, "priority": priority}
    path.write_text(json.dumps(data), encoding="utf-8-sig")
    return path


def reject(result: subprocess.CompletedProcess[str], hint: str) -> None:
    assert result.returncode == 2
    assert not result.stdout
    assert "Traceback" not in result.stderr
    assert "error:" in result.stderr and hint in result.stderr


def test_example_identifies_providers_without_inferring_priority(
    tmp_path: Path,
) -> None:
    a = SKILL / "assets" / "atlas.json"
    b = SKILL / "assets" / "night.json"
    result = run(tmp_path, "--ignore-case", a, b)
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    report = json.loads(result.stdout)
    assert report["case_sensitive"] is False
    assert report["unique_paths"] == 3
    assert report["conflicts"] == [
        {
            "path": "ui/map.dds",
            "providers": {"Atlas": [r"UI\Map.dds"], "Night": ["./ui//map.dds"]},
            "winner": None,
            "reason": "rule_unknown",
        }
    ]
    assert run(tmp_path, "--ignore-case", b, a).stdout == result.stdout


def test_paths_are_logical_and_deduplicated_per_mod(tmp_path: Path) -> None:
    a = manifest(tmp_path, "A", [r"ui\a", "ui/./a", "ui/a", "b", "b"])
    b = manifest(tmp_path, "B", ["UI/a", "ui//a", "misc/b"])
    (tmp_path / "unlisted.json").write_bytes(b"not a manifest")
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    result = run(tmp_path, b, a)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["case_sensitive"] is True
    assert report["unique_paths"] == 4
    assert [c["path"] for c in report["conflicts"]] == ["ui/a"]
    assert report["conflicts"][0]["providers"] == {
        "A": ["ui/./a", "ui/a", r"ui\a"],
        "B": ["ui//a"],
    }
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


@pytest.mark.parametrize("mask", ["ui/*.dds", "ui/ma?.dds", "ui/ma[pq].dds"])
def test_globs_cannot_silently_hide_a_conflict(tmp_path: Path, mask: str) -> None:
    a = manifest(tmp_path, "A", ["ui/map.dds"])
    b = manifest(tmp_path, "B", [mask])
    reject(run(tmp_path, a, b), "literal")


def test_hierarchical_mount_conflict_is_not_an_override(tmp_path: Path) -> None:
    a = manifest(tmp_path, "A", ["ui/map"], 10)
    b = manifest(tmp_path, "B", [r"UI\map\tile.dds", "ui/maps/icon"], 20)
    c = manifest(tmp_path, "C", ["ui/./map/north/icon", "ui//map/tile.dds"])
    args = ["--ignore-case", "--priority", "higher"]
    assert "structural_conflicts" not in json.loads(run(tmp_path, *args, a, b).stdout)
    result = run(tmp_path, "--hierarchical", *args, a, b, c)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["structural_conflicts"] == [
        {
            "path": "ui/map",
            "file_providers": ["A"],
            "descendants": {"ui/map/north/icon": ["C"], "ui/map/tile.dds": ["B", "C"]},
        }
    ]
    assert [item["path"] for item in report["conflicts"]] == ["ui/map/tile.dds"]
    assert run(tmp_path, "--hierarchical", *args, c, b, a).stdout == result.stdout
    assert json.loads(run(tmp_path, "--hierarchical", a, b).stdout)["structural_conflicts"] == []


def test_nested_file_ancestors_also_detect_inconsistent_single_mod(tmp_path: Path) -> None:
    a = manifest(tmp_path, "A", ["ui", "ui/map"])
    b = manifest(tmp_path, "B", ["ui/map/tile.dds"])
    result = run(tmp_path, "--hierarchical", a, b)
    assert result.returncode == 0, result.stderr
    first, second = json.loads(result.stdout)["structural_conflicts"]
    assert first["path"] == "ui"
    assert first["descendants"] == {"ui/map": ["A"], "ui/map/tile.dds": ["B"]}
    assert second["path"] == "ui/map"
    assert second["descendants"] == {"ui/map/tile.dds": ["B"]}


def test_disjoint_paths_are_a_successful_report(tmp_path: Path) -> None:
    a = manifest(tmp_path, "A", ["a", "./a"])
    b = manifest(tmp_path, "B", ["b"])
    result = run(tmp_path, a, b)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["conflicts"] == []


@pytest.mark.parametrize(
    ("rule", "third", "winner", "reason"),
    [
        (None, 2, None, "rule_unknown"),
        ("higher", None, None, "missing_priority"),
        ("higher", 3, None, "tie"),
        ("higher", 2, "B", "unique_priority"),
        ("lower", 3, "A", "unique_priority"),
    ],
)
def test_only_a_unique_documented_extreme_wins(
    tmp_path: Path, rule: str | None, third: int | None, winner: str | None, reason: str
) -> None:
    a = manifest(tmp_path, "A", ["shared"], -1)
    b = manifest(tmp_path, "B", ["shared"], 3)
    c = manifest(tmp_path, "C", ["shared"], third)
    args = ["--priority", rule] if rule else []
    result = run(tmp_path, *args, c, a, b)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["priority_rule"] == rule
    assert report["priorities"] == {"A": -1, "B": 3, "C": third}
    (conflict,) = report["conflicts"]
    assert (conflict["winner"], conflict["reason"]) == (winner, reason)


@pytest.mark.parametrize(
    "bad_path",
    ["", ".", "../escape", r"x\..\a", "/x", r"\\host\x", "C:x", "x/", "x/.", "a\0b"],
)
def test_rejects_non_file_or_non_relative_paths(tmp_path: Path, bad_path: str) -> None:
    a = manifest(tmp_path, "A", ["ok"])
    b = manifest(tmp_path, "B", [bad_path])
    reject(run(tmp_path, a, b), "files")


@pytest.mark.parametrize(
    ("data", "hint"),
    [
        (b"{", "bad.json"),
        (b"\xff", "bad.json"),
        (b"[]", "manifest"),
        (b'{"mod":" ","files":["x"]}', "mod"),
        (b'{"mod":"B","files":"x"}', "files"),
        (b'{"mod":"B","files":[1]}', "files"),
        (b'{"mod":"B","files":["x"],"priority":true}', "priority"),
        (b'{"mod":"A","files":["x"]}', "duplicate"),
        (b'{"mod":"B","files":[],"files":["x"]}', "duplicate"),
    ],
)
def test_bad_manifests_fail_without_partial_reports(
    tmp_path: Path, data: bytes, hint: str
) -> None:
    a = manifest(tmp_path, "A", ["x"])
    bad = tmp_path / "bad.json"
    bad.write_bytes(data)
    reject(run(tmp_path, a, bad), hint)


def test_missing_manifest_is_an_input_error(tmp_path: Path) -> None:
    a = manifest(tmp_path, "A", ["x"])
    reject(run(tmp_path, a, tmp_path / "missing.json"), "missing.json")
