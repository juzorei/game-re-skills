"""Black-box checks for paired Unity checkpoint exports."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "unity_memory_retention.py"
DEMO = ROOT / "assets" / "shop.csv"
HEADER = "context,session,series,cycle,checkpoint,cohort,live_count,live_bytes\n"
ROWS = (
    "b,c,control,0,hub,native:Mesh,3,30\n"
    "b,c,control,1,hub,native:Mesh,3,30\n"
    "b,c,control,2,hub,native:Mesh,2,20\n"
    "b,e,exercise,0,hub,native:Mesh,5,70\n"
    "b,e,exercise,1,hub,native:Mesh,1,10\n"
    "b,e,exercise,2,hub,native:Mesh,0,0\n"
)


def run_cli(cwd: Path, data: bytes | None) -> subprocess.CompletedProcess[str]:
    """Invoke the isolated CLI and check that no files changed."""
    if data is not None:
        (cwd / "series.csv").write_bytes(data)
    before = {p.name: p.read_bytes() for p in cwd.iterdir()}
    result = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, "series.csv"],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert {p.name: p.read_bytes() for p in cwd.iterdir()} == before
    return result


def report(cwd: Path, data: bytes) -> dict[str, Any]:
    """Read one successful report with no diagnostics."""
    result = run_cli(cwd, data)
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    return json.loads(result.stdout)


def test_export_distinguishes_a_continued_rise_from_a_plateau(tmp_path: Path) -> None:
    result = report(tmp_path, DEMO.read_bytes())
    assert result["format"] == "unity-retention/v1"
    assert result["context"] == "shop-dev17-win64"
    assert result["checkpoint"] == "hub-settled"
    assert result["cycles"] == [0, 1, 2, 3]
    assert result["sessions"] == {"control": "idle-1", "exercise": "shop-1"}
    textures = result["cohorts"]["native:Texture2D"]
    assert textures["live_count"] == {
        "control": {
            "values": [10, 11, 11, 11],
            "step_deltas": [1, 0, 0],
            "net_delta": 1,
        },
        "exercise": {
            "values": [10, 12, 14, 16],
            "step_deltas": [2, 2, 2],
            "net_delta": 6,
        },
        "net_over_control": 5,
    }
    assert textures["live_bytes"]["net_over_control"] == 5120
    slots = result["cohorts"]["managed:Slot"]
    assert slots["live_bytes"]["exercise"]["step_deltas"] == [256, 0, 0]
    assert slots["live_count"]["net_over_control"] == 4


def test_sort_by_cycle_not_file_order_and_preserve_signed_deltas(
    tmp_path: Path,
) -> None:
    shuffled = HEADER + "".join(reversed(ROWS.splitlines(keepends=True)))
    data = report(tmp_path, shuffled.encode("utf-8-sig"))
    mesh = data["cohorts"]["native:Mesh"]
    assert mesh["live_bytes"] == {
        "control": {"values": [30, 30, 20], "step_deltas": [0, -10], "net_delta": -10},
        "exercise": {
            "values": [70, 10, 0],
            "step_deltas": [-60, -10],
            "net_delta": -70,
        },
        "net_over_control": -60,
    }
    assert mesh["live_count"]["net_over_control"] == -4


@pytest.mark.parametrize(
    ("rows", "hint"),
    [
        (ROWS.replace("b,e", "other,e"), "context"),
        (ROWS.replace("2,hub", "2,loading"), "checkpoint"),
        (ROWS.replace("b,e", "b,c"), "session"),
        (ROWS.replace("b,e,exercise,1", "b,z,exercise,1"), "session"),
        (ROWS.replace("control", "idle"), "series"),
        (ROWS.split("b,e")[0], "series"),
        (ROWS + ROWS.splitlines(keepends=True)[0], "duplicate"),
        (ROWS.replace("exercise,2", "exercise,3"), "cycle"),
        (ROWS.replace(",1,hub", ",1000000000000,hub"), "cycle"),
        ("".join(x for x in ROWS.splitlines(True) if ",2,hub" not in x), "cycle"),
        (ROWS.replace("Mesh,0,0", "Other,0,0"), "cohort"),
        (ROWS + "b,c,control,1,hub,managed:Other,1,100\n", "cohort"),
        (ROWS.replace("Mesh,0,0", "Mesh,0,5"), "live_bytes"),
        (ROWS.replace("Mesh,1,10", "Mesh,-1,10"), "live_count"),
        (ROWS.replace("Mesh,1,10", "Mesh,1,1.5"), "live_bytes"),
        (ROWS.replace("Mesh,1,10", "Mesh,1,9223372036854775808"), "live_bytes"),
        (ROWS.replace("control,0", "control,1_0"), "cycle"),
        (ROWS.replace("hub", " "), "checkpoint"),
    ],
)
def test_rejects_unpaired_observations_and_bad_units(
    tmp_path: Path, rows: str, hint: str
) -> None:
    result = run_cli(tmp_path, (HEADER + rows).encode())
    assert result.returncode == 2 and not result.stdout
    assert "series.csv" in result.stderr and hint in result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "data",
    [
        None,
        b"",
        b"\xff",
        HEADER.encode(),
        (HEADER.replace("live_count", "live_bytes") + ROWS).encode(),
        (HEADER + ROWS + '"open').encode(),
        (HEADER + ROWS + "short,row\n").encode(),
        (HEADER + ROWS.replace("Mesh", "M\x00esh")).encode(),
    ],
)
def test_invalid_input_never_returns_partial_json(
    tmp_path: Path, data: bytes | None
) -> None:
    result = run_cli(tmp_path, data)
    assert result.returncode == 2 and not result.stdout
    assert "series.csv" in result.stderr and "Traceback" not in result.stderr
