import struct
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "opus_page_clock.py"
SAMPLE = ROOT / "assets" / "pause.opus"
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


def test_pre_skip_and_end_trim_use_48_khz():
    out = run()
    assert (out["decoded_samples"], out["end_trim"], out["pre_skip"]) == (1920, 120, 312)
    assert out["playable_samples"] == 1488 and out["seconds"] == 0.031
    assert out["input_rate_hint"] == 44100 and out["pages"][-1]["granule"] == 1800


def page(seq, flags, gp, laces, body):
    p = bytearray(struct.pack("<4sBBqIIIB", b"OggS", 0, flags, gp, 81, seq, 0, len(laces)))
    p += bytes(laces) + body
    crc = 0
    for byte in p:
        crc ^= byte << 24
        for _ in range(8):
            crc = ((crc << 1) ^ (0x04C11DB7 if crc >> 31 else 0)) & 0xffffffff
    p[22:26] = crc.to_bytes(4, "little")
    return bytes(p)


def test_packet_finishes_on_next_page(tmp_path):
    prefix = SAMPLE.read_bytes()[:95]
    partial = page(2, 0, -1, [255], b"\xf8" + bytes(254))
    last = page(3, 5, 960, [0], b"")
    out = run(sample(tmp_path, prefix + partial + last))
    assert out["playable_samples"] == 648 and out["pages"][2]["packets"] == 0
    run(sample(tmp_path, prefix + partial + page(3, 4, 960, [0], b"")), error=True)


def test_counted_frames_and_multiple_packets(tmp_path):
    prefix = SAMPLE.read_bytes()[:95]
    # Two 2.5 ms frames followed by one 20 ms frame: 240 + 960 samples.
    last = page(2, 4, 1080, [4, 1], b"\x83\x02xy\xf8")
    out = run(sample(tmp_path, prefix + last))
    assert out["decoded_samples"] == 1200 and out["pages"][-1]["packets"] == 2


@pytest.mark.parametrize("last", [page(3, 4, 1921, [1], b"\xf8"), page(3, 4, 900, [1], b"\xf8"),
                                  page(3, 4, 1800, [2], b"\xfb\x00"), page(4, 4, 1800, [1], b"\xf8"),
                                  page(3, 0, 1920, [1], b"\xf8"), b"", b"OggS"])
def test_bad_granule_toc_sequence_or_eos(tmp_path, last):
    run(sample(tmp_path, SAMPLE.read_bytes()[:126] + last), error=True)
