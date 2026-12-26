"""Exercise the installed, isolated command, including the output channels."""

import json
import subprocess
import sys
from pathlib import Path
import base64
import gzip
import zlib

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "decode_tmj_blocks.py"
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


def test_inflate_and_compare_raw_unsigned_rows():
    result = invoke(ASSETS / "room.tmj")
    assert result["cells"] == 12 and result["decoded_bytes"] == 48
    compressed, reference = result["layers"]
    assert compressed["blocks"][0]["rows"] == reference["blocks"][0]["rows"] == [
        [1, 0, 2147483650], [9, 10, 11]]
    assert compressed["compression"] == "zlib"


def test_negative_sparse_origins_and_group():
    result = invoke(ASSETS / "islands.tmj")
    layer, = result["layers"]
    assert result["cells"] == 6 and layer["id"] == 8
    left, right = layer["blocks"]
    assert left["origin"] == [-2, -1] and left["rows"] == [[0, 1], [2, 3]]
    assert right["origin"] == [2, 1] and right["rows"] == [[20, 21]]


def put(tmp_path, document):
    path = tmp_path / "test.tmj"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def single(**changes):
    tile = dict(type="tilelayer", id=1, x=0, y=0, width=1, height=1, data=[7])
    tile.update(changes)
    return dict(type="map", infinite=False, layers=[tile])


def test_uncompressed_little_endian_and_empty_array_chunk(tmp_path):
    doc = single(data="AQIDBA==", encoding="base64", x=-4, y=6)
    block = invoke(put(tmp_path, doc))["layers"][0]["blocks"][0]
    assert block["rows"] == [[0x04030201]] and block["origin"] == [-4, 6]
    doc = dict(type="map", infinite=True, layers=[dict(type="tilelayer", id=2, chunks=[])])
    assert invoke(put(tmp_path, doc))["cells"] == 0
    doc["layers"][0]["chunks"] = [dict(x=-6, y=1, width=1, height=1, data=[4294967295])]
    assert invoke(put(tmp_path, doc))["layers"][0]["blocks"][0]["rows"] == [[4294967295]]


@pytest.mark.parametrize("bad", [dict(data=[True]), dict(data=[-1]), dict(data=[2**32]), dict(data=[]),
    dict(width=True), dict(width=0), dict(chunks=[]), dict(compression="zlib"), dict(data="AAAA"),
    dict(encoding="base64", data="!!!"), dict(encoding="base64", data="AQID"),
    dict(encoding="base64", data="AQIDBA==", compression="zstd"), dict(width=262145)])
def test_reject_shape_codec_and_limit(tmp_path, bad):
    invoke(put(tmp_path, single(**bad)), fail=True)


@pytest.mark.parametrize("codec,compress", [("gzip", gzip.compress), ("zlib", zlib.compress)])
def test_enforce_exact_stream_and_output_bound(tmp_path, codec, compress):
    valid = compress(bytes(4))
    for payload in (valid[:-1], valid + b"junk", valid + valid, compress(bytes(3)), compress(bytes(2**21))):
        data = base64.b64encode(payload).decode()
        doc = single(data=data, encoding="base64", compression=codec)
        invoke(put(tmp_path, doc), fail=True)


def test_reject_overlapping_chunks_and_duplicate_layer_id(tmp_path):
    doc = json.loads((ASSETS / "islands.tmj").read_bytes())
    chunks = doc["layers"][0]["layers"][0]["chunks"]
    chunks[1].update(x=-1, y=0)
    assert "overlap" in invoke(put(tmp_path, doc), fail=True)
    doc = single()
    doc["layers"] *= 2
    invoke(put(tmp_path, doc), fail=True)


def test_budget_is_global_and_charged_before_inflate(tmp_path):
    packed = base64.b64encode(zlib.compress(bytes(1024**2))).decode()
    doc = single(width=512, height=512, encoding="base64", compression="zlib", data=packed)
    doc["layers"].append(dict(type="tilelayer", id=2, width=1, height=1, data="bad", encoding="base64"))
    assert "budget" in invoke(put(tmp_path, doc), fail=True)


def test_invalid_json_and_duplicate_fields(tmp_path):
    path = tmp_path / "invalid.tmj"
    for raw in (b'{', b'\xff', b'null', b'{"type":"map","type":"map","infinite":false,'
                b'"layers":[{"id":1,"type":"tilelayer","width":1,"height":1,"data":[0]}]}'):
        path.write_bytes(raw)
        invoke(path, fail=True)
