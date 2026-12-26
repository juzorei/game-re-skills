"""Exercise the installed command, not a copy of its calculations."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "scripts" / "display_cadence.py"
FIRST = ROOT / "assets" / "oscillation.json"
SECOND = ROOT / "assets" / "drift.json"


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


def test_alternation_and_recovery():
    data = report()
    assert data["counts"] == {"on": 3, "short": 2, "long": 2}
    assert data["longest_alternation"] == {"first_end": 43, "last_end": 46, "intervals": 4}
    assert data["reversals"] == 3
    assert [r["phase_ns"] for r in data["intervals"]] == [0, 4000000, 0, 4000000, 0, 0, 1000000]
    assert data["final_phase_ns"] == sum(r["error_ns"] for r in data["intervals"])


def test_inclusive_band_does_not_prevent_drift():
    data = report(SECOND)
    assert data["counts"]["on"] == 4 and data["final_phase_ns"] == 4000000
    assert data["longest_alternation"] is None and data["reversals"] == 0


def test_single_nanosecond_beyond_band_and_negative_phase(tmp_path):
    def shift(d):
        a, b = d["frames"][:2]
        b["display_ns"] = a["display_ns"] + 8999999
        d["frames"] = [a, b]

    data = report(changed(tmp_path, shift))
    assert data["counts"]["short"] == 1 and data["final_phase_ns"] == -1000001
    assert data["longest_alternation"] is None


@pytest.mark.parametrize("edit", [
    lambda d: d.update(tolerance_ns=d["period_ns"]), lambda d: d.update(period_ns=False),
    lambda d: d.update(tolerance_ns=-1), lambda d: d.update(profile="cpu"),
    lambda d: d["frames"].pop(3), lambda d: d.update(frames=d["frames"][:1]),
    lambda d: d["frames"][1].update(display_ns=d["frames"][0]["display_ns"]),
    lambda d: d["frames"][1].update(sequence=41), lambda d: d["frames"][2].update(display_ns=0.5),
])
def test_invalid_cadence(tmp_path, edit):
    reject(changed(tmp_path, edit))
