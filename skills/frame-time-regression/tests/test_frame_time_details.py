"""Exercise chronological frame diagnostics through the standalone CLI."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "frame_time_regression.py"


def run_cli(
    cwd: Path, baseline: list[float], candidate: list[float], *args: str
) -> subprocess.CompletedProcess[str]:
    """Compare two synthetic captures from outside the skill directory."""
    inputs = {
        name: (
            "scene,profile,frame_ms\n" + "".join(f"s,p,{ms}\n" for ms in frames)
        ).encode()
        for name, frames in (("baseline.csv", baseline), ("candidate.csv", candidate))
    }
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


def test_details_reveal_a_spike_hidden_by_unchanged_p99(tmp_path: Path) -> None:
    baseline = [12.0] * 99 + [20.0]
    candidate = [12.0] * 99 + [250.0]
    args = ("--budget-ms", "16")
    plain = report(run_cli(tmp_path, baseline, candidate, *args))
    summary = {
        "frames": 100,
        "median_ms": 12,
        "p95_ms": 12,
        "p99_ms": 12,
        "over_budget": 1,
        "over_budget_fraction": 0.01,
    }
    assert plain == {
        "scene": "s",
        "profile": "p",
        "budget_ms": 16,
        "baseline": summary,
        "candidate": summary,
        "delta": {"median_ms": 0, "p95_ms": 0, "p99_ms": 0, "over_budget_pp": 0},
    }
    detailed = report(run_cli(tmp_path, baseline, candidate, *args, "--details"))
    details = detailed.pop("details")
    assert detailed == plain
    assert details["baseline"]["max_ms"] == 20
    assert details["baseline"]["total_excess_ms"] == 4
    assert details["candidate"]["max_ms"] == 250
    assert details["candidate"]["max_frame"] == 100
    assert details["candidate"]["total_excess_ms"] == 234


def test_runs_follow_input_order_and_equal_budget_ends_a_run(tmp_path: Path) -> None:
    frames = [21.5, 30, 16, 30, 10, 17, 19.5]
    result = run_cli(tmp_path, frames, [16], "--details", "--budget-ms", "16")
    details = report(result)["details"]
    assert details["baseline"] == {
        "max_ms": 30,
        "max_frame": 2,
        "total_excess_ms": 38,
        "over_budget_runs": [
            {"start_frame": 1, "end_frame": 2, "duration_ms": 51.5, "excess_ms": 19.5},
            {"start_frame": 4, "end_frame": 4, "duration_ms": 30, "excess_ms": 14},
            {"start_frame": 6, "end_frame": 7, "duration_ms": 36.5, "excess_ms": 4.5},
        ],
    }
    assert details["candidate"] == {
        "max_ms": 16,
        "max_frame": 1,
        "total_excess_ms": 0,
        "over_budget_runs": [],
    }


def test_excess_uses_the_unrounded_default_budget(tmp_path: Path) -> None:
    details = report(run_cli(tmp_path, [12], [17, 17], "--details"))["details"]
    assert details["candidate"]["total_excess_ms"] == pytest.approx(2 / 3)
    assert details["baseline"]["over_budget_runs"] == []


@pytest.mark.parametrize(
    ("frames", "budget"),
    [
        pytest.param([1e308, 1e308], "9e307", id="run-duration"),
        pytest.param([1e308, 1, 1e308], "16", id="excess-across-runs"),
    ],
)
def test_only_details_rejects_overflow_without_partial_json(
    tmp_path: Path, frames: list[float], budget: str
) -> None:
    args = ("--budget-ms", budget)
    assert (
        report(run_cli(tmp_path, [12], frames, *args))["candidate"]["p99_ms"] == 1e308
    )
    result = run_cli(tmp_path, [12], frames, *args, "--details")
    assert result.returncode == 2
    assert result.stdout == ""
    assert "overflow" in result.stderr.lower()
    assert "Traceback" not in result.stderr
