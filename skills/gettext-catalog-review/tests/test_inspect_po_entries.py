"""Exercise the installed, isolated command, including the output channels."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "inspect_po_entries.py"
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


HEADER = (ASSETS / "menu.po").read_bytes().split(b"\n\n", 1)[0] + b"\n\n"


def test_flags_obsolete_plural_and_multiline():
    report = invoke(ASSETS / "menu.po")
    assert (report["nplurals"], report["obsolete"], report["ready"]) == (2, 1, 2)
    a, b, coin, quit_entry = report["entries"]
    assert a["context"] == "button" and b["context"] == "state"
    assert not report["duplicates"] and b["fuzzy"]
    assert coin["empty"] == [1] and coin["missing"] == []
    assert quit_entry["ready"] and quit_entry["line"] == 21


def test_duplicates_are_not_overwritten():
    report = invoke(ASSETS / "fork.po")
    assert report["duplicates"] == [{"context": None, "id": "Save", "lines": [6, 13]}]
    assert report["entries"][1]["context"] == ""
    assert report["ready"] == 1
    assert report["entries"][2]["empty"] == [0]
    assert report["entries"][3]["missing"] == [1]
    assert report["entries"][3]["extra"] == [2]


def test_opaque_plural_expression_and_previous_id(tmp_path):
    path = tmp_path / "text.po"
    path.write_bytes(HEADER.replace(b"(n != 1)", b"not_evaluated(n)") +
                     b'#| msgid "prev"\nmsgid "ab"\n"cd"\nmsgstr "ok"\n')
    assert invoke(path)["entries"][0]["id"] == "abcd"


@pytest.mark.parametrize("entry", [b'msgid "bad"', b'msgid "x"\nmsgstr[0] "z"',
    b'msgid "x"\nmsgid_plural "xx"\nmsgstr "z"', b'msgid "x"\nmsgstr "q"\nmsgstr "z"',
    b'msgid "x"\nmsgid_plural "xx"\nmsgstr[0] "a"\nmsgstr[0] "b"',
    b'msgid "abc\\q"\nmsgstr "a"', b'#~ msgid "x"\nmsgstr "a"', b'\xff',
    b'msgid ""\nmsgstr "empty"', b'msgid "x"\nmsgstr "y" extra'])
def test_reject_malformed_entries(tmp_path, entry):
    path = tmp_path / "text.po"
    path.write_bytes(HEADER + entry)
    invoke(path, fail=True)


def test_require_utf8_header_and_bounded_plural_count(tmp_path):
    path = tmp_path / "bad.po"
    body = b'msgid "a"\nmsgstr "b"'
    for header in (b"", HEADER.replace(b"UTF-8", b"latin1"), HEADER.replace(b"=2;", b"=0;"),
                   HEADER.replace(b"=2;", b"=9000;")):
        path.write_bytes(header + body)
        invoke(path, fail=True)
