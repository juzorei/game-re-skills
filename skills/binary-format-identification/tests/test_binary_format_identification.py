"""Probe real file headers via a CLI run outside its installation directory."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "binary_format_identification.py"
PNG = bytes.fromhex(
    "89504e470d0a1a0a 0000000d 49484452 00000001 00000001 0800000000 3a7e9b55"
)
WAVE = bytes.fromhex(
    "52494646 26000000 57415645 666d7420 10000000 0100 0100 401f0000 401f0000"
    " 0100 0800 64617461 02000000 8081"
)
SQLITE = b"SQLite format 3\0" + bytes.fromhex("0200 0101 00 402020") + bytes(488)


def run_cli(cwd: Path, path: Path | str) -> subprocess.CompletedProcess[str]:
    """Run the isolated read-only helper on a path, not on its contents."""
    assert SCRIPT.is_file(), f"Missing standalone CLI: {SCRIPT}"
    return subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, path],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )


def probe(cwd: Path, data: bytes, name: str = "sample.bin") -> dict[str, Any]:
    """Check JSON, byte counts and absence of modified or extracted files."""
    (cwd / name).write_bytes(data)
    result = run_cli(cwd, name)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert {p.name: p.read_bytes() for p in cwd.iterdir()} == {name: data}
    report = json.loads(result.stdout)
    assert report["size"] == len(data)
    assert report["reason"]
    return report


def test_bundled_png_is_recognized_without_an_extension_hint(tmp_path: Path) -> None:
    result = run_cli(tmp_path, ROOT / "assets" / "tile.dat")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "match" and report["candidate"] == "PNG"
    assert report["fields"]["width"] == report["fields"]["height"] == 1
    assert report["fields"]["bit_depth"] == 8


@pytest.mark.parametrize(
    ("declared", "valid_for", "expected"),
    [(3, 7, "incomplete"), (1, 7, "inconsistent"), (3, 6, "match"), (2, 7, "match")],
)
def test_database_length_needs_a_current_page_count(tmp_path, declared, valid_for, expected):
    data = bytearray(SQLITE + bytes(512))
    data[24:28] = (7).to_bytes(4, "big")
    data[28:32] = declared.to_bytes(4, "big")
    data[92:96] = valid_for.to_bytes(4, "big")
    assert probe(tmp_path, bytes(data))["status"] == expected


def test_bundled_short_header_is_not_a_match(tmp_path: Path) -> None:
    result = run_cli(tmp_path, ROOT / "assets" / "cut.dat")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "incomplete" and report["candidate"] == "PNG"


@pytest.mark.parametrize(
    ("data", "candidate", "field", "value"),
    [
        (PNG, "PNG", "color_type", 0),
        (b"GIF87a\x12\x00\x34\x00\x00\x00\x00", "GIF", "height", 52),
        (b"GIF89a\x10\x00\x01\x00\x80\x01\x00" + bytes(6), "GIF", "width", 16),
        (WAVE, "WAVE", "sample_rate", 8000),
        (SQLITE, "SQLite 3", "page_size", 512),
        (
            SQLITE[:16] + b"\0\x01" + SQLITE[18:] + bytes(65024),
            "SQLite 3",
            "page_size",
            65536,
        ),
    ],
    ids=["png", "gif87", "gif89-palette", "wave", "sqlite-512", "sqlite-65536"],
)
def test_structural_checks_win_over_misleading_file_names(
    tmp_path: Path, data: bytes, candidate: str, field: str, value: int
) -> None:
    report = probe(tmp_path, data, "misleading.zip")
    assert report["status"] == "match" and report["candidate"] == candidate
    assert report["fields"][field] == value


@pytest.mark.parametrize(
    "data",
    [b"", b"noise", b"\x00" + PNG, b"GIF90a" + bytes(24), b"RIFF\x04\0\0\0WEBP"],
)
def test_unknown_or_embedded_signature_is_not_a_header(
    tmp_path: Path, data: bytes
) -> None:
    report = probe(tmp_path, data, "picture.png")
    assert report["status"] == "unknown" and report["candidate"] is None


@pytest.mark.parametrize(
    ("data", "candidate"),
    [
        (PNG[:4], "PNG"),
        (PNG[:8], "PNG"),
        (PNG[:-1], "PNG"),
        (b"GIF89a", "GIF"),
        (b"GIF89a\1\0\1\0\x80\0\0" + bytes(5), "GIF"),
        (WAVE[:9], "RIFF"),
        (WAVE[:-1], "WAVE"),
        (SQLITE[:40], "SQLite 3"),
        (SQLITE[:-1], "SQLite 3"),
    ],
)
def test_missing_header_or_declared_data_stays_incomplete(
    tmp_path: Path, data: bytes, candidate: str
) -> None:
    report = probe(tmp_path, data)
    assert report["status"] == "incomplete" and report["candidate"] == candidate


@pytest.mark.parametrize(
    ("data", "candidate"),
    [
        (PNG[:12] + b"IDAT" + PNG[16:], "PNG"),
        (PNG[:-1] + b"\x54", "PNG"),
        (PNG[:16] + bytes(4) + PNG[20:], "PNG"),
        (b"GIF89a" + bytes(7), "GIF"),
        (b"GIF87a\1\0\1\0\x80\2\0" + bytes(6), "GIF"),
        (WAVE[:4] + b"\4\0\0\0" + WAVE[8:], "WAVE"),
        (WAVE[:16] + b"\xff\0\0\0" + WAVE[20:], "WAVE"),
        (WAVE[:22] + b"\0\0" + WAVE[24:], "WAVE"),
        (SQLITE[:16] + b"\x03\0" + SQLITE[18:], "SQLite 3"),
        (SQLITE[:21] + bytes(3) + SQLITE[24:], "SQLite 3"),
    ],
)
def test_magic_with_contradictory_fields_is_not_a_match(
    tmp_path: Path, data: bytes, candidate: str
) -> None:
    report = probe(tmp_path, data)
    assert report["status"] == "inconsistent" and report["candidate"] == candidate


def test_wave_with_a_leading_metadata_chunk_is_outside_the_probe(
    tmp_path: Path,
) -> None:
    data = b"RIFF\x2e\0\0\0WAVEJUNK\0\0\0\0" + WAVE[12:]
    report = probe(tmp_path, data)
    assert report["status"] == "unknown" and report["candidate"] is None


@pytest.mark.parametrize("bad", ["missing.gif", "."])
def test_unreadable_path_is_an_error_not_an_unknown_format(
    tmp_path: Path, bad: str
) -> None:
    result = run_cli(tmp_path, bad)
    assert result.returncode == 2 and not result.stdout
    assert bad in result.stderr and "Traceback" not in result.stderr
