"""Exercise the installed command, not a copy of its calculations."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "scripts" / "load_ready_path.py"
FIRST = ROOT / "assets" / "scene.json"
SECOND = ROOT / "assets" / "late.json"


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


def test_target_ancestry_and_parallel_waits():
    data = report()
    assert data["excluded"] == ["Icons"] and data["elapsed_us"] == 61
    # [100,150) and [151,161); the unrelated Icons task cannot fill the gap.
    assert (data["work_us"], data["covered_us"], data["peak_parallel"]) == (103, 60, 2)
    assert data["idle_us"] == 1
    # Music does 48 us of work versus 10 + 35, but finishes 2 us earlier.
    assert data["work_path"] == ["Music", "Upload"] and data["work_path_us"] == 58
    assert data["finish_path"] == ["Index", "Mesh", "Upload"]
    tasks = {t["id"]: t for t in data["tasks"]}
    assert (tasks["Mesh"]["blocked_us"], tasks["Mesh"]["ready_wait_us"]) == (8, 5)
    assert tasks["Upload"]["ready_wait_us"] == 1
    assert sum(tasks[k]["duration_us"] + tasks[k]["ready_wait_us"] + tasks[k]["submission_gap_us"]
               for k in data["finish_path"]) == data["elapsed_us"]


def test_last_finisher_is_not_longest_work_chain():
    data = report(SECOND)
    assert data["work_path"] == ["Atlas", "Ready"] and data["work_path_us"] == 25
    assert data["finish_path"] == ["Late", "Ready"]
    assert data["idle_us"] == 10 and data["elapsed_us"] == 40
    assert data["peak_parallel"] == 1


def test_tied_predecessors_and_touching_spans(tmp_path):
    def tie(d):
        d["tasks"][1].update(queued_us=0, start_us=0, end_us=20)
        d["tasks"][2].update(queued_us=20, start_us=20)

    data = report(changed(tmp_path, tie, SECOND))
    assert data["finish_path"] == data["work_path"] == ["Atlas", "Ready"]
    assert data["peak_parallel"] == 2 and data["idle_us"] == 0


@pytest.mark.parametrize("edit", [
    lambda d: d.update(target="Missing"), lambda d: d.update(origin_us=101),
    lambda d: d["tasks"][1].update(depends_on=["Upload"]), lambda d: d["tasks"][2].update(id="Index"),
    lambda d: d["tasks"][0].update(start_us=149), lambda d: d["tasks"][2].update(queued_us=116),
    lambda d: d["tasks"][0].update(depends_on=["Mesh", "Mesh"]),
    lambda d: d["tasks"][-1].update(depends_on=["Unknown"]), lambda d: d["tasks"][3].update(end_us=100),
])
def test_broken_task_contract(tmp_path, edit):
    reject(changed(tmp_path, edit))
