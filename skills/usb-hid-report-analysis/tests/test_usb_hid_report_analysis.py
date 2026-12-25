"""Check saved gamepad frames against an explicit, synthetic report layout."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/usb_hid_report_analysis.py"
LAYOUT = (ROOT / "assets/gamepad.json").read_bytes()
FRAMES = (ROOT / "assets/reports.hex").read_bytes()


def run_cli(
    cwd: Path, layout: bytes = LAYOUT, frames: bytes = FRAMES
) -> subprocess.CompletedProcess[str]:
    """Run on saved copies only and check that input files are untouched."""
    assert SCRIPT.is_file(), f"Missing CLI: {SCRIPT}"
    files = {"layout.json": layout, "reports.hex": frames}
    for name, data in files.items():
        (cwd / name).write_bytes(data)
    result = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, *files],
        cwd=cwd,
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )
    assert {p.name: p.read_bytes() for p in cwd.iterdir()} == files
    return result


def test_numbered_report_counts_id_once_and_padding_in_payload(tmp_path: Path) -> None:
    result = run_cli(tmp_path)
    assert result.returncode == 0 and not result.stderr
    assert json.loads(result.stdout) == {
        "report_id": 5,
        "payload_bits": 24,
        "payload_bytes": 3,
        "report_bytes": 4,
        "zero_pad_bits": 3,
        "checked_reports": 3,
    }


def test_unnumbered_payload_starts_at_byte_zero_and_padding_crosses_bytes(
    tmp_path: Path,
) -> None:
    layout = {
        "report_id": None,
        "fields": [
            {"kind": "data", "size_bits": 7, "count": 1},
            {"kind": "zero_pad", "size_bits": 2, "count": 1},
            {"kind": "data", "size_bits": 7, "count": 1},
        ],
    }
    result = run_cli(tmp_path, json.dumps(layout).encode(), b"7f fe\n00 00")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["report_bytes"] == 2 and report["report_id"] is None
    assert report["zero_pad_bits"] == 2 and report["checked_reports"] == 2


@pytest.mark.parametrize(
    ("row", "reason"),
    [
        (b"05 11\r80 7f\r", "length"),
        (b"05 00 00", "length"),
        (b"05 00 00 00 00", "length"),
        (b"00 00 00 00", "ID"),
        (b"06 01 02 03", "ID"),
        (b"05 20 00 00", "padding"),
        (b"05 80 00 00", "padding"),
        (b"05 20 00 00\r\n\xff", "padding"),
        (b"05 00 \xff 00", "hex"),
        (b"05 00 xx 00", "hex"),
        (b"05 00 00 0", "hex"),
        (b"", "hex"),
    ],
)
def test_first_bad_row_invalidates_the_whole_export(
    tmp_path: Path, row: bytes, reason: str
) -> None:
    result = run_cli(tmp_path, LAYOUT, b"05 01 02 03\n" + row + b"\n")
    assert result.returncode == 2 and not result.stdout
    assert (
        "line 2" in result.stderr
        and reason in result.stderr
        and "Traceback" not in result.stderr
    )


@pytest.mark.parametrize(
    "layout",
    [
        b"{}",
        b"[]",
        b"{",
        LAYOUT.replace(b'"report_id": 5', b'"report_id": 5, "report_id": 5'),
        LAYOUT.replace(b'"report_id": 5', b'"report_id": 0'),
        LAYOUT.replace(b'"report_id": 5', b'"report_id": 256'),
        LAYOUT.replace(b'"report_id": 5', b'"report_id": true'),
        LAYOUT.replace(b'"count": 5', b'"count": 4'),
        LAYOUT.replace(b'"count": 5', b'"count": -3'),
        LAYOUT.replace(b'"count": 5', b'"count": 1000000000005'),
        LAYOUT.replace(b'"data"', b'"other"'),
    ],
)
def test_refuse_invalid_or_excessive_layouts(tmp_path: Path, layout: bytes) -> None:
    result = run_cli(tmp_path, layout)
    assert result.returncode == 2 and not result.stdout
    assert result.stderr and "Traceback" not in result.stderr


def test_empty_saved_export_is_not_a_success(tmp_path: Path) -> None:
    result = run_cli(tmp_path, LAYOUT, b"")
    assert (
        result.returncode == 2
        and not result.stdout
        and "Traceback" not in result.stderr
    )
