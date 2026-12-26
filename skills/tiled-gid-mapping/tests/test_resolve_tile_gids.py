"""Exercise the standalone resolve_tile_gids command against invented exports."""

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "resolve_tile_gids.py"
FILES = [ROOT / "assets" / name for name in ["shore.tmj"]]


def run(*paths, error=False):
    before = {p: p.read_bytes() for p in paths if p.is_file()}
    proc = subprocess.run([sys.executable, "-I", "-S", "-B", SCRIPT, *paths],
                          capture_output=True, timeout=10)
    assert all(p.read_bytes() == data for p, data in before.items())
    if error:
        assert proc.returncode == 2 and not proc.stdout, proc.stdout
        assert b"error:" in proc.stderr and b"Traceback" not in proc.stderr, proc.stderr
        return
    assert proc.returncode == 0 and not proc.stderr, proc.stderr
    return json.loads(proc.stdout)


def replace(tmp_path, index, data, *, error=False):
    paths = FILES.copy()
    path = tmp_path / paths[index].name
    paths[index] = path
    if isinstance(data, bytes):
        path.write_bytes(data)
    else:
        text = data if isinstance(data, str) else json.dumps(data)
        path.write_text(text, encoding="utf-8")
    return run(*paths, error=error)


def test_usage_missing_file_and_bad_encoding_do_not_print_reports(tmp_path):
    run(error=True)
    run(*FILES, FILES[0], error=True)
    run(tmp_path / "missing", *FILES[1:], error=True)
    replace(tmp_path, 0, b"\xff", error=True)


def test_invalid_json_is_not_silently_repaired(tmp_path):
    for raw in ('{"x":1,"x":2}', '[]', 'NaN', '{'):
        replace(tmp_path, 0, raw, error=True)


def test_example_masks_all_high_bits_and_keeps_sparse_image_ids():
    cells = run(*FILES)["cells"]
    assert cells[0]["status"] == "empty"
    assert cells[1]["gid"] == 2 and cells[1]["local_id"] == 1 and cells[1]["flags"] == ["horizontal"]
    assert cells[2]["tileset"] == "Signs" and cells[2]["local_id"] == 0
    assert cells[3]["local_id"] == 4 and cells[3]["status"] == "mapped"
    assert (cells[3]["x"], cells[3]["y"]) == (0, 1)
    assert cells[4]["status"] == "missing_local_id"
    assert cells[5]["flags"] == ["unused_bit_29"] and cells[5]["gid"] == 3


def test_hexagonal_rotations_are_not_diagonal_flips(tmp_path):
    doc = json.loads(FILES[0].read_bytes())
    doc["orientation"] = "hexagonal"
    doc["layers"][0]["data"] = [0xF0000001, 0x80000000, 4, 7, 1, 0xFFFFFFFF]
    cells = replace(tmp_path, 0, doc)["cells"]
    assert cells[0]["flags"] == ["horizontal", "vertical", "rotate_60", "rotate_120"]
    assert cells[1]["status"] == "flagged_empty"
    assert cells[2]["status"] == cells[3]["status"] == cells[5]["status"] == "missing_local_id"


def test_diagonal_on_a_square_map(tmp_path):
    doc = json.loads(FILES[0].read_bytes())
    doc["layers"][0]["data"][0] = 0x20000003
    assert replace(tmp_path, 0, doc)["cells"][0]["flags"] == ["diagonal"]


def test_fractional_opacity_does_not_change_cell_identity(tmp_path):
    doc = json.loads(FILES[0].read_bytes())
    doc["layers"][0]["opacity"] = 0.5
    assert replace(tmp_path, 0, doc)["cells"][1]["local_id"] == 1
    replace(tmp_path, 0, json.dumps(doc).replace('0.5', '1e999'), error=True)


def test_invalid_gid_and_truncated_layer_fail(tmp_path):
    doc = json.loads(FILES[0].read_bytes())
    for bad in (True, -1, 2**32, 1.5, "4"):
        doc["layers"][0]["data"][-1] = bad
        replace(tmp_path, 0, doc, error=True)
    doc["layers"][0]["data"].pop()
    replace(tmp_path, 0, doc, error=True)


def test_overlapping_tilesets_and_external_sources_fail(tmp_path):
    for patch in ({"firstgid": 2}, {"source": "shore.tsj"}, {"tilecount": 3}, {"firstgid": 1}):
        doc = json.loads(FILES[0].read_bytes())
        doc["tilesets"][1].update(patch)
        replace(tmp_path, 0, doc, error=True)
