"""Exercise bounded prefix walks as isolated CLI processes."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "variable_length_records.py"
ASSETS = ROOT / "assets"


def run_cli(
    cwd: Path, data: bytes | None, *args: str
) -> subprocess.CompletedProcess[str]:
    """Use a temporary input and check that no output files are created."""
    if data is not None:
        (cwd / "table.dat").write_bytes(data)
    before = {p.name: p.read_bytes() for p in cwd.iterdir()}
    result = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, "table.dat", *args],
        cwd=cwd,
        capture_output=True,
        check=False,
        text=True,
        timeout=10,
    )
    assert {p.name: p.read_bytes() for p in cwd.iterdir()} == before
    return result


def report(cwd: Path, data: bytes, *args: str) -> dict[str, Any]:
    """Require one successful JSON report with no diagnostics."""
    result = run_cli(cwd, data, *args)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    return json.loads(result.stdout)


def test_codepoints_are_not_utf8_bytes_or_utf16_units(tmp_path: Path) -> None:
    data = (ASSETS / "labels.hex").read_bytes()
    result = report(
        tmp_path,
        data,
        "--hex",
        "--start",
        "2",
        "--end",
        "15",
        "--unit",
        "utf8-codepoints",
        "--count",
        "3",
    )
    assert result == {
        "input_bytes": 16,
        "start": 2,
        "end": 15,
        "width": 2,
        "endian": "little",
        "length": "payload",
        "unit": "utf8-codepoints",
        "record_count": 3,
        "records": [
            {
                "start": 2,
                "declared": 2,
                "payload_start": 4,
                "payload_bytes": 3,
                "end": 7,
            },
            {
                "start": 7,
                "declared": 0,
                "payload_start": 9,
                "payload_bytes": 0,
                "end": 9,
            },
            {
                "start": 9,
                "declared": 1,
                "payload_start": 11,
                "payload_bytes": 4,
                "end": 15,
            },
        ],
    }


def test_record_lengths_include_the_whole_prefix_and_can_have_empty_bodies(
    tmp_path: Path,
) -> None:
    sample = (ASSETS / "inclusive.hex").read_bytes()
    result = report(tmp_path, sample, "--hex", "--endian", "big", "--length", "record")
    assert result["records"] == [
        {"start": 0, "declared": 4, "payload_start": 2, "payload_bytes": 2, "end": 4},
        {"start": 4, "declared": 2, "payload_start": 6, "payload_bytes": 0, "end": 6},
        {"start": 6, "declared": 3, "payload_start": 8, "payload_bytes": 1, "end": 9},
    ]


def test_raw_opaque_payloads_need_not_be_unicode(tmp_path: Path) -> None:
    result = report(tmp_path, b"\x00\x02\xff\x80", "--width", "1", "--count", "2")
    assert result["record_count"] == 2
    assert result["records"][1] == {
        "start": 1,
        "declared": 2,
        "payload_start": 2,
        "payload_bytes": 2,
        "end": 4,
    }


def test_zero_length_window_does_not_consume_a_footer(tmp_path: Path) -> None:
    result = report(
        tmp_path, b"prefix-footer", "--start", "7", "--end", "7", "--count", "0"
    )
    assert result["records"] == [] and result["record_count"] == 0


def test_utf8_combining_mark_counts_as_a_second_codepoint(tmp_path: Path) -> None:
    data = b"\x02\x00\x00\x00" + "e\u0301".encode()
    result = report(tmp_path, data, "--width", "4", "--unit", "utf8-codepoints")
    assert result["records"][0]["payload_bytes"] == 3
    assert result["records"][0]["end"] == 7


@pytest.mark.parametrize(
    ("data", "args", "hint"),
    [
        pytest.param(b"\x00\x00\x01", (), "offset 2", id="partial-last-prefix"),
        pytest.param(
            b"\x03\x00abc", ("--end", "4"), "offset 0", id="cannot-borrow-footer"
        ),
        pytest.param(b"\x00\x00", ("--length", "record"), "prefix", id="zero-record"),
        pytest.param(b"\x01\x00", ("--length", "record"), "prefix", id="underflow"),
        pytest.param(
            b"\xff" * 4, ("--width", "4"), "offset 0", id="huge-declared-size"
        ),
        pytest.param(
            b"\xff" * 4,
            ("--width", "4", "--unit", "utf8-codepoints"),
            "offset 0",
            id="huge-character-count",
        ),
        pytest.param(
            b"\x01\x00\xc3\xa9",
            ("--unit", "utf8-codepoints", "--end", "3"),
            "UTF-8",
            id="truncated-multibyte",
        ),
        pytest.param(
            b"\x01\x00\xc0\x80",
            ("--unit", "utf8-codepoints"),
            "UTF-8",
            id="overlong-encoding",
        ),
        pytest.param(
            b"\x01\x00\xed\xa0\x80",
            ("--unit", "utf8-codepoints"),
            "UTF-8",
            id="surrogate",
        ),
        pytest.param(
            b"\x02\x00\xc3\xa9",
            ("--unit", "utf8-codepoints"),
            "offset 0",
            id="too-few-characters",
        ),
        pytest.param(
            b"\x00\x00",
            ("--length", "record", "--unit", "utf8-codepoints"),
            "bytes",
            id="mixed-header-units",
        ),
        pytest.param(b"\x00\x00", ("--count", "2"), "count", id="missing-record"),
        pytest.param(
            b"\x00\x00\x00\x00", ("--count", "1"), "count", id="extra-complete-record"
        ),
        pytest.param(b"\x00\x00", ("--start", "-1"), "start", id="negative-start"),
        pytest.param(b"\x00\x00", ("--start", "2", "--end", "1"), "end", id="reversed"),
        pytest.param(b"\x00\x00", ("--end", "3"), "end", id="window-outside-file"),
        pytest.param(b"\x00\x00", ("--count", "-1"), "count", id="negative-count"),
        pytest.param(b"0 0 00", ("--hex",), "hex", id="split-pair"),
        pytest.param(b"0x02 41", ("--hex",), "hex", id="not-a-hex-dump"),
        pytest.param(b"\xff", ("--hex",), "hex", id="non-ascii"),
        pytest.param(b"\x00" * 10001, ("--width", "1"), "10000", id="record-cap"),
        pytest.param(b"\x00" * 1048577, (), "1048576", id="input-cap"),
        pytest.param(None, (), "table.dat", id="missing-input"),
    ],
)
def test_reject_malformed_records_without_a_partial_map(
    tmp_path: Path, data: bytes | None, args: tuple[str, ...], hint: str
) -> None:
    result = run_cli(tmp_path, data, *args)
    assert result.returncode == 2 and not result.stdout
    assert hint in result.stderr and "Traceback" not in result.stderr


def test_same_label_bytes_fail_the_wrong_length_hypothesis(tmp_path: Path) -> None:
    result = run_cli(
        tmp_path,
        (ASSETS / "labels.hex").read_bytes(),
        "--hex",
        "--start",
        "2",
        "--end",
        "15",
    )
    assert result.returncode == 2 and not result.stdout
    assert "offset 6" in result.stderr and "Traceback" not in result.stderr
