"""Exercise the standalone compare_cooked_packages command against invented exports."""

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "compare_cooked_packages.py"
FILES = [ROOT / "assets" / name for name in ["cl80.json", "cl81.json"]]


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


def test_example_counts_packages_once_and_reports_assignment_only_moves():
    r = run(*FILES)
    assert r["totals"] == {"before": 1400, "after": 1480, "delta": 80}
    assert r["contributions"] == {"added": 180, "removed": -250, "retained": 150}
    assert [p["package"] for p in r["added"]] == ["/Game/UI/Sign"]
    assert r["removed"][0]["package"] == "/Game/Audio/Rain"
    assert r["resized"][0]["delta"] == 150
    assert r["reassigned"] == [
        {"package": "/Game/Props/Rock", "lost": [0], "gained": [1]},
        {"package": "/Game/World/Hill", "lost": [0], "gained": [3]}]
    assert r["unchanged"] == ["/Fog/FX/Mist"]


def test_chunk_order_is_immaterial_and_a_shrink_is_signed(tmp_path):
    data = json.loads(FILES[0].read_bytes())
    data["packages"][0].update(chunks=[2, 0], cookedBytes=950)
    report = replace(tmp_path, 1, data)
    assert not report["reassigned"] and report["resized"][0]["delta"] == -50


def test_incomparable_cooks_object_paths_duplicates_and_wrong_units_fail(tmp_path):
    data = json.loads(FILES[1].read_bytes())
    for patch in ({"target": "Linux"}, {"profile": "partial"}, {"coverage": "filtered"},
                  {"packages": data["packages"] * 2}):
        replace(tmp_path, 1, dict(data, **patch), error=True)
    for patch in ({"chunks": [1, 1]}, {"chunks": [True]}, {"cookedBytes": -3},
                  {"package": "/Game/Props/Rock.Rock"}, {"package": "/game/props/rock"}):
        case = json.loads(FILES[1].read_bytes())
        case["packages"][0].update(patch)
        replace(tmp_path, 1, case, error=True)
