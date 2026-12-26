"""Exercise the installed, isolated command, including the output channels."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "compare_format_slots.py"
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


def test_explicit_star_reorder_swap_and_escaped_braces():
    report = invoke(ASSETS / "offers.json")
    assert report["different"] == 2
    price, count, crate = report["pairs"]
    assert not price["removed"] and not price["added"]
    assert price["source"] == ["1:value:s", "2:width:int", "3:precision:int", "4:value:f"]
    assert count["removed"] == ["1:value:s", "2:value:d"]
    assert count["added"] == ["1:value:d", "2:value:s"]
    assert crate["removed"] == ["n"] and crate["added"] == ["num"]
    assert "box" not in crate["source"]


def test_role_change_and_repetition():
    meter, gate, sign = invoke(ASSETS / "hints.json")["pairs"]
    assert meter["removed"] == ["1:precision:int"] and meter["added"] == ["1:value:d"]
    assert not gate["removed"] and gate["added"] == ["door"]
    assert not sign["added"] and not sign["removed"]


def test_flags_and_static_width_do_not_consume(tmp_path):
    path = tmp_path / "numbers"
    path.write_text(json.dumps([dict(id="a", style="printf", source="%+08.2f %lld %%",
                                     target="%2$lld %1$f")] ), encoding="utf-8")
    result = invoke(path)
    assert result["different"] == 0
    assert result["pairs"][0]["source"] == ["1:value:f", "2:value:lld"]


@pytest.mark.parametrize("style,text", [("named", "{name.x}"), ("named", "}"), ("named", "{{{"),
    ("named", "{}"), ("icu", "{n}"), ("printf", "%n"), ("printf", "%"), ("printf", "%1$s %d"),
    ("printf", "%0$s"), ("printf", "%2$d"), ("printf", "%*2$f"), ("printf", "%lls")])
def test_unsupported_formats_fail_atomically(tmp_path, style, text):
    path = tmp_path / "bad"
    entries = json.loads((ASSETS / "offers.json").read_bytes())
    entries.append(dict(id="extra", style=style, source="", target=text))
    path.write_text(json.dumps(entries), encoding="utf-8")
    invoke(path, fail=True)


@pytest.mark.parametrize("raw", [b'[]', b'{}', b'[{"id":"a","id":"b","style":"named","source":"","target":""}]',
                                  b'[{"style":"named"}]', b'\xff'])
def test_strict_input(tmp_path, raw):
    path = tmp_path / "pairs"
    path.write_bytes(raw)
    invoke(path, fail=True)


def test_duplicate_ids(tmp_path):
    path = tmp_path / "pairs"
    row = dict(id="a", style="named", source="", target="")
    path.write_text(json.dumps([row, row]), encoding="utf-8")
    invoke(path, fail=True)
