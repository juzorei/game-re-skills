"""Exercise the standalone compare_player_files command against invented exports."""

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "compare_player_files.py"
FILES = [ROOT / "assets" / name for name in ["p41.json", "p42.json"]]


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


def test_example_separates_summary_totals_from_file_evidence():
    report = run(*FILES)
    assert report["summary_delta"] == 300
    assert report["file_delta"] == 300
    assert report["gaps"] == {"before": 100, "after": 100}
    assert report["role_deltas"] == {"Executable": 0, "PackedAssets": 200, "StreamingAsset": 100}
    assert [(f["path"], f["kind"], f["delta"]) for f in report["changes"]] == [
        ("Harbor_Data/data.unity3d", "changed", 200), ("Harbor_Data/intro.webm", "added", 150),
        ("Harbor_Data/old.bin", "removed", -50)]
    assert report["unchanged"] == 1


def test_role_transfer_is_not_new_file_growth(tmp_path):
    other = json.loads(FILES[0].read_bytes())
    other["build"] = "rebucketed"
    other["files"][0]["role"] = "Content"
    other["totalSize"] = 950
    report = replace(tmp_path, 1, other)
    assert report["file_delta"] == 0 and report["gaps"]["after"] == -50
    assert report["role_deltas"]["PackedAssets"] == -700
    assert report["changes"][0]["delta"] == 0


def test_mixed_targets_duplicate_paths_and_non_byte_counts_fail(tmp_path):
    doc = json.loads(FILES[1].read_bytes())
    replace(tmp_path, 1, dict(doc, platform="Android"), error=True)
    replace(tmp_path, 1, dict(doc, files=doc["files"] * 2), error=True)
    for value in (True, -1, 0.5, "20"):
        doc["files"][2]["size"] = value
        replace(tmp_path, 1, doc, error=True)
