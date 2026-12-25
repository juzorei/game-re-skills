"""Check mismatch intervals and subsequent field matches at the CLI boundary."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "replay_desync.py"


def run_cli(
    cwd: Path, left: str, right: str, *args: str
) -> subprocess.CompletedProcess[str]:
    """Run from a temporary directory and verify the CLI leaves it untouched."""
    inputs = {"left.csv": left.encode(), "right.csv": right.encode()}
    for name, data in inputs.items():
        (cwd / name).write_bytes(data)
    result = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, *inputs, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert {p.name: p.read_bytes() for p in cwd.iterdir()} == inputs
    return result


def report(result: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    """Require one successful JSON response without diagnostics."""
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    return json.loads(result.stdout)


def trace(states: str) -> str:
    """Encode one letter per tick, starting at zero."""
    return "tick,state\n" + "".join(f"{i},{s}\n" for i, s in enumerate(states))


@pytest.mark.parametrize(
    ("other", "count", "ranges", "first_match"),
    [("AXCD", 1, [[1, 1]], 2), ("AXYZ", 3, [[1, 3]], None)],
)
def test_same_first_difference_can_be_transient_or_persistent(
    tmp_path: Path,
    other: str,
    count: int,
    ranges: list[list[int]],
    first_match: int | None,
) -> None:
    left, right = trace("ABCD"), trace(other)
    plain = report(run_cli(tmp_path, left, right))
    assert plain == {
        "field": "state",
        "window": [0, 3],
        "common_ticks": 4,
        "missing_ranges": {"left": [], "right": []},
        "last_match_before": 0,
        "first_observed_difference": {"tick": 1, "left": "B", "right": "X"},
        "earlier_gap": False,
    }
    detailed = report(run_cli(tmp_path, left, right, "--details"))
    assert detailed.pop("details") == {
        "mismatched_common_ticks": count,
        "mismatch_ranges": ranges,
        "first_match_after": first_match,
    }
    assert detailed == plain


def test_later_differences_do_not_replace_the_first_field_match(tmp_path: Path) -> None:
    result = run_cli(
        tmp_path,
        "tick,state,hash\n9,a,01\n10,b,x\n11,c,y\n12,d,z\n13,e,t",
        "hash,tick,state\n1,9,a\nX,10,b\ny,11,different\nZ,12,d\nt,13,e",
        "--field",
        "hash",
        "--details",
    )
    data = report(result)
    assert data["last_match_before"] is None
    assert data["first_observed_difference"] == {"tick": 9, "left": "01", "right": "1"}
    assert data["details"] == {
        "mismatched_common_ticks": 3,
        "mismatch_ranges": [[9, 10], [12, 12]],
        "first_match_after": 11,
    }


def test_shared_and_one_sided_holes_split_runs_but_never_match(tmp_path: Path) -> None:
    result = run_cli(
        tmp_path,
        "tick,state\n0,A\n1,B\n2,C\n4,D\n1000000000000,E",
        "tick,state\n0,X\n2,Y\n3,C\n4,Z\n1000000000000,W",
        "--details",
    )
    data = report(result)
    assert data["common_ticks"] == 4
    assert data["missing_ranges"] == {
        "left": [[3, 3], [5, 999999999999]],
        "right": [[1, 1], [5, 999999999999]],
    }
    assert data["details"] == {
        "mismatched_common_ticks": 4,
        "mismatch_ranges": [[0, 0], [2, 2], [4, 4], [1000000000000, 1000000000000]],
        "first_match_after": None,
    }


def test_a_match_after_a_gap_is_reported_only_at_the_observed_tick(
    tmp_path: Path,
) -> None:
    result = run_cli(
        tmp_path,
        "tick,state\n1,A\n3,B\n6,C",
        "tick,state\n1,A\n3,X\n4,B\n6,C",
        "--details",
    )
    data = report(result)
    assert data["earlier_gap"] is True
    assert data["last_match_before"] == 1
    assert data["details"]["first_match_after"] == 6


@pytest.mark.parametrize(("right", "common"), [("0,A", 1), ("1,A", 0)])
def test_no_difference_is_not_a_subsequent_match(
    tmp_path: Path, right: str, common: int
) -> None:
    data = report(run_cli(tmp_path, trace("A"), "tick,state\n" + right, "--details"))
    assert data["common_ticks"] == common
    assert data["details"] == {
        "mismatched_common_ticks": 0,
        "mismatch_ranges": [],
        "first_match_after": None,
    }


def test_invalid_tail_after_a_mismatch_still_rejects_the_export(tmp_path: Path) -> None:
    result = run_cli(tmp_path, trace("AB"), "tick,state\n0,X\n1,", "--details")
    assert result.returncode == 2
    assert result.stdout == ""
    assert "right.csv" in result.stderr and "Traceback" not in result.stderr
