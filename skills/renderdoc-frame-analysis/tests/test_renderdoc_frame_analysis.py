"""Exercise normalized event history and per-event state, never a live capture."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "renderdoc_frame_analysis.py"
HISTORY = (ROOT / "assets/history.csv").read_text(encoding="utf-8")
PIPELINE = (ROOT / "assets/pipeline.csv").read_text(encoding="utf-8")


def run_cli(
    cwd: Path, history: str = HISTORY, pipeline: str = PIPELINE
) -> subprocess.CompletedProcess[str]:
    """Use temporary copies and check that neither file is changed."""
    assert SCRIPT.is_file(), f"Missing CLI: {SCRIPT}"
    files = {"history.csv": history.encode(), "pipeline.csv": pipeline.encode()}
    for name, data in files.items():
        (cwd / name).write_bytes(data)
    result = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, *files],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert {p.name: p.read_bytes() for p in cwd.iterdir()} == files
    return result


def test_sample_last_change_is_not_last_passed_draw(tmp_path: Path) -> None:
    result = run_cli(tmp_path)
    assert result.returncode == 0 and not result.stderr
    report = json.loads(result.stdout)
    assert report["pixel"] == {
        "capture": "frame07",
        "target": "ColorA",
        "mip": 0,
        "slice": 0,
        "sample": 0,
        "x": 16,
        "y": 9,
    }
    assert report["last_change_event"] == 20
    rows = report["events"]
    assert [(r["event"], r["status"], r["changed"]) for r in rows] == [
        (20, "passed", True),
        (25, "failed", False),
        (33, "passed", False),
    ]
    assert rows[1]["state"]["depth_compare"] == "LESS"
    assert rows[2]["state"]["write_mask"] == "none"
    assert not any(r["gap_before"] for r in rows)


def test_unknown_state_and_discontinuity_are_explicit(tmp_path: Path) -> None:
    history = HISTORY.replace(
        "25,ff0000ff,ff0000ff,failed", "25,00ff00ff,00ff00ff,unknown"
    )
    pipeline = "\n".join(PIPELINE.splitlines()[:2])
    result = run_cli(tmp_path, history, pipeline)
    assert result.returncode == 0, result.stderr
    rows = json.loads(result.stdout)["events"]
    assert rows[1]["state"] is None and rows[1]["status"] == "unknown"
    assert [row["gap_before"] for row in rows] == [False, True, True]


def test_case_of_color_hex_is_not_a_difference(tmp_path: Path) -> None:
    result = run_cli(
        tmp_path, HISTORY.replace("000000ff,ff0000ff", "FF0000FF,ff0000ff")
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["last_change_event"] is None


@pytest.mark.parametrize(
    "history",
    [
        "",
        HISTORY.splitlines()[0],
        HISTORY.replace(",25,", ",20,"),
        HISTORY.replace(",25,", ",40,"),
        HISTORY.replace(",9,25,", ",8,25,"),
        HISTORY.replace(",0,16,9,25", ",1,16,9,25"),
        HISTORY.replace("000000ff", "nan"),
        HISTORY.replace("passed", "maybe"),
        HISTORY.replace("ff0000ff,ff0000ff,failed", "ff0000ff,00ff00ff,failed"),
        HISTORY.replace("ColorA", "x\x00"),
        HISTORY + "bad\n",
        HISTORY.replace("mip,slice", "mip,mip"),
    ],
)
def test_incomparable_or_invalid_history_has_no_report(
    tmp_path: Path, history: str
) -> None:
    result = run_cli(tmp_path, history)
    assert result.returncode == 2 and not result.stdout
    assert "history.csv" in result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "pipeline",
    [
        PIPELINE.replace("frame07", "frame08"),
        PIPELINE.replace("ColorA", "ColorB"),
        PIPELINE.replace(",0,0,25,", ",0,1,25,"),
        PIPELINE.replace(",25,", ",20,"),
        PIPELINE.replace("LESS", ""),
        PIPELINE + "bad\n",
        "<html>raw export</html>",
    ],
)
def test_bad_state_is_not_silently_joined(tmp_path: Path, pipeline: str) -> None:
    result = run_cli(tmp_path, HISTORY, pipeline)
    assert result.returncode == 2 and not result.stdout
    assert "pipeline.csv" in result.stderr and "Traceback" not in result.stderr
