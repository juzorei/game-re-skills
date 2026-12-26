"""Exercise the standalone inspect_scene_signals command against invented exports."""

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "inspect_scene_signals.py"
FILES = [ROOT / "assets" / name for name in ["api.json", "panel.tscn"]]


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


def test_example_separates_a_missing_node_from_an_unlisted_method():
    edges = run(*FILES)["connections"]
    assert [e["issues"] for e in edges] == [[], ["method_not_listed"], ["sender_missing"]]
    assert edges[0]["line"] == 10 and edges[1]["flags"] == 3
    assert edges[0]["from"] == "Play" and edges[0]["to"] == "."


def test_unknown_api_is_not_an_empty_method_list(tmp_path):
    api = json.loads(FILES[0].read_bytes())
    del api["."]
    api["Play"]["signals"] = ["toggled"]
    edges = replace(tmp_path, 0, api)["connections"]
    assert edges[0]["issues"] == ["signal_not_listed", "receiver_api_unknown"]
    assert edges[1]["issues"] == ["receiver_api_unknown"]


def test_duplicate_wiring_and_missing_receiver_are_independent(tmp_path):
    scene = FILES[1].read_text(encoding="utf-8")
    edge = scene.splitlines()[9]
    report = replace(tmp_path, 1, scene + edge + "\n" + edge.replace('to="."', 'to="HUD"'))
    assert report["connections"][-2]["duplicate_of"] == 10
    assert report["connections"][-1]["issues"] == ["receiver_missing"]


def test_no_partial_results_for_unsupported_bindings_or_ambiguous_paths(tmp_path):
    scene = FILES[1].read_text(encoding="utf-8")
    for bad in (scene.replace('flags=3', 'binds=[1]'), scene.replace('parent="."', 'parent="Ghost"'),
                scene.replace('name="Clock"', 'name="Play"'), scene.replace('flags=3', 'flags=3 flags=4'),
                scene.replace('format=3', 'format=2'), scene + 'garbage'):
        replace(tmp_path, 1, bad, error=True)
