"""Exercise the standalone trace_prefab_layers command against invented exports."""

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "trace_prefab_layers.py"
FILES = [ROOT / "assets" / name for name in ["chest.json"]]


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


def test_example_preserves_restorations_null_references_and_unknown_paths():
    report = run(*FILES)
    props = {(p["target"], p["propertyPath"]): p for p in report["properties"]}
    damage = props["-42", "damage"]
    assert damage["status"] == "restored" and damage["final"] == {"value": "10"}
    assert [m["layer"] for m in damage["history"]] == ["IceVariant", "Dock/Chest"]
    assert props["9", "damage"]["status"] == "same_as_source"
    assert props["-42", "icon"]["final"] == {"objectReference": None}
    assert props["-42", "icon"]["status"] == "changed"
    assert props["-42", "legacyCost"]["status"] == "unknown_source"


def test_untouched_source_and_textual_number_are_distinct(tmp_path):
    data = json.loads(FILES[0].read_bytes())
    data["layers"] = [{"name": "Scene", "modifications": [dict(data["source"][0], value="10.0")]}]
    entries = replace(tmp_path, 0, data)["properties"]
    assert sorted(p["status"] for p in entries) == ["changed", "untouched", "untouched"]


def test_ambiguous_keys_bad_ids_and_mixed_value_channels_fail(tmp_path):
    data = json.loads(FILES[0].read_bytes())
    replace(tmp_path, 0, dict(data, layers=data["layers"] * 2), error=True)
    changes = data["layers"][0]["modifications"]
    changes.append(changes[0])
    replace(tmp_path, 0, data, error=True)
    changes.pop()
    for extra in ({"objectReference": None}, {"target": "0"}, {"target": "01"}, {"value": 10}):
        changes[0] = dict(data["source"][0], **extra)
        replace(tmp_path, 0, data, error=True)
