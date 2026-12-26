import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "wave_chunk_ledger.py"
SAMPLE = ROOT / "assets" / "click.wav"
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


def test_metadata_before_fmt_and_odd_audio():
    out = run()
    assert out["riff_end"] == 62 and out["trailing_bytes"] == 0
    assert [(c["id"], c["header"], c["pad"]) for c in out["chunks"]] == [
        ("JUNK", 12, 1), ("fmt ", 24, 0), ("data", 48, 1)]
    assert out["chunks"][2]["payload"] == [56, 61]
    assert out["frames"] == 5 and out["sample_rate"] == 8000


def test_external_tail_is_not_another_chunk(tmp_path):
    assert run(sample(tmp_path, SAMPLE.read_bytes() + b"tail"))["trailing_bytes"] == 4


@pytest.mark.parametrize("pos,new", [(0, b"RF64"), (4, b"5"), (16, b"\xff"), (23, b"x"),
                                     (32, b"\x03"), (40, b"x"), (44, b"\x02"), (48, b"JUNK")])
def test_bad_extent_pad_or_pcm_fields(tmp_path, pos, new):
    data = bytearray(SAMPLE.read_bytes())
    data[pos:pos + len(new)] = new
    run(sample(tmp_path, bytes(data)), error=True)
