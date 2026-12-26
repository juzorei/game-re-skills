"""Exercise the standalone diff_texture_imports command against invented exports."""

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "diff_texture_imports.py"
FILES = [ROOT / "assets" / name for name in ["art7.json", "art8.json"]]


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


def test_example_distinguishes_active_override_from_dormant_record():
    report = run(*FILES)
    assert report["effective_changes"] == 1
    badge, chart = report["textures"]
    assert badge["moved"] and badge["sources"] == ["defaults", "platform"]
    assert badge["changes"]["maxTextureSize"] == [2048, 1024]
    assert badge["changes"]["format"] == ["Automatic", "ASTC_6x6"]
    assert chart["changes"] == {} and chart["stored_only"]


def test_absent_record_inherits_and_global_flags_survive_override(tmp_path):
    data = json.loads(FILES[1].read_bytes())
    data["textures"][0].update(platformSettings=None, sRGBTexture=False)
    data["textures"][1]["mipmapEnabled"] = True
    badge, chart = replace(tmp_path, 1, data)["textures"]
    assert chart["sources"] == ["defaults", "defaults"]
    assert chart["changes"] == {"sRGBTexture": [True, False]}
    assert badge["changes"]["mipmapEnabled"] == [False, True]


def test_added_and_removed_guids_are_not_comparable_settings(tmp_path):
    data = json.loads(FILES[1].read_bytes())
    data["textures"][0]["guid"] = "c" * 32
    report = replace(tmp_path, 1, data)
    assert report["added"] == ["c" * 32] and len(report["removed"]) == 1
    assert len(report["textures"]) == 1


def test_duplicate_guids_mixed_platform_and_bad_booleans_fail(tmp_path):
    data = json.loads(FILES[1].read_bytes())
    replace(tmp_path, 1, dict(data, platform="iPhone"), error=True)
    replace(tmp_path, 1, dict(data, textures=data["textures"] * 2), error=True)
    data["textures"][1]["platformSettings"]["overridden"] = 1
    replace(tmp_path, 1, data, error=True)
