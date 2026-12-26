"""Exercise the installed command, not a copy of its calculations."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "scripts" / "speedscope_weights.py"
FIRST = ROOT / "assets" / "sampled.json"
SECOND = ROOT / "assets" / "evented.json"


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


def test_recursive_samples_and_aliases():
    p, = report()["profiles"]
    assert (p["total"], p["unattributed"], p["range_minus_weight"]) == (9, 0.5, 0.5)
    assert [(row["id"], row["self"], row["inclusive"]) for row in p["frames"]] == [
        (1, 4, 4), (2, 3, 3), (3, 1, 1), (0, 0.5, 8.5)]
    assert p["frames"][1]["name"] == p["frames"][2]["name"] == "Skin"
    assert sum(r["self"] for r in p["frames"]) + p["unattributed"] == p["total"]


def test_evented_idle_tails_and_recursive_opens():
    p, = report(SECOND)["profiles"]
    assert (p["total"], p["unattributed"]) == (20, 7)
    assert [(f["id"], f["self"], f["inclusive"]) for f in p["frames"]] == [(0, 7, 13), (1, 6, 6)]


def test_profiles_keep_their_units(tmp_path):
    second = json.loads(SECOND.read_bytes())["profiles"][0]
    out = report(changed(tmp_path, lambda d: d["profiles"].append(second)))
    assert [p["unit"] for p in out["profiles"]] == ["milliseconds", "microseconds"]


@pytest.mark.parametrize("edit", [
    lambda p: p["weights"].pop(), lambda p: p["samples"].append([]),
    lambda p: p["samples"][0].append(True), lambda p: p["samples"][0].append(-1),
    lambda p: p["samples"][0].append(4), lambda p: p["weights"].__setitem__(0, -0.1),
    lambda p: p.update(unit="ticks"), lambda p: p.update(endValue=1),
])
def test_bad_samples(tmp_path, edit):
    reject(changed(tmp_path, lambda d: edit(d["profiles"][0])))


@pytest.mark.parametrize("edit", [
    lambda e: e.pop(), lambda e: e[3].update(frame=0), lambda e: e[2].update(at=101),
    lambda e: e[0].update(type="C"), lambda e: e[-1].update(at=121),
])
def test_inconsistent_event_stack(tmp_path, edit):
    reject(changed(tmp_path, lambda d: edit(d["profiles"][0]["events"]), SECOND))
