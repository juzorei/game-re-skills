"""Exercise the installed, isolated command, including the output channels."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "trace_jsonl_sequences.py"
ASSETS = ROOT / "assets"


def invoke(*files, fail=False):
    result = subprocess.run([sys.executable, "-I", "-B", "-S", SCRIPT, *files],
                            capture_output=True, timeout=10)
    if fail:
        assert result.returncode == 2 and not result.stdout
        assert result.stderr.strip() and b"Traceback" not in result.stderr
        return result.stderr.decode("ascii", errors="replace")
    assert result.returncode == 0 and not result.stderr, result.stderr
    return json.loads(result.stdout)


def test_bad_arguments_and_missing_file(tmp_path):
    invoke(fail=True)
    invoke(tmp_path / "missing", fail=True)
    invoke(tmp_path, fail=True)


def test_interleaving_and_source_offsets():
    path = ASSETS / "run.jsonl"
    report = invoke(path)
    assert report["records"] == 6 and report["final_lf"] is True
    world, fx = report["streams"]
    assert world["stream"] == "map" and world["counts"] == {"open": 1, "exit": 2, "tile": 1}
    assert world["missing"] == [[12, 12]]
    assert world["jumps"] == [{"line": 3, "after": 10, "seq": 13},
                              {"line": 6, "after": 11, "seq": 14}]
    assert world["backsteps"] == [{"line": 4, "after": 13, "seq": 11}]
    assert fx["repeats"] == [{"line": 5, "first_line": 2, "seq": 1}]
    assert report["order"][2]["byte"] == path.read_bytes().index(b'{"stream":"map","seq":13')


def test_closed_gap_crlf_and_no_final_newline(tmp_path):
    path = tmp_path / "late.ndjson"
    lines = (ASSETS / "late.ndjson").read_bytes().splitlines()
    path.write_bytes(b"\n".join(lines))
    assert [row["byte"] for row in invoke(path)["order"]] == [0, 36, 72]
    path.write_bytes(b"\r\n".join(lines))
    report = invoke(path)
    assert [row["byte"] for row in report["order"]] == [0, 37, 74]
    assert report["final_lf"] is False
    assert report["streams"][0]["missing"] == []
    assert report["streams"][0]["counts"] == {"a": 1, "b": 2}
    assert len(report["streams"][0]["jumps"]) == 1


def test_sparse_gap_does_not_expand(tmp_path):
    path = tmp_path / "sparse"
    path.write_text(''.join(json.dumps(dict(stream="s", event="e", seq=n)) + "\n"
                            for n in (0, 2**50, 0)), encoding="utf-8")
    stream = invoke(path)["streams"][0]
    assert stream["missing"] == [[1, 2**50 - 1]]
    assert stream["backsteps"][0]["line"] == stream["repeats"][0]["line"] == 3


@pytest.mark.parametrize("bad", [b'', b'\xff', b'null', b'{}', b'[]', b'{', b'{} {}',
    b'{"event":"a","stream":"x","seq":true}', b'{"event":"a","stream":"x","seq":-1}',
    b'{"event":"a","stream":"x","seq":0,"a":{"x":1,"x":2}}',
    b'{"event":"a","stream":"x","seq":0,"val":NaN}',
    b'{"event":"a","stream":"x","seq":0,"val":1e9999}',
    b'{"event":"a","stream":"x","seq":0,"val":"\\ud800"}'])
def test_bad_final_record_is_atomic(tmp_path, bad):
    path = tmp_path / "bad"
    path.write_bytes((ASSETS / "run.jsonl").read_bytes() + bad + b"\n")
    assert "line 7" in invoke(path, fail=True)


def test_reject_bom_and_empty(tmp_path):
    path = tmp_path / "bad"
    for raw in (b"", b"\xef\xbb\xbf" + (ASSETS / "run.jsonl").read_bytes()):
        path.write_bytes(raw)
        invoke(path, fail=True)
