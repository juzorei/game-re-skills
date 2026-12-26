import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "pool_sharing.py"
SAMPLE = ROOT / "assets" / "labels.dat"
ARGS = ["0", "0", "3", "8", "21", "24"]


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


def test_separate_alias_suffix_and_duplicate_storage():
    out = run()
    assert out["aliases"] == [{"offset": 0, "slots": [0, 1]}]
    assert out["physical_duplicates"] == [[0, 13]]
    assert out["equal_targets"] == [[3, 8, 24]]
    assert [(s["offset"], s["owner"]) for s in out["suffixes"]] == [(3, 0), (24, 21)]
    assert out["logical_bytes"] == 39 and out["covered_bytes"] == 21
    assert out["unreferenced_starts"] == [13, 29]


def test_empty_string_and_suffix_only_coverage(tmp_path):
    out = run(sample(tmp_path, b"abc\0\0"), ["1", "3", "4"])
    assert out["equal_targets"] == [[3, 4]] and out["covered_bytes"] == 4
    assert out["logical_bytes"] == 5 and out["unreferenced_starts"] == []
    assert out["suffixes"][1] == {"offset": 3, "owner": 0, "end": 4}


@pytest.mark.parametrize("refs", [["22"], ["-1"], ["30"], [], ["x"]])
def test_bad_character_boundary_or_reference(refs):
    run(args=refs, error=True)


@pytest.mark.parametrize("bad", [b"no terminator", b"good\0\xff\0"])
def test_validate_entire_pool(tmp_path, bad):
    run(sample(tmp_path, bad), ["0"], error=True)
