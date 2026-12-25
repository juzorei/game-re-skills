"""Test wire boundaries without importing a generated message class."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "protobuf_wire_analysis.py"


def run_cli(
    cwd: Path, data: bytes | None, *args: str
) -> subprocess.CompletedProcess[str]:
    """Invoke the CLI on a local copy and verify no files were written."""
    assert SCRIPT.is_file(), f"Missing standalone CLI: {SCRIPT}"
    path = cwd / "sample.pb"
    if data is not None:
        path.write_bytes(data)
    result = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, path, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert list(cwd.iterdir()) == ([] if data is None else [path])
    if data is not None:
        assert path.read_bytes() == data
    return result


def inspect(cwd: Path, data: bytes, *args: str) -> dict[str, Any]:
    """Read one complete JSON report."""
    result = run_cli(cwd, data, *args)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    return json.loads(result.stdout)


def test_hex_example_keeps_len_opaque(tmp_path: Path) -> None:
    example = (ROOT / "assets" / "sample.hex").read_bytes()
    report = inspect(tmp_path, example, "--hex")
    assert report == {
        "message_bytes": 12,
        "fields": [
            {
                "offset": 0,
                "field_number": 1,
                "wire_type": 0,
                "size_bytes": 3,
                "payload_bytes": 2,
            },
            {
                "offset": 3,
                "field_number": 2,
                "wire_type": 2,
                "size_bytes": 4,
                "payload_bytes": 2,
            },
            {
                "offset": 7,
                "field_number": 3,
                "wire_type": 5,
                "size_bytes": 5,
                "payload_bytes": 4,
            },
        ],
    }


def test_multi_byte_tag_and_length_are_not_payload(tmp_path: Path) -> None:
    data = b"\x82\x01\x80\x01" + b"x" * 128 + b"\x82\x01\0" + b"\x09" + b"z" * 8
    assert inspect(tmp_path, data) == {
        "message_bytes": 144,
        "fields": [
            {
                "offset": 0,
                "field_number": 16,
                "wire_type": 2,
                "size_bytes": 132,
                "payload_bytes": 128,
            },
            {
                "offset": 132,
                "field_number": 16,
                "wire_type": 2,
                "size_bytes": 3,
                "payload_bytes": 0,
            },
            {
                "offset": 135,
                "field_number": 1,
                "wire_type": 1,
                "size_bytes": 9,
                "payload_bytes": 8,
            },
        ],
    }


def test_maximum_field_number_and_ten_byte_value(tmp_path: Path) -> None:
    report = inspect(tmp_path, bytes.fromhex("f8 ff ff ff 0f") + b"\xff" * 9 + b"\x01")
    assert report["fields"] == [
        {
            "offset": 0,
            "field_number": 536870911,
            "wire_type": 0,
            "size_bytes": 15,
            "payload_bytes": 10,
        }
    ]


def test_empty_wire_message_has_no_observations(tmp_path: Path) -> None:
    assert inspect(tmp_path, b"") == {"message_bytes": 0, "fields": []}


@pytest.mark.parametrize(
    "suffix",
    [
        b"\0",  # field zero
        b"\x80",  # partial tag
        b"\x80\x80\x80\x80\x10\x01",  # field exceeds 29 bits
        b"\x08\x80",  # partial value
        b"\x08" + b"\xff" * 9 + b"\x02",  # uint64 overflow
        b"\x08" + b"\x80" * 10 + b"\x00",  # eleven-byte varint
        b"\x09" + bytes(7),
        b"\x0a\x81",  # partial length
        b"\x0a\x03ab",  # truncated LEN
        b"\x0a\xff\xff\xff\xff\x0f",  # impossible length
        b"\x0b\x0c",  # unsupported group, even when balanced
        b"\x0c",
        b"\x0d" + bytes(3),
        b"\x0e",
        b"\x0f",
    ],
)
def test_bad_tail_never_yields_a_partial_map(tmp_path: Path, suffix: bytes) -> None:
    result = run_cli(tmp_path, b"\x08\x01" + suffix)
    assert result.returncode == 2 and result.stdout == ""
    assert "offset" in result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize("data", [b"ab c", b"zz", b"\xff", None])
def test_bad_hex_and_missing_file_fail_cleanly(
    tmp_path: Path, data: bytes | None
) -> None:
    result = run_cli(tmp_path, data, "--hex")
    assert result.returncode == 2 and result.stdout == ""
    assert result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "data", [b"\x08\0" * 10001, bytes(1048577)], ids=["fields", "bytes"]
)
def test_limit_is_an_error_not_silent_truncation(tmp_path: Path, data: bytes) -> None:
    result = run_cli(tmp_path, data)
    assert result.returncode == 2 and result.stdout == ""
    assert "limit" in result.stderr and "Traceback" not in result.stderr
