"""Exercise the installed command, not a copy of its calculations."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "scripts" / "trace_lane_spans.py"
FIRST = ROOT / "assets" / "nested.json"
SECOND = ROOT / "assets" / "interleaved.json"


def run(*args):
    return subprocess.run(
        [sys.executable, "-I", "-S", "-B", TOOL, *args],
        capture_output=True, timeout=10,
    )


def report(path=FIRST):
    before = path.read_bytes()
    result = run(path)
    assert result.returncode == 0 and not result.stderr, result.stderr
    assert path.read_bytes() == before
    return json.loads(result.stdout)


def reject(*args):
    result = run(*args)
    assert result.returncode == 2 and result.stdout == b""
    assert result.stderr.startswith(b"error:") and b"Traceback" not in result.stderr


def changed(tmp_path, edit, source=FIRST):
    data = json.loads(source.read_bytes())
    edit(data)
    path = tmp_path / "edited export.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_paths_and_usage(tmp_path):
    reject()
    reject(tmp_path / "absent")
    reject(tmp_path)
    reject(FIRST, SECOND)


@pytest.mark.parametrize("content", [b"{", b"\xff", b"null", b'{"x":0,"x":1}', b"[NaN]", b"[" * 1500 + b"]" * 1500])
def test_invalid_document_is_atomic(tmp_path, content):
    path = tmp_path / "bad.json"
    path.write_bytes(content)
    reject(path)


def test_nested_and_concurrent_intervals():
    data = report()
    first, worker = data["lanes"]
    assert (first["sum_us"], first["covered_us"], first["repeated_us"]) == (40, 24, 16)
    assert [(s["name"], s["duration_us"]) for s in first["spans"]] == [
        ("Tick", 20), ("Sim", 11), ("AI", 5), ("Flip", 4)]
    assert worker["covered_us"] == 22
    assert data["wall_covered_us"] == 30 and data["ignored"] == {"M": 1}


def test_same_tid_different_pid_and_uncovered_gap():
    data = report(SECOND)
    assert [lane["covered_us"] for lane in data["lanes"]] == [3.25, 3]
    assert data["wall_covered_us"] == 4.75
    assert data["lanes"][0]["spans"][0]["end_us"] == 2.5


def test_out_of_order_complete_events_do_not_reorder_stack(tmp_path):
    extra = {"ph": "X", "pid": 7, "tid": 1, "name": "Early", "ts": 99, "dur": 2}
    data = report(changed(tmp_path, lambda d: d["traceEvents"].append(extra)))
    assert data["wall_covered_us"] == 31
    assert data["lanes"][0]["spans"][0]["name"] == "Early"


@pytest.mark.parametrize("edit", [
    lambda e: e.pop(6), lambda e: e.pop(2), lambda e: e[5].update(tid=2),
    lambda e: e[5].update(name="Sim"), lambda e: e[5].update(ts=102),
    lambda e: e[-1].update(dur=-1), lambda e: e[1].update(pid=False),
    lambda e: e[4].update(ph="b"), lambda e: e[1].pop("dur"), lambda e: e.clear(),
])
def test_invalid_or_unsupported_duration_stream(tmp_path, edit):
    reject(changed(tmp_path, lambda d: edit(d["traceEvents"])))
