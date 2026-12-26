"""Exercise the installed command, not a copy of its calculations."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "scripts" / "gc_pause_slots.py"
FIRST = ROOT / "assets" / "collections.json"
SECOND = ROOT / "assets" / "split.json"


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


def test_budget_applies_to_slots_not_collections():
    data = report()
    assert (data["positive_slots"], data["total_ticks"], data["over_budget"]) == (4, 210000, 1)
    assert data["peak"] == {"index": 16, "slot": 2, "ticks": 90000, "ms": 9}
    assert [row["index"] for row in data["collections"]] == [14, 15, 16]
    assert data["collections"][2]["total_ticks"] == 120000
    assert sum(g["total_ticks"] for g in data["by_generation"]) == 210000


def test_zero_slots_and_split_pause(tmp_path):
    data = report(SECOND)
    assert data["over_budget"] == 0 and data["total_ticks"] == 50000
    assert data["positive_slots"] == 2 and data["zero_slots"] == 2
    assert data["collections"][1]["positive_slots"] == 0
    zeros = report(changed(tmp_path, lambda d: d["collections"].pop(0), SECOND))
    assert zeros["peak"] is None and zeros["total_ticks"] == 0


def test_one_tick_excess_and_tie_break(tmp_path):
    data = report(changed(tmp_path, lambda d: d["collections"][0].update(pause_ticks=[50001, 90000])))
    assert data["over_budget"] == 3 and data["peak"]["index"] == 14
    assert data["collections"][0]["total_ticks"] == 140001


@pytest.mark.parametrize("edit", [
    lambda d: d.update(budget_ticks=0), lambda d: d.update(profile="nettrace"),
    lambda d: d["collections"][0].update(index=15), lambda d: d["collections"][0].update(index=0),
    lambda d: d["collections"][0].update(generation=3), lambda d: d["collections"][0].update(concurrent=1),
    lambda d: d["collections"][1].update(pause_ticks=[9, -1]), lambda d: d["collections"][0].update(pause_ticks=[1,2,3]),
    lambda d: d["collections"][0].update(pause_ticks=[True]), lambda d: d.update(collections=[]),
])
def test_invalid_collection_metadata(tmp_path, edit):
    reject(changed(tmp_path, edit))
