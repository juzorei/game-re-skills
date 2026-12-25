"""Test positional byte comparisons through the standalone CLI."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "binary_change_map.py"


def run_cli(cwd: Path, *args: str | Path) -> subprocess.CompletedProcess[str]:
    """Invoke only the helper, never the files under comparison."""
    assert SCRIPT.is_file(), f"Missing standalone CLI: {SCRIPT}"
    return subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )


def compare(
    cwd: Path, before: bytes, after: bytes, control: bytes | None = None
) -> dict[str, Any]:
    """Compare raw files from another directory and check for side effects."""
    files = {"before.dat": before, "after.dat": after}
    args = list(files)
    if control is not None:
        files["idle.dat"] = control
        args.extend(["--control", "idle.dat"])
    for name, data in files.items():
        (cwd / name).write_bytes(data)
    result = run_cli(cwd, *args)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert {p.name: p.read_bytes() for p in cwd.iterdir()} == files
    return json.loads(result.stdout)


def test_example_splits_a_run_on_partial_control_overlap(tmp_path: Path) -> None:
    assets = ROOT / "assets"
    result = run_cli(
        tmp_path,
        assets / "before.dat",
        assets / "after.dat",
        "--control",
        assets / "idle.dat",
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["before_size"] == report["control_size"] == 8
    assert report["after_size"] == 10
    assert report["changed"] == [[1, 4], [7, 8]]
    assert report["control_changes"] == [[2, 3], [5, 6]]
    assert report["candidates"] == [[1, 2], [3, 4], [7, 8]]
    assert report["ambiguous"] == [[2, 3]]
    assert report["uncontrolled"] == []
    assert report["tail"] == {"only_in": "after", "range": [8, 10]}
    assert report["control_tail"] is None


def test_middle_insertion_is_not_realigned_or_reported_as_an_edit(
    tmp_path: Path,
) -> None:
    report = compare(tmp_path, b"ABCD", b"AXBCD")
    assert report["comparison"] == "same_offset"
    assert report["changed"] == report["candidates"] == [[1, 4]]
    assert report["tail"] == {"only_in": "after", "range": [4, 5]}
    assert report["control_size"] is None
    assert report["ambiguous"] == report["control_changes"] == []


def test_short_control_cannot_clear_untested_offsets(tmp_path: Path) -> None:
    report = compare(tmp_path, b"abcdef", b"ABCD", b"aX")
    assert report["changed"] == [[0, 4]]
    assert report["candidates"] == [[0, 1]]
    assert report["ambiguous"] == [[1, 2]]
    assert report["uncontrolled"] == [[2, 4]]
    assert report["tail"] == {"only_in": "before", "range": [4, 6]}
    assert report["control_tail"] == {"only_in": "before", "range": [2, 6]}


def test_control_is_compared_to_baseline_beyond_after_eof(tmp_path: Path) -> None:
    report = compare(tmp_path, b"ABCD", b"A", b"ABcde")
    assert report["changed"] == []
    assert report["control_changes"] == [[2, 4]]
    assert report["control_tail"] == {"only_in": "control", "range": [4, 5]}


def test_empty_control_is_not_an_absent_control(tmp_path: Path) -> None:
    report = compare(tmp_path, b"\xff", b"\x00", b"")
    assert report["control_size"] == 0
    assert report["uncontrolled"] == [[0, 1]]
    assert report["candidates"] == report["ambiguous"] == []


@pytest.mark.parametrize("data", [b"", b"\x00\xff\x00"])
def test_identical_files_have_neither_ranges_nor_tail(
    tmp_path: Path, data: bytes
) -> None:
    report = compare(tmp_path, data, data, data)
    assert report["changed"] == report["control_changes"] == []
    assert report["tail"] is report["control_tail"] is None


def test_pure_growth_is_not_a_replacement(tmp_path: Path) -> None:
    report = compare(tmp_path, b"", b"\x00\x00")
    assert report["changed"] == []
    assert report["tail"] == {"only_in": "after", "range": [0, 2]}


def test_contiguous_range_crosses_a_read_boundary(tmp_path: Path) -> None:
    before = bytes(65540)
    after = bytes(65534) + b"\xff\x01\x02\x00\x00\xff"
    report = compare(tmp_path, before, after, before)
    assert report["changed"] == report["candidates"] == [[65534, 65537], [65539, 65540]]


def test_fragmented_map_is_rejected_instead_of_silently_truncated(
    tmp_path: Path,
) -> None:
    (tmp_path / "before").write_bytes(bytes(200002))
    (tmp_path / "after").write_bytes(b"\0\1" * 100001)
    result = run_cli(tmp_path, "before", "after")
    assert result.returncode == 2 and not result.stdout
    assert "ranges" in result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize("bad", ["absent.dat", "."])
def test_bad_control_produces_no_partial_report(tmp_path: Path, bad: str) -> None:
    (tmp_path / "good").write_bytes(b"x")
    result = run_cli(tmp_path, "good", "good", "--control", bad)
    assert result.returncode == 2 and not result.stdout
    assert bad in result.stderr and "Traceback" not in result.stderr
