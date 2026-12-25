"""Check the offline frame-time CLI through its public process interface."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "frame_time_regression.py"
HEADER = "scene,profile,frame_ms\n"


def run(cwd: Path, *args: str | Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", SCRIPT, *args],
        cwd=cwd,
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )


def capture(path: Path, rows: str) -> Path:
    path.write_text(HEADER + rows, encoding="utf-8-sig")
    return path


def reject(result: subprocess.CompletedProcess[str], hint: str) -> None:
    assert result.returncode == 2
    assert not result.stdout
    assert "Traceback" not in result.stderr
    assert "error:" in result.stderr and hint in result.stderr


def test_demo_separates_tail_from_typical_frames(tmp_path: Path) -> None:
    baseline = SKILL / "assets" / "baseline.csv"
    candidate = SKILL / "assets" / "candidate.csv"
    result = run(tmp_path, baseline, candidate, "--budget-ms", "16")
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    report = json.loads(result.stdout)
    assert (report["scene"], report["profile"]) == ("harbor", "high")
    assert report["budget_ms"] == 16
    assert report["baseline"] == {
        "frames": 20,
        "median_ms": 12,
        "p95_ms": 16,
        "p99_ms": 20,
        "over_budget": 1,
        "over_budget_fraction": 0.05,
    }
    assert report["candidate"] == {
        "frames": 20,
        "median_ms": 12,
        "p95_ms": 24,
        "p99_ms": 42,
        "over_budget": 2,
        "over_budget_fraction": 0.1,
    }
    assert report["delta"] == {
        "median_ms": 0,
        "p95_ms": 8,
        "p99_ms": 22,
        "over_budget_pp": 5,
    }


def test_unsorted_unequal_samples_use_nearest_rank_and_strict_budget(
    tmp_path: Path,
) -> None:
    a = capture(tmp_path / "a.csv", "s,p,40\ns,p,10\ns,p,30\ns,p,20\n")
    b = tmp_path / "b.csv"
    b.write_text(
        "frame_ms,scene,profile\n" + "".join(f"{t},s,p\n" for t in range(100, 0, -1)),
        encoding="utf-8",
    )
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    result = run(tmp_path, a, b, "--budget-ms", "30")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["baseline"]["median_ms"] == 25
    assert report["baseline"]["over_budget_fraction"] == 0.25
    assert report["candidate"]["median_ms"] == 50.5
    assert report["candidate"]["p95_ms"] == 95
    assert report["candidate"]["p99_ms"] == 99
    assert report["candidate"]["over_budget_fraction"] == 0.7
    assert report["delta"]["over_budget_pp"] == pytest.approx(45)
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


def test_default_budget_odd_median_and_negative_delta(tmp_path: Path) -> None:
    a = capture(tmp_path / "a.csv", "s,p,17\ns,p,10\ns,p,18\n")
    b = capture(tmp_path / "b.csv", "s,p,16.5\n")
    result = run(tmp_path, a, b)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["budget_ms"] == pytest.approx(1000 / 60)
    assert report["baseline"]["over_budget"] == 2
    assert report["candidate"]["over_budget"] == 0
    assert report["delta"]["median_ms"] == -0.5
    assert report["delta"]["p99_ms"] == -1.5


@pytest.mark.parametrize("value", ["nan", "inf", "1e999", "0", "-1", "bad", ""])
def test_nonphysical_frames_are_not_silently_dropped(
    tmp_path: Path, value: str
) -> None:
    a = capture(tmp_path / "a.csv", "s,p,10\n")
    b = capture(tmp_path / "b.csv", f"s,p,11\ns,p,{value}\n")
    reject(run(tmp_path, a, b), "frame_ms")


@pytest.mark.parametrize("value", ["nan", "inf", "0", "-1", "bad"])
def test_rejects_invalid_budget(tmp_path: Path, value: str) -> None:
    a = capture(tmp_path / "a.csv", "s,p,10\n")
    reject(run(tmp_path, a, a, "--budget-ms", value), "budget-ms")


@pytest.mark.parametrize(
    ("rows", "hint"),
    [
        ("other,p,11\n", "scene"),
        ("s,other,11\n", "profile"),
        ("s,p,11\nother,p,11\n", "scene"),
        ("s,p,11\ns,other,11\n", "profile"),
        (" ,p,11\n", "scene"),
        ("s,,11\n", "profile"),
    ],
)
def test_prevents_mixed_or_incomparable_runs(
    tmp_path: Path, rows: str, hint: str
) -> None:
    a = capture(tmp_path / "a.csv", "s,p,10\n")
    b = capture(tmp_path / "b.csv", rows)
    reject(run(tmp_path, a, b), hint)


@pytest.mark.parametrize(
    "bad",
    [
        b"",
        b"\xff",
        b"frame_ms\n10\n",
        b"scene,profile,frame_ms\n",
        b"scene,profile,frame_ms,frame_ms\ns,p,1,2\n",
        b"scene,profile,frame_ms\ns,p\n",
        b"scene,profile,frame_ms\ns,p,2,3\n",
        b'scene,profile,frame_ms\ns,p,"12\n',
    ],
)
def test_broken_csv_identifies_the_input(tmp_path: Path, bad: bytes) -> None:
    a = capture(tmp_path / "a.csv", "s,p,10\n")
    b = tmp_path / "broken.csv"
    b.write_bytes(bad)
    reject(run(tmp_path, b, a), "broken.csv")


def test_missing_capture_is_an_input_error(tmp_path: Path) -> None:
    a = capture(tmp_path / "a.csv", "s,p,10\n")
    reject(run(tmp_path, a, tmp_path / "missing.csv"), "missing.csv")
