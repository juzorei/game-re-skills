"""Check numeric bit layouts against hand-split words through the CLI."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "binary_bitfield_layout.py"
EXAMPLE = ROOT / "assets" / "records.dat"
FIELDS = ("mode:0:3", "bias:3:4:signed", "count:7:5")


def run_cli(cwd: Path, *args: str | Path) -> subprocess.CompletedProcess[str]:
    """Invoke the helper with an unrelated current working directory."""
    assert SCRIPT.is_file(), f"Missing standalone CLI: {SCRIPT}"
    return subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )


def layout(
    path: Path,
    fields: tuple[str, ...] = FIELDS,
    offset: str = "1",
    length: str = "2",
    byte_order: str = "little",
    bit_order: str = "lsb0",
) -> list[str | Path]:
    """Build a command with explicit byte and bit conventions."""
    args: list[str | Path] = [
        path,
        "--offset",
        offset,
        "--length",
        length,
        "--byte-order",
        byte_order,
        "--bit-order",
        bit_order,
    ]
    for spec in fields:
        args.extend(["--field", spec])
    return args


def read_report(cwd: Path, args: list[str | Path]) -> dict[str, Any]:
    """Parse one successful JSON response and reject stray diagnostics."""
    result = run_cli(cwd, *args)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    return json.loads(result.stdout)


@pytest.mark.parametrize("offset", ["1", "01", "0x1"])
def test_example_decodes_cross_byte_field_and_nonzero_padding(tmp_path: Path, offset: str) -> None:
    report = read_report(tmp_path, layout(EXAMPLE, offset=offset))
    assert report["offset"] == 1 and report["length"] == 2
    assert report["bytes_hex"] == "d26d"
    assert report["fields"] == {
        "mode": {"range": [0, 3], "signed": False, "value": 2},
        "bias": {"range": [3, 7], "signed": True, "value": -6},
        "count": {"range": [7, 12], "signed": False, "value": 27},
    }
    assert report["padding"] == [{"range": [12, 16], "value": 6}]


def test_second_word_is_an_independent_zero_padding_reference(tmp_path: Path) -> None:
    report = read_report(tmp_path, layout(EXAMPLE, offset="0x3"))
    assert report["bytes_hex"] == "1202"
    assert report["fields"]["mode"]["value"] == 2
    assert report["fields"]["bias"]["value"] == 2
    assert report["fields"]["count"]["value"] == 4
    assert report["padding"] == [{"range": [12, 16], "value": 0}]


@pytest.mark.parametrize(
    ("byte_order", "bit_order", "expected"),
    [
        ("little", "lsb0", (2, -6, 27, 6)),  # 0110 11011 1010 010
        ("little", "msb0", (3, 6, 29, 2)),  # 011 0110 11101 0010
        ("big", "lsb0", (5, -3, 4, 13)),  # 1101 00100 1101 101
        ("big", "msb0", (6, -7, 6, 13)),  # 110 1001 00110 1101
    ],
)
def test_byte_and_bit_orders_are_independent(
    tmp_path: Path, byte_order: str, bit_order: str, expected: tuple[int, ...]
) -> None:
    path = tmp_path / "input.dat"
    path.write_bytes(b"\x00\xd2\x6d\xff")
    report = read_report(
        tmp_path, layout(path, byte_order=byte_order, bit_order=bit_order)
    )
    assert report["byte_order"] == byte_order and report["bit_order"] == bit_order
    values = tuple(report["fields"][key]["value"] for key in ("mode", "bias", "count"))
    assert (*values, report["padding"][0]["value"]) == expected
    assert list(tmp_path.iterdir()) == [path]
    assert path.read_bytes() == b"\x00\xd2\x6d\xff"


def test_gaps_include_leading_internal_and_trailing_bits(tmp_path: Path) -> None:
    sample = tmp_path / "gaps"
    sample.write_bytes(b"\xa5")
    report = read_report(tmp_path, layout(sample, ("hi:6:1", "lo:1:2"), "0", "1"))
    assert report["fields"]["lo"]["value"] == 2
    assert report["fields"]["hi"]["value"] == 0
    assert report["padding"] == [
        {"range": [0, 1], "value": 1},
        {"range": [3, 6], "value": 4},
        {"range": [7, 8], "value": 1},
    ]


def test_exact_eof_and_full_signed_word(tmp_path: Path) -> None:
    sample = tmp_path / "signed"
    sample.write_bytes(bytes(7) + b"\x80")
    report = read_report(tmp_path, layout(sample, ("x:0:64:signed",), "0", "8"))
    assert report["fields"]["x"]["value"] == -(2**63)
    assert report["padding"] == []


@pytest.mark.parametrize(
    "args",
    [
        layout(EXAMPLE, ()),
        layout(EXAMPLE, ("a:0:3", "a:3:4")),
        layout(EXAMPLE, ("a:2:6", "b:1:2")),
        layout(EXAMPLE, ("a:15:2",)),
        layout(EXAMPLE, ("a:0:0",)),
        layout(EXAMPLE, ("a:-1:1",)),
        layout(EXAMPLE, (":0:1",)),
        layout(EXAMPLE, ("a:0:1:float",)),
        layout(EXAMPLE, ("a:1",)),
        layout(EXAMPLE, offset="-1"),
        layout(EXAMPLE, offset="5"),
        layout(EXAMPLE, offset="9" * 40),
        layout(EXAMPLE, length="0"),
        layout(EXAMPLE, length="9"),
        layout(EXAMPLE, byte_order="native"),
        layout(EXAMPLE, bit_order="auto"),
        layout(ROOT / "assets" / "missing.dat"),
        layout(ROOT / "assets"),
    ],
)
def test_invalid_layout_or_short_read_is_not_partial_success(
    tmp_path: Path, args: list[str | Path]
) -> None:
    result = run_cli(tmp_path, *args)
    assert result.returncode == 2 and not result.stdout
    assert "error:" in result.stderr and "Traceback" not in result.stderr
