import zlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "png_chunk_ledger.py"
SAMPLE = ROOT / "assets" / "palette.png"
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


def test_split_stream_and_palette():
    out = run()
    assert out["palette_entries"] == 2 and out["idat_bytes"] == 10
    assert [c["header"] for c in out["chunks"]] == [8, 33, 51, 67, 85]
    assert out["chunks"][2]["payload"] == [59, 63]
    assert out["chunks"][3]["type"] == "IDAT" and out["width"] == 2


def block(tag, data=b""):
    return len(data).to_bytes(4, "big") + tag + data + zlib.crc32(tag + data).to_bytes(4, "big")


def test_opaque_ancillary_chunk(tmp_path):
    data = SAMPLE.read_bytes()
    out = run(sample(tmp_path, data[:51] + block(b"teSt", b"123") + data[51:]))
    assert out["chunks"][2]["ancillary"] is True and out["chunks"][3]["header"] == 66


@pytest.mark.parametrize("case", ["palette", "split", "crc", "end", "tail", "unknown", "depth"])
def test_layout_failures(tmp_path, case):
    d = SAMPLE.read_bytes()
    bad = {"palette": d[:33] + d[51:], "split": d[:67] + block(b"teSt") + d[67:],
           "crc": d[:60] + bytes([d[60] ^ 1]) + d[61:], "end": d[:-12], "tail": d + b"x",
           "unknown": d[:33] + block(b"TEST") + d[33:],
           "depth": d[:8] + block(b"IHDR", d[16:24] + b"\x03" + d[25:29]) + d[33:]}
    run(sample(tmp_path, bad[case]), error=True)
