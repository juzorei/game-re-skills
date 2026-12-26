"""Exercise the installed, isolated command, including the output channels."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "trace_ini_overrides.py"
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


def test_full_chain_keeps_repeats_case_and_explicit_empty():
    report = invoke(ASSETS / "base.ini", ASSETS / "profile.ini", ASSETS / "session.ini")
    assert report["layers"] == 3 and report["assignments"] == 10
    scale, mode, rate, include, other = report["keys"]
    assert [(i["layer"], i["line"], i["spelling"], i["value"]) for i in scale["history"]] == [
        (1, 3, "Scale", "1"), (2, 2, "scale", "2"), (2, 3, "SCALE", "3"), (3, 2, "Scale", "")]
    assert scale["winner"]["value"] == "" and scale["changes"] == 3
    assert mode["changes"] == 0 and len(mode["history"]) == 2
    assert rate["winner"]["value"] == "44100 ; preset"
    assert include["winner"]["value"] == "../not-loaded.ini"
    assert other["section"] == "video" and other["winner"]["value"] == "9"


def test_reverse_order_changes_winner_not_section_identity():
    report = invoke(ASSETS / "profile.ini", ASSETS / "base.ini")
    scale = report["keys"][0]
    assert scale["winner"]["value"] == "1" and scale["winner"]["line"] == 3
    assert scale["changes"] == 2 and report["assignments"] == 7


def test_raw_values_and_no_default_inheritance(tmp_path):
    path = tmp_path / "case.ini"
    path.write_bytes(b"\xef\xbb\xbf[DEFAULT]\nurl=a=b#c\n[X]\nx=%(url)s\n[X]\nx=${HOME}\n")
    url, x = invoke(path)["keys"]
    assert url["section"] == "DEFAULT" and url["winner"]["value"] == "a=b#c"
    assert x["history"][0]["value"] == "%(url)s" and x["winner"]["value"] == "${HOME}"


@pytest.mark.parametrize("bad", [b'key=1', b'[X]\nkey:1', b'[x]\n=1', b'[X]\na=1\n  continued',
    b'[x]\n!include foo', b'[bad]\nkey=\x00', b'[]\nk=2', b'[a] extra\nk=1', b'\xff', b'# empty'])
def test_bad_later_layer_has_no_partial_report(tmp_path, bad):
    path = tmp_path / "bad.ini"
    path.write_bytes(bad)
    assert "layer 2" in invoke(ASSETS / "base.ini", path, fail=True)
