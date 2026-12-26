import zipfile
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "zip_directory_ledger.py"
SAMPLE = ROOT / "assets" / "bundle.zip"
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


def test_duplicate_names_remain_distinct():
    out = run()
    assert out["directory_offset"] == 107 and out["declared_bytes"] == 5
    assert out["duplicates"] == [{"name": "a.txt", "indices": [0, 2]}]
    assert [e["local_offset"] for e in out["entries"]] == [0, 37, 69]
    assert out["entries"][1]["directory"] and out["entries"][2]["compressed_bytes"] == 3


def test_deflate_unicode_and_comment_without_extraction(tmp_path):
    path = tmp_path / "copy.zip"
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("café.txt", "a" * 500)
        z.comment = b"inventory"
    out = run(path)
    assert out["entries"][0]["method"] == 8 and out["entries"][0]["name"] == "café.txt"
    assert out["declared_bytes"] == 500 and out["compressed_bytes"] < 500
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("signature", [b"", b"PK\x07\x08"])
def test_streamed_entry_descriptor_is_not_payload(tmp_path, signature):
    data = SAMPLE.read_bytes()
    local = bytearray(data[:37])
    local[6] = 8
    descriptor = signature + local[14:26]
    local[14:26] = bytes(12)
    entry = bytearray(data[107:158])
    entry[8] = 8
    end = bytearray(data[-22:])
    end[8:12] = b"\x01\0\x01\0"
    end[12:16] = len(entry).to_bytes(4, "little")
    end[16:20] = (37 + len(descriptor)).to_bytes(4, "little")
    d = local + descriptor + entry + end
    record = run(sample(tmp_path, bytes(d)))["entries"][0]
    assert record["descriptor"] and record["payload"] == [35, 37]
    d[37] ^= 1
    run(sample(tmp_path, bytes(d)), error=True)


def test_payload_is_not_read_as_metadata(tmp_path):
    d = SAMPLE.read_bytes()
    assert run(sample(tmp_path, d[:35] + b"xy" + d[37:])) == run()


@pytest.mark.parametrize("pos", [0, 30, 107, 115, 149, -22, -18, -10])
def test_bad_local_or_directory_record(tmp_path, pos):
    d = bytearray(SAMPLE.read_bytes())
    d[pos] ^= 1
    run(sample(tmp_path, bytes(d)), error=True)
