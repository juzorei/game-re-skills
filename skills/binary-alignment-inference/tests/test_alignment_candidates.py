import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "alignment_candidates.py"
SAMPLE = ROOT / "assets" / "boundaries.json"
ARGS = []


def run(path=SAMPLE, args=ARGS, *, error=False):
    before = path.read_bytes() if path.is_file() else None
    proc = subprocess.run([sys.executable, "-I", "-S", "-B", SCRIPT, path, *args],
                          capture_output=True, timeout=10)
    if before is not None:
        assert path.read_bytes() == before
    if error:
        assert proc.returncode == 2 and proc.stdout == b""
        assert proc.stderr.startswith(b"error:") and b"Traceback" not in proc.stderr
        return
    assert proc.returncode == 0 and not proc.stderr, proc.stderr
    return json.loads(proc.stdout)


def sample(tmp_path, value):
    path = tmp_path / "local copy.dat"
    path.write_bytes(value if isinstance(value, bytes) else json.dumps(value).encode())
    return path


def test_missing_and_empty(tmp_path):
    run(tmp_path / "absent", error=True)
    run(sample(tmp_path, b""), error=True)


def test_two_fit_survivors_one_control_match():
    out = run()
    assert [(c["origin"], c["alignment"]) for c in out["fit_matches"]] == [(0, 4), (0, 8)]
    assert [c["predicted"] for c in out["fit_matches"]] == [[20], [24]]
    assert out["survivors"] == [{"origin": 0, "alignment": 8}] and out["status"] == "unique"


def test_equivalent_origins_and_aligned_end(tmp_path):
    d = dict(origins=[0, 8], alignments=[4, 8], fit=[[16, 16]], check=[[23, 24]])
    out = run(sample(tmp_path, d))
    assert out["status"] == "ambiguous" and len(out["survivors"]) == 4
    d["check"] = [[23, 25]]
    out = run(sample(tmp_path, d))
    assert out["status"] == "none" and len(out["fit_matches"]) == 4


@pytest.mark.parametrize("key,bad", [("origins", [-1]), ("fit", [[12, 11]]), ("fit", [[False, 4]]),
                                      ("alignments", [0]), ("alignments", [3]), ("check", []),
                                      ("check", [[13, 16]]), ("fit", [[2, 3, 4]])])
def test_bad_observations(tmp_path, key, bad):
    d = json.loads(SAMPLE.read_bytes())
    d[key] = bad
    run(sample(tmp_path, d), error=True)
