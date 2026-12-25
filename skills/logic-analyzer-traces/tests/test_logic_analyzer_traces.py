"""Exercise sample-based timing on normalized, offline transition lists."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/logic_analyzer_traces.py"
SAMPLE = (ROOT / "assets/edges.csv").read_bytes()


def run_cli(
    cwd: Path, data: bytes = SAMPLE, rate: str = "1000000"
) -> subprocess.CompletedProcess[str]:
    """Run the analyzer with a declared sample rate and no output file."""
    assert SCRIPT.is_file(), f"Missing CLI: {SCRIPT}"
    path = cwd / "edges.csv"
    path.write_bytes(data)
    result = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, path, "--sample-hz", rate],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert list(cwd.iterdir()) == [path] and path.read_bytes() == data
    return result


def test_example_omits_open_intervals_and_counts_complete_rising_cycles(
    tmp_path: Path,
) -> None:
    result = run_cli(tmp_path)
    assert result.returncode == 0 and not result.stderr
    report = json.loads(result.stdout)
    assert report["edge_count"] == 5 and report["sample_hz"] == 1000000
    assert report["sample_period_s"] == pytest.approx(1e-6)
    assert report["intervals"] == [
        {"start": 3, "end": 6, "level": 1, "samples": 3, "seconds": 3e-6},
        {"start": 6, "end": 13, "level": 0, "samples": 7, "seconds": 7e-6},
        {"start": 13, "end": 17, "level": 1, "samples": 4, "seconds": 4e-6},
        {"start": 17, "end": 23, "level": 0, "samples": 6, "seconds": 6e-6},
    ]
    assert (
        report["rising_periods_samples"] == [10, 10]
        and report["mean_cycle_hz"] == 100000
    )
    assert report["one_sample_intervals"] == 0


def test_first_state_is_not_an_edge_and_one_sample_pulses_are_flagged(
    tmp_path: Path,
) -> None:
    result = run_cli(tmp_path, b"sample,level\n0,1\n8,0\n9,1\n11,0", "20")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["mean_cycle_hz"] is None and report["rising_periods_samples"] == []
    assert (
        report["one_sample_intervals"] == 1
        and report["intervals"][0]["seconds"] == 0.05
    )


def test_rate_is_total_cycles_over_elapsed_time_not_mean_of_reciprocals(
    tmp_path: Path,
) -> None:
    result = run_cli(tmp_path, b"sample,level\n0,0\n1,1\n2,0\n5,1\n7,0\n13,1", "60")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["rising_periods_samples"] == [4, 8] and report["mean_cycle_hz"] == 10


def test_no_transitions_is_not_zero_frequency(tmp_path: Path) -> None:
    result = run_cli(tmp_path, b"sample,level\n0,1")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert (
        report["edge_count"] == 0
        and report["intervals"] == []
        and report["mean_cycle_hz"] is None
    )


@pytest.mark.parametrize(
    "bad",
    [
        b"",
        b"sample,level",
        b"sec,level\n0,0",
        b"sample,level\n1,1",
        SAMPLE + b"24,1",
        SAMPLE + b"23,0",
        SAMPLE + b"22,0",
        SAMPLE + b"24,2",
        SAMPLE + b"24.5,0",
        SAMPLE + b"24,0,x",
        SAMPLE + b"25,\x00",
        SAMPLE + b"\xff",
    ],
)
def test_do_not_sort_or_fix_an_invalid_trace(tmp_path: Path, bad: bytes) -> None:
    result = run_cli(tmp_path, bad)
    assert (
        result.returncode == 2
        and not result.stdout
        and "Traceback" not in result.stderr
    )


@pytest.mark.parametrize("rate", ["0", "-1", "NaN", "0.1", "1e9"])
def test_require_positive_integer_rate(tmp_path: Path, rate: str) -> None:
    result = run_cli(tmp_path, SAMPLE, rate)
    assert (
        result.returncode == 2
        and not result.stdout
        and "Traceback" not in result.stderr
    )
