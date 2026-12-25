"""Test bounded one-stream verification without extracting files or emitting payloads."""

import gzip
import json
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "compression_format_analysis.py"


def run(cwd: Path, path: Path) -> subprocess.CompletedProcess[str]:
    """Invoke only the trusted CLI, not the stream being checked."""
    assert SCRIPT.is_file(), f"Missing standalone CLI: {SCRIPT}"
    return subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, path],
        cwd=cwd,
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )


def probe(cwd: Path, data: bytes) -> subprocess.CompletedProcess[str]:
    """Use a misleading suffix and ensure no output file is created."""
    path = cwd / "payload.zip"
    path.write_bytes(data)
    result = run(cwd, path)
    assert list(cwd.iterdir()) == [path] and path.read_bytes() == data
    return result


@pytest.mark.parametrize(
    ("wrapper", "length", "checks"),
    [("gzip", 25, ["crc32", "isize"]), ("zlib", 13, ["adler32"])],
)
def test_synthetic_streams_return_counts_not_content(
    tmp_path: Path, wrapper: str, length: int, checks: list[str]
) -> None:
    result = run(tmp_path, ROOT / "assets" / f"{wrapper}.dat")
    assert result.returncode == 0 and not result.stderr
    assert json.loads(result.stdout) == {
        "wrapper": wrapper,
        "input_bytes": length,
        "output_bytes": 5,
        "verified": checks,
    }


@pytest.mark.parametrize("length", [0, 1, 262144])
@pytest.mark.parametrize("wrapper", ["gzip", "zlib"])
def test_empty_payload_and_output_cap_are_inclusive(
    tmp_path: Path, length: int, wrapper: str
) -> None:
    data = b"Z" * length
    wrapped = gzip.compress(data, mtime=0) if wrapper == "gzip" else zlib.compress(data)
    result = probe(tmp_path, wrapped)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["output_bytes"] == length and report["wrapper"] == wrapper


def test_optional_filename_is_not_used_as_a_path(tmp_path: Path) -> None:
    raw = gzip.compress(b"only a test", mtime=0)
    named = raw[:3] + b"\x08" + raw[4:10] + b"do-not-create.txt\0" + raw[10:]
    result = probe(tmp_path, named)
    assert result.returncode == 0, result.stderr
    assert "do-not-create" not in result.stdout and "only a test" not in result.stdout
    assert json.loads(result.stdout)["output_bytes"] == 11


def test_exact_input_limit_can_contain_a_valid_stream(tmp_path: Path) -> None:
    raw = gzip.compress(b"", mtime=0)
    extra = 65536 - len(raw) - 2
    field = b"xy" + (extra - 4).to_bytes(2, "little") + bytes(extra - 4)
    data = (
        raw[:3] + b"\x04" + raw[4:10] + extra.to_bytes(2, "little") + field + raw[10:]
    )
    result = probe(tmp_path, data)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["input_bytes"] == 65536


@pytest.mark.parametrize("wrapper", ["gzip", "zlib"])
@pytest.mark.parametrize(
    "case", ["truncated", "checksum", "second", "trailing", "output-limit"]
)
def test_single_stream_integrity_and_quotas(
    tmp_path: Path, wrapper: str, case: str
) -> None:
    payload = b"x" * (262145 if case == "output-limit" else 5)
    raw = (
        gzip.compress(payload, mtime=0) if wrapper == "gzip" else zlib.compress(payload)
    )
    if case == "truncated":
        raw = raw[:-1]
    elif case == "checksum":
        i = len(raw) - (8 if wrapper == "gzip" else 4)
        raw = raw[:i] + bytes([raw[i] ^ 1]) + raw[i + 1 :]
    elif case == "second":
        raw += raw
    elif case == "trailing":
        raw += b"\0"
    result = probe(tmp_path, raw)
    assert result.returncode == 2 and result.stdout == ""
    assert "error:" in result.stderr and "Traceback" not in result.stderr
    if case == "output-limit":
        assert "262144" in result.stderr


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"P",
        b"PK\x03\x04",
        b"\x78\x9c",
        b"\x78\x9d",
        b"\x78\x20" + bytes(8),
        b"\x1f\x8b\x08\xe0" + bytes(18),
        b"\x1f\x8b\x07\0" + bytes(20),
        gzip.compress(b"test", mtime=0)[:-4] + bytes(4),
        zlib.compress(b"text")[2:-4],
    ],
)
def test_bad_headers_unsupported_streams_and_wrong_size_are_rejected(
    tmp_path: Path, data: bytes
) -> None:
    result = probe(tmp_path, data)
    assert result.returncode == 2 and not result.stdout
    assert "error:" in result.stderr and "Traceback" not in result.stderr


def test_excess_input_is_rejected_before_decompression(tmp_path: Path) -> None:
    result = probe(tmp_path, bytes(65537))
    assert result.returncode == 2 and not result.stdout
    assert "65536" in result.stderr and "Traceback" not in result.stderr


def test_missing_input_is_a_usage_error(tmp_path: Path) -> None:
    result = run(tmp_path, tmp_path / "absent.dat")
    assert result.returncode == 2 and not result.stdout
    assert "absent.dat" in result.stderr and "Traceback" not in result.stderr
