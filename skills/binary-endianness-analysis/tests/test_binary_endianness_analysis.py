"""Check integer byte-order evidence via the isolated read-only CLI."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "binary_endianness_analysis.py"
EXAMPLE = ROOT / "assets" / "counts.dat"


def run(cwd: Path, path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run the tool from a separate directory without importing project code."""
    assert SCRIPT.is_file(), f"Missing standalone CLI: {SCRIPT}"
    return subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, path, *args],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )


def test_sample_prediction_and_separate_control(tmp_path: Path) -> None:
    result = run(
        tmp_path, EXAMPLE, "--sample", "1:u16:0x1234", "--control", "3:u32:255"
    )
    assert result.returncode == 0 and not result.stderr
    report = json.loads(result.stdout)
    assert report["sample_orders"] == report["control_orders"] == ["little"]
    assert report["result"] == "little"
    sample, control = report["probes"]
    assert sample == {
        "role": "sample",
        "offset": 1,
        "type": "u16",
        "expected": 4660,
        "bytes_hex": "3412",
        "little": 4660,
        "big": 13330,
        "matches": ["little"],
    }
    assert control["role"] == "control" and control["big"] == 4278190080
    assert control["little"] == 255 and control["matches"] == ["little"]


@pytest.mark.parametrize(
    ("data", "probe", "expected"),
    [
        (b"\xff\xfe", "0:i16:-2", "big"),
        (b"\x01\x00\x00\x00\x00\x00\x00\x00", "0:u64:1", "little"),
        (b"\x00\x80", "0:i16:-32768", "little"),
        (b"\x7f", "0:u8:127", "ambiguous"),
        (b"\x5a\x5a", "0:u16:0x5a5a", "ambiguous"),
        (b"\x01\x00", "0:u16:2", "inconsistent"),
    ],
)
def test_uncontrolled_orders_include_ambiguous_and_neither(
    tmp_path: Path, data: bytes, probe: str, expected: str
) -> None:
    path = tmp_path / "probe.dat"
    path.write_bytes(data)
    result = run(tmp_path, path, "--sample", probe)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["result"] == expected and report["control_orders"] is None
    assert path.read_bytes() == data and list(tmp_path.iterdir()) == [path]


def test_disagreeing_control_does_not_get_outvoted(tmp_path: Path) -> None:
    result = run(
        tmp_path,
        EXAMPLE,
        "--sample",
        "1:u16:4660",
        "--sample",
        "3:u32:255",
        "--control",
        "0x8:u16:0x5a5a",
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["control_orders"] == ["little", "big"]
    other = run(
        tmp_path, EXAMPLE, "--sample", "1:u16:4660", "--control", "3:u32:4278190080"
    )
    assert other.returncode == 0, other.stderr
    report = json.loads(other.stdout)
    assert report["sample_orders"] == ["little"] and report["control_orders"] == ["big"]
    assert report["result"] == "inconsistent"


def test_only_control_discriminates(tmp_path: Path) -> None:
    result = run(
        tmp_path, EXAMPLE, "--sample", "8:u16:0x5a5a", "--control", "1:u16:4660"
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["sample_orders"] == ["little", "big"]
    assert report["result"] == "little" and report["control_orders"] == ["little"]


@pytest.mark.parametrize(
    "args",
    [
        (),
        ("--sample", "1:u16"),
        ("--sample", "1:f32:1"),
        ("--sample", "1:i16:32768"),
        ("--sample", "1:u16:-1"),
        ("--sample", "-1:u16:0"),
        ("--sample", "9:u16:1"),
        ("--sample", "9" * 40 + ":u16:1"),
        ("--sample", "1:u16:4660", "--control", "2:u16:1"),
        ("--sample", "1:u16:4660", "--sample", "1:u16:4660"),
    ],
)
def test_invalid_or_overlapping_probe_is_not_a_control(
    tmp_path: Path, args: tuple[str, ...]
) -> None:
    result = run(tmp_path, EXAMPLE, *args)
    assert result.returncode == 2 and not result.stdout
    assert "error:" in result.stderr and "Traceback" not in result.stderr


def test_missing_file_is_not_an_inconsistent_result(tmp_path: Path) -> None:
    result = run(tmp_path, tmp_path / "absent.dat", "--sample", "0:u16:0")
    assert result.returncode == 2 and not result.stdout
    assert "absent.dat" in result.stderr and "Traceback" not in result.stderr
