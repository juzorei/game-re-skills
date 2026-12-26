"""Exercise the installed command, not a copy of its calculations."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "scripts" / "bucket_exposure.py"
FIRST = ROOT / "assets" / "releases.json"
SECOND = ROOT / "assets" / "shorter.json"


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


def test_complete_union_and_session_normalization():
    data = report()
    rows = {r["bucket"]: r for r in data["buckets"]}
    assert list(rows) == ["audio", "boot", "cloth", "save"]
    assert rows["audio"]["state"] == "candidate_only" and rows["audio"]["delta_per_10k"] == 2
    assert rows["cloth"]["state"] == "baseline_only" and rows["cloth"]["delta_per_10k"] == -2
    assert rows["boot"]["direction"] == "down" and rows["boot"]["delta_per_10k"] == -1
    assert rows["save"]["direction"] == "flat"
    assert data["total"]["counts"] == [11, 20] and data["total"]["rates_per_10k"] == [11, 10]
    assert data["total"]["delta_per_10k"] == -1


def test_lower_count_higher_rate_and_explicit_zeros():
    row, zero = report(SECOND)["buckets"]
    assert (row["direction"], row["rates_per_10k"], row["delta_per_10k"]) == ("up", [300, 400], 100)
    assert zero["state"] == "neither" and zero["direction"] == "flat"


def test_swap_and_empty_complete_side(tmp_path):
    def flip(d):
        d["baseline"], d["candidate"] = d["candidate"], d["baseline"]

    reverse = report(changed(tmp_path, flip))
    assert reverse["total"]["delta_per_10k"] == 1
    assert reverse["buckets"][0]["state"] == "baseline_only"
    empty = report(changed(tmp_path, lambda d: d["candidate"].update(counts={})))
    assert empty["total"]["delta_per_10k"] == -11


def test_tiny_rate_change_preserves_sign(tmp_path):
    def tiny(d):
        d["baseline"].update(sessions=10**12, counts={"boot": 10**12 - 1})
        d["candidate"].update(sessions=10**12 + 1, counts={"boot": 10**12})

    row = report(changed(tmp_path, tiny))["total"]
    assert row["direction"] == "up" and row["delta_per_10k"] > 0


@pytest.mark.parametrize("edit", [
    {"sessions": 0}, {"sessions": True}, {"cohort": "console"}, {"grouping": "reason-v4"},
    {"build": "A7"}, {"complete": False}, {"complete": 1}, {"counts": {"boot": -1}},
    {"counts": {"boot": 0.5}}, {"counts": {"": 1}}, {"extra": "unexpected"},
])
def test_unmatched_or_invalid_tallies(tmp_path, edit):
    reject(changed(tmp_path, lambda d: d["candidate"].update(edit)))
