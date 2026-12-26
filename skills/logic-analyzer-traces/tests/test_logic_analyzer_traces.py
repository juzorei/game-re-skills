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


def run_export(cwd: Path, data: bytes, *args: str) -> subprocess.CompletedProcess[str]:
    path = cwd / "digital.csv"
    path.write_bytes(data)
    result = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, path, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert list(cwd.iterdir()) == [path] and path.read_bytes() == data
    return result


SALEAE = ("--format", "saleae", "--channel", "Channel 0")


def test_saleae_ignores_other_channel_rows_and_both_open_ends(tmp_path: Path) -> None:
    data = (ROOT / "assets" / "saleae-digital.csv").read_bytes()
    result = run_export(tmp_path, data, *SALEAE)
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    report = json.loads(result.stdout)
    assert report["channel"] == "Channel 0" and report["time_unit"] == "s"
    assert "sample_hz" not in report and "one_sample_intervals" not in report
    assert report["initial"] == {"time_s": "-0.000005", "level": 0}
    assert report["last_observation"] == {"time_s": "0.000021", "level": 1}
    assert report["first_edge_s"] == "-0.000002" and report["last_edge_s"] == "0.000018"
    assert report["edge_count"] == 5
    assert report["intervals"] == [
        {
            "start_s": "-0.000002",
            "end_s": "0.000001",
            "level": 1,
            "seconds": "0.000003",
        },
        {"start_s": "0.000001", "end_s": "0.000008", "level": 0, "seconds": "0.000007"},
        {"start_s": "0.000008", "end_s": "0.000012", "level": 1, "seconds": "0.000004"},
        {"start_s": "0.000012", "end_s": "0.000018", "level": 0, "seconds": "0.000006"},
    ]
    assert report["rising_periods_s"] == ["0.000010", "0.000010"]
    assert report["mean_cycle_hz"] == 100000


def test_saleae_channel_selection_is_by_name_not_column_position(
    tmp_path: Path,
) -> None:
    data = (ROOT / "assets" / "saleae-digital.csv").read_bytes()
    result = run_export(tmp_path, data, "--format", "saleae", "--channel", "Channel 1")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["channel"] == "Channel 1" and report["edge_count"] == 3
    assert report["rising_periods_s"] == [] and report["mean_cycle_hz"] is None
    assert [item["seconds"] for item in report["intervals"]] == ["0.000004", "0.000008"]


def test_saleae_subtracts_exact_seconds_before_computing_mean_rate(
    tmp_path: Path,
) -> None:
    data = (
        '\ufeffTime [s],"CLK, A"\r\n'
        "123456789012345678.000000000000000000,0\r\n"
        "123456789012345678.000000000000000001,1\r\n"
        "123456789012345678.000000000000000002,0\r\n"
        "123456789012345678.000000000000000005,1\r\n"
        "123456789012345678.000000000000000006,0\r\n"
        "123456789012345678.000000000000000013,1"
    ).encode()
    result = run_export(tmp_path, data, "--format", "saleae", "--channel", "CLK, A")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["intervals"][0]["seconds"] == "0.000000000000000001"
    assert report["rising_periods_s"] == [
        "0.000000000000000004",
        "0.000000000000000008",
    ]
    assert report["mean_cycle_hz"] == pytest.approx(2 / 12e-18)


@pytest.mark.parametrize(
    ("rows", "edges"),
    [
        (b"0,1,0", 0),
        (b"0,1,0\n1,1,1\n2,1,1", 0),
        (b"0,1,0\n1,0,1\n2,0,0", 1),
    ],
)
def test_saleae_first_state_and_unchanged_end_are_not_edges(
    tmp_path: Path, rows: bytes, edges: int
) -> None:
    result = run_export(tmp_path, b"Time [s],Channel 0,aux\n" + rows, *SALEAE)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["edge_count"] == edges and report["intervals"] == []
    assert report["first_edge_s"] == report["last_edge_s"] == ("1" if edges else None)
    assert report["rising_periods_s"] == [] and report["mean_cycle_hz"] is None


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\xff",
        b"Time [s],Channel 0\n",
        b"Time [ms],Channel 0\n0,0",
        b"Time [s],Channel 1\n0,0",
        b"Time [s],Channel 0,Channel 0\n0,0,0",
        b"Time [s],Channel 0,\n0,0,0",
        b"Time [s],Channel 0,aux\n0,0,x",
        b"Time [s],Channel 0\n0,0\n1,2",
        b"Time [s],Channel 0\n0,1\n1,0,0",
        b"Time [s],Channel 0\n0,0\n1",
        b'Time [s],Channel 0\n0,0\n1,"0',
        b"Time [s],Channel 0\n0.000,0\n0,1",
        b"Time [s],Channel 0\n1,0\n0.999,0",
        b"Time [s],Channel 0\nNaN,0",
        b"Time [s],Channel 0\nInf,0",
        b"Time [s],Channel 0\n0,0\n0.0000000000000000001,1",
        b"Time [s],Channel 0\n0,0\n1e999999,1",
        b"Time [s],Channel 0\n0,0\n1_0,1",
    ],
)
def test_saleae_invalid_export_has_no_partial_timeline(
    tmp_path: Path, data: bytes
) -> None:
    result = run_export(tmp_path, data, *SALEAE)
    assert result.returncode == 2 and not result.stdout
    assert "digital.csv" in result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize(
    ("flags", "hint"),
    [
        (("--format", "saleae"), "--channel"),
        (("--format", "normalized") + SALEAE, "--format"),
        (SALEAE + ("--channel", "Channel 0"), "--channel"),
        (SALEAE + ("--sample-hz", "1000000"), "--sample-hz"),
        (("--format", "saleae", "--channel", "Time [s]"), "channel"),
        (("--channel", "Channel 0", "--sample-hz", "1000000"), "--channel"),
        ((), "--sample-hz"),
    ],
)
def test_time_bases_cannot_be_guessed_or_combined(
    tmp_path: Path, flags: tuple[str, ...], hint: str
) -> None:
    result = run_export(tmp_path, b"Time [s],Channel 0\n0,0\n1,1", *flags)
    assert result.returncode == 2 and not result.stdout
    assert hint in result.stderr and "Traceback" not in result.stderr
