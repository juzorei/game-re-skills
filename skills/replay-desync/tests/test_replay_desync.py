"""Black-box checks for the read-only replay CSV comparison."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "replay_desync.py"


def run_cli(cwd: Path, *args: str | Path) -> subprocess.CompletedProcess[str]:
    """Invoke only this skill's CLI, from outside the repository."""
    assert SCRIPT.is_file(), f"Missing standalone CLI: {SCRIPT}"
    return subprocess.run(
        [sys.executable, "-I", SCRIPT, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )


def compare(cwd: Path, left: str, right: str, *args: str) -> dict[str, Any]:
    """Check the success and read-only contracts on two CSV files."""
    inputs = {"left.csv": left.encode(), "right.csv": right.encode()}
    for name, data in inputs.items():
        (cwd / name).write_bytes(data)
    result = run_cli(cwd, *inputs, *args)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert {p.name: p.read_bytes() for p in cwd.iterdir()} == inputs
    return json.loads(result.stdout)


def test_earliest_shared_mismatch_is_numeric_and_survives_resync(
    tmp_path: Path,
) -> None:
    report = compare(
        tmp_path,
        '\ufefftick,hash,time\n8,"a,b",1\n9,01,2\n10,b,3\n11,c,4\n12,d,5',
        'hash,tick\n"a,b",8\n1,9\nx,10\nc,11\ne,12',
        "--field",
        "hash",
    )
    assert report["field"] == "hash"
    assert report["common_ticks"] == 5
    assert report["last_match_before"] == 8
    assert report["first_observed_difference"] == {
        "tick": 9,
        "left": "01",
        "right": "1",
    }
    assert report["earlier_gap"] is False
    assert report["missing_ranges"] == {"left": [], "right": []}


def test_one_sided_ticks_are_not_state_differences(tmp_path: Path) -> None:
    report = compare(
        tmp_path, "tick,state\n1,a\n2,b\n4,d", "tick,state\n2,b\n3,c\n4,d\n5,e"
    )
    assert report["common_ticks"] == 2
    assert report["first_observed_difference"] is None
    assert report["earlier_gap"] is None
    assert report["missing_ranges"] == {"left": [[3, 3], [5, 5]], "right": [[1, 1]]}


def test_shared_hole_is_not_evidence_of_agreement(tmp_path: Path) -> None:
    report = compare(
        tmp_path,
        "tick,state\n0,a\n1000000000000,b",
        "tick,state\n0,a\n1000000000000,c",
    )
    assert report["first_observed_difference"]["tick"] == 1000000000000
    assert report["earlier_gap"] is True
    assert report["missing_ranges"] == {
        "left": [[1, 999999999999]],
        "right": [[1, 999999999999]],
    }


def test_later_missing_tail_does_not_obscure_first_tick(tmp_path: Path) -> None:
    report = compare(tmp_path, "tick,state\n7,a\n8,b", "tick,state\n7,b")
    assert report["first_observed_difference"]["tick"] == 7
    assert report["last_match_before"] is None
    assert report["earlier_gap"] is False
    assert report["missing_ranges"]["right"] == [[8, 8]]


def test_no_shared_tick_is_not_a_match(tmp_path: Path) -> None:
    report = compare(tmp_path, "tick,state\n1,a", "tick,state\n2,b")
    assert report["common_ticks"] == 0
    assert report["first_observed_difference"] is None
    assert report["last_match_before"] is None
    assert report["missing_ranges"] == {"left": [[2, 2]], "right": [[1, 1]]}


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"tick,state\n",
        b"frame,state\n0,a",
        b"tick,other\n0,a",
        b"tick,state,state\n0,a,b",
        b"tick,,state\n0,1,a",
        b"tick,state\n0,a,x",
        b"tick,state\n0",
        b"tick,state\n0,  ",
        b"tick,state\n0,a\n00,b",
        b"tick,state\n2,a\n1,b",
        b"tick,state\n-1,a",
        b"tick,state\n1.0,a",
        b"tick,state\n1_0,a",
        b"tick,state\n,a",
        b'tick,state\n0,"open',
        b"tick,state\n0,a\x00b",
        b"tick,state\n0,\xff",
        None,
    ],
)
def test_invalid_log_never_returns_a_partial_report(
    tmp_path: Path, data: bytes | None
) -> None:
    (tmp_path / "left.csv").write_bytes(b"tick,state\n0,x")
    if data is not None:
        (tmp_path / "bad.csv").write_bytes(data)
    result = run_cli(tmp_path, "left.csv", "bad.csv")
    assert result.returncode == 2 and result.stdout == ""
    assert "bad.csv" in result.stderr and "Traceback" not in result.stderr


def test_tick_cannot_be_the_state_field(tmp_path: Path) -> None:
    (tmp_path / "log.csv").write_bytes(b"tick,state\n1,a")
    result = run_cli(tmp_path, "log.csv", "log.csv", "--field", "tick")
    assert result.returncode == 2 and result.stdout == ""
    assert "tick" in result.stderr and "Traceback" not in result.stderr


def test_bundled_example_keeps_the_gap_before_the_mismatch(tmp_path: Path) -> None:
    assets = ROOT / "assets"
    result = run_cli(tmp_path, assets / "left.csv", assets / "right.csv")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["common_ticks"] == 2 and report["last_match_before"] == 40
    assert report["first_observed_difference"] == {
        "tick": 42,
        "left": "A2",
        "right": "B2",
    }
    assert report["earlier_gap"] is True
    assert report["missing_ranges"] == {"left": [], "right": [[41, 41]]}
