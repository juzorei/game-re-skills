"""Exercise the standalone observation CLI from outside the skill directory."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "behavior_state_machine.py"
HEADER = b"run,tick,state,event\n"


def run_cli(cwd: Path, *args: Path) -> subprocess.CompletedProcess[str]:
    assert SCRIPT.is_file(), f"Missing standalone CLI: {SCRIPT}"
    return subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, *args],
        cwd=cwd, capture_output=True, text=True, timeout=10, check=False,
    )


def test_door_example_counts_edges_and_exposes_both_outcomes(tmp_path: Path) -> None:
    result = run_cli(tmp_path, ROOT / "assets" / "door.csv")
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    report = json.loads(result.stdout)
    assert report["observations"] == 10 and report["runs"] == 2
    assert report["states"] == ["closed", "open", "opening"]
    assert report["gaps"] == [{"run": "B", "first_missing": 2, "last_missing": 2}]
    assert [
        (e["from"], e["event"], e["to"], e["count"], e["first"])
        for e in report["transitions"]
    ] == [
        ("closed", "use", "closed", 1, {"run": "B", "tick": 1}),
        ("closed", "use", "opening", 2, {"run": "A", "tick": 1}),
        ("open", "close", "closed", 2, {"run": "A", "tick": 4}),
        ("open", "wait", "open", 1, {"run": "A", "tick": 3}),
        ("opening", "finish", "open", 1, {"run": "A", "tick": 2}),
    ]
    assert report["contradictions"] == [
        {"from": "closed", "event": "use", "targets": ["closed", "opening"]}
    ]


def test_interleaved_runs_and_separate_events_preserve_labels(tmp_path: Path) -> None:
    path = tmp_path / "trace.csv"
    contents = (
        '\ufeffevent,state,run,tick\r\nreset,01,a,7\r\nreset,01,b,8\r\n'
        '"tap, twice",火,a,8\r\ntap,1,b,9\r\nreset,idle,c,11'
    ).encode()
    path.write_bytes(contents)
    result = run_cli(tmp_path, path)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["states"] == ["01", "1", "idle", "火"]
    assert report["contradictions"] == [] and report["gaps"] == []
    assert [(e["from"], e["event"], e["to"]) for e in report["transitions"]] == [
        ("01", "tap", "1"), ("01", "tap, twice", "火"),
    ]
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == {"trace.csv": contents}


def test_no_adjacent_ticks_means_no_inferred_edges(tmp_path: Path) -> None:
    path = tmp_path / "sparse.csv"
    path.write_bytes(HEADER + b"x,0,idle,reset\nx,1000000000000,done,finish\ny,1,idle,reset")
    result = run_cli(tmp_path, path)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["transitions"] == report["contradictions"] == []
    assert report["gaps"] == [{"run": "x", "first_missing": 1, "last_missing": 999999999999}]


@pytest.mark.parametrize("contents", [
    None,
    b"",
    HEADER,
    b"run,tick,state,state\na,1,idle,reset",
    b"run,tick,state,event,actor\na,1,idle,reset,A",
    b"run,tick,state\na,1,idle",
    HEADER + b"a,1,idle",
    HEADER + b"a,1,idle,reset,extra",
    HEADER + b" ,1,idle,reset",
    HEADER + b"a,1,,reset",
    HEADER + b"a,1,idle, ",
    HEADER + b"a,1,idle,reset\na,2,open,use\na,02,idle,close",
    HEADER + b"a,5,idle,reset\nb,1,idle,reset\na,4,open,use",
    HEADER + b"a,-1,idle,reset",
    HEADER + b"a,1_0,idle,reset",
    HEADER + b"a,1.2,idle,reset",
    HEADER + b"a,1,idle,\x00",
    HEADER + b'a,1,idle,"unfinished',
    HEADER + b"a,1,idle,\xff",
])
def test_bad_input_reports_path_and_never_emits_partial_json(
    tmp_path: Path, contents: bytes | None,
) -> None:
    path = tmp_path / "bad.csv"
    if contents is not None:
        path.write_bytes(contents)
    result = run_cli(tmp_path, path)
    assert result.returncode == 2 and not result.stdout
    assert "bad.csv" in result.stderr and "Traceback" not in result.stderr
