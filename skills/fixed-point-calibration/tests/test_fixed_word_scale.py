import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "fixed_word_scale.py"
SAMPLE = ROOT / "assets" / "observations.json"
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


def test_sign_bit_only_discriminates_on_control():
    out = run()
    assert len(out["fit_matches"]) == 2 and out["status"] == "unique"
    assert out["survivors"] == [{"signed": True, "fraction_bits": 8}]
    assert [m["predicted"] for m in out["fit_matches"]] == [["255.75"], ["-0.25"]]
    assert out["fit_matches"][1]["residuals"] == ["0"]


def test_exact_tolerance_boundary_and_rejection(tmp_path):
    d = dict(width=8, fractions=[1], tolerance="0.1", fit=[[2, "1.1"]], check=[[1, "0.4"]])
    out = run(sample(tmp_path, d))
    assert out["status"] == "ambiguous" and out["fit_matches"][0]["residuals"] == ["-0.1"]
    d["check"] = [[1, "0.399999999999999999"]]
    assert run(sample(tmp_path, d))["status"] == "none"


@pytest.mark.parametrize("key,bad", [("width", True), ("fractions", [17]), ("fractions", [1, 1]),
                                      ("tolerance", "-0.5"), ("tolerance", "NaN"), ("fit", [[65536, "1"]]),
                                      ("fit", [[False, "1"]]), ("check", [[384, "1.5"]]),
                                      ("check", [[1, 0.1]]), ("fit", [])])
def test_invalid_calibration(tmp_path, key, bad):
    data = json.loads(SAMPLE.read_bytes())
    data[key] = bad
    run(sample(tmp_path, data), error=True)
