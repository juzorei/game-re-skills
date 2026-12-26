"""Exercise the installed, isolated command, including the output channels."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "probe_csv_dialects.py"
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


def test_multiline_is_one_record():
    result = invoke(ASSETS / "shop.csv")
    assert result["utf8_bom"] is True and result["selected"] == "semicolon"
    winner, = result["matches"]
    assert winner["header"] == ["id", "caption", "price"]
    assert winner["records"] == 4 and winner["width"] == 3
    assert winner["multiline"] == [{"record": 3, "lines": [3, 4]}]
    assert winner["empty_cells"] == 1
    assert set(result["rejected"]) == {"tab", "comma", "pipe"}


def test_do_not_guess_between_rectangles():
    result = invoke(ASSETS / "fork.csv")
    assert result["selected"] is None
    assert [item["delimiter"] for item in result["matches"]] == ["comma", "semicolon"]
    assert invoke(ASSETS / "fork.csv", "semicolon")["matches"][0]["header"] == ["id,name", "price"]


@pytest.mark.parametrize("delimiter,name", [("\t", "tab"), ("|", "pipe"), (",", "comma")])
def test_quoted_delimiters_and_unicode_separators(tmp_path, delimiter, name):
    path = tmp_path / "data"
    path.write_bytes(f'a{delimiter}b\n1{delimiter}"x{delimiter}y\u2028"\n'.encode())
    item = invoke(path)["matches"][0]
    assert item["delimiter"] == name and item["width"] == 2 and not item["multiline"]


@pytest.mark.parametrize("raw", [b'', b'\xff', b'name\ncoin', b'a,b\n', b'a,a\n1,2', b'a,\n1,2',
    b'a,b\n\n1,2', b'a,b\n1,"unfinished', b'a,b\n1,ab"c', b'a,b\n1,"yes"no',
    b'a,b\n1,2\x00', b'a,b\n1,2,3'])
def test_no_supported_dialect(tmp_path, raw):
    path = tmp_path / "broken.csv"
    path.write_bytes(raw)
    invoke(path, fail=True)


def test_forced_dialect_shows_first_ragged_record(tmp_path):
    path = tmp_path / "broken.csv"
    path.write_bytes(b'a,b\n1,"two\nlines"\n3\n')
    reason = invoke(path, "comma", fail=True)
    assert "record 3" in reason and "line 4" in reason
    invoke(path, "space", fail=True)
