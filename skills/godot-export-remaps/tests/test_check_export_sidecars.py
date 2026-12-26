"""Exercise the standalone check_export_sidecars command against invented exports."""

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_export_sidecars.py"
FILES = [ROOT / "assets" / name for name in ["linux.json", "Menu.tscn.remap", "Badge.tscn.remap"]]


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


def test_example_does_not_require_original_and_does_not_fold_target_case():
    menu, badge = run(*FILES)["routes"]
    assert menu["status"] == "present" and not menu["original_listed"]
    assert menu["sidecar"] == "res://ui/Menu.tscn.remap"
    assert badge["status"] == "target_case_only"
    assert badge["candidates"] == ["res://.godot/exported/Badge-09.scn"]


def test_control_for_missing_sidecar_and_missing_payload(tmp_path):
    data = json.loads(FILES[0].read_bytes())
    data["files"] = [data["files"][0], data["sources"][0]]
    menu, badge = replace(tmp_path, 0, data)["routes"]
    assert menu["status"] == "target_absent" and menu["original_listed"]
    assert badge["status"] == "sidecar_absent"


def test_mispaired_files_or_incomplete_inventories_fail(tmp_path):
    run(FILES[0], FILES[2], FILES[1], error=True)
    data = json.loads(FILES[0].read_bytes())
    replace(tmp_path, 0, dict(data, files=data["files"] * 2), error=True)
    replace(tmp_path, 0, dict(data, sources=data["sources"][:1]), error=True)


def test_do_not_choose_between_multiple_paths_or_follow_external_paths(tmp_path):
    for text in ('[remap]\npath="res://A"\npath="res://B"', '[remap]\npath="user://save"',
                 '[remap]\npath="res://../A"', '[remap]\npath.s3tc="res://C"', '[deps]\npath="res://C"'):
        replace(tmp_path, 2, text, error=True)
