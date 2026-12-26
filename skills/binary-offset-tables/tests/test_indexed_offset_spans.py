import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "indexed_offset_spans.py"
SAMPLE = ROOT / "assets" / "tiles.dat"
ARGS = ["--table", "2", "--count", "5", "--width", "2", "--order", "little", "--base", "16", "--end", "28"]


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


def test_physical_spans_mapped_to_logical_slots():
    out = run()
    assert out["terminal"] == 28 and out["prefix_bytes"] == 0
    assert out["spans"] == [{"range": [16, 20], "slots": [1, 3]}, {"range": [20, 24], "slots": [2]},
                            {"range": [24, 26], "slots": [0]}, {"range": [26, 28], "slots": [4]}]
    assert out["slot_to_span"] == [2, 0, 1, 0, 3]


def test_big_endian_prefix_and_terminal(tmp_path):
    args = "--table 0 --count 1 --width 4 --order big --base 8 --end 13".split()
    out = run(sample(tmp_path, bytes.fromhex("00000002 00000005") + b"abxyz"), args)
    assert out["prefix_bytes"] == 2 and out["spans"][0]["range"] == [10, 13]


@pytest.mark.parametrize("pos,value", [(2, 12), (4, 13), (12, 10)])
def test_invalid_target_or_terminal(tmp_path, pos, value):
    d = bytearray(SAMPLE.read_bytes())
    d[pos] = value
    run(sample(tmp_path, bytes(d)), error=True)


def test_table_must_end_before_payload_and_payload_must_fit(tmp_path):
    run(args=ARGS[:3] + ["7"] + ARGS[4:], error=True)
    run(sample(tmp_path, SAMPLE.read_bytes()[:-1]), error=True)
