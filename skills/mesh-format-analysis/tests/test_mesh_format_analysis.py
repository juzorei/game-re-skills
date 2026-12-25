"""Verify byte-exact interleaved positions, index bounds and drawn extents."""

import json
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "mesh_format_analysis.py"
POINT = struct.pack("<fff", 1, -2, 3)
TRI = bytes(6)


def run_cli(
    cwd: Path,
    vertices: bytes,
    indices: bytes,
    *,
    stride: int = 12,
    offset: int = 0,
    kind: str = "u16",
    as_hex: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Read inputs from a new directory and verify no output files appear."""
    assert SCRIPT.is_file(), f"Missing CLI: {SCRIPT}"
    files = {"positions.dat": vertices, "triangles.dat": indices}
    for name, data in files.items():
        (cwd / name).write_bytes(data)
    args = [
        sys.executable,
        "-I",
        "-B",
        SCRIPT,
        *files,
        "--stride",
        str(stride),
        "--offset",
        str(offset),
        "--index-type",
        kind,
    ]
    if as_hex:
        args.append("--hex")
    result = subprocess.run(
        args, cwd=cwd, text=True, capture_output=True, timeout=10, check=False
    )
    assert {p.name: p.read_bytes() for p in cwd.iterdir()} == files
    return result


def test_hex_sample_excludes_unreferenced_vertex_from_draw_bounds(
    tmp_path: Path,
) -> None:
    assets = ROOT / "assets"
    result = run_cli(
        tmp_path,
        (assets / "vertices.hex").read_bytes(),
        (assets / "indices.hex").read_bytes(),
        stride=16,
        offset=4,
        as_hex=True,
    )
    assert result.returncode == 0 and not result.stderr
    report = json.loads(result.stdout)
    assert report == {
        "vertex_count": 4,
        "index_count": 3,
        "triangle_count": 1,
        "index_min": 0,
        "index_max": 2,
        "referenced_vertices": 3,
        "last_position_end": 64,
        "bounds_all": [[-1, -2, 0], [10, 3, 5]],
        "bounds_indexed": [[-1, 0, 0], [2, 3, 1]],
    }


def test_raw_u32_repeated_indices_and_trailing_padding(tmp_path: Path) -> None:
    data = POINT + b"abcd" + struct.pack("<fff", -4, 6, -3) + b"efgh"
    result = run_cli(
        tmp_path, data, struct.pack("<III", 1, 1, 1), stride=16, kind="u32"
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["last_position_end"] == 28
    assert report["index_min"] == report["index_max"] == 1
    assert report["referenced_vertices"] == 1
    assert report["bounds_all"] == [[-4, -2, -3], [1, 6, 3]]
    assert report["bounds_indexed"] == [[-4, 6, -3], [-4, 6, -3]]


@pytest.mark.parametrize(
    ("stride", "offset"), [(0, 0), (-1, 0), (12, -1), (11, 0), (12, 1), (16, 5)]
)
def test_attribute_must_fit_in_one_record(
    tmp_path: Path, stride: int, offset: int
) -> None:
    result = run_cli(tmp_path, POINT * 4, TRI, stride=stride, offset=offset)
    assert result.returncode == 2 and not result.stdout
    assert "stride" in result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize(
    ("vertices", "indices", "reason"),
    [
        (b"", TRI, "vertex"),
        (POINT + b"x", TRI, "vertex"),
        (POINT, b"", "index"),
        (POINT, TRI + b"x", "index"),
        (POINT, bytes(4), "triangle"),
        (POINT, struct.pack("<HHH", 0, 0, 1), "index 2"),
        (POINT, struct.pack("<HHH", 65535, 0, 0), "index 0"),
        (POINT + struct.pack("<fff", 0, float("nan"), 2), TRI, "vertex 1"),
        (struct.pack("<fff", float("inf"), 1, 2), TRI, "vertex 0"),
    ],
)
def test_malformed_buffer_is_not_partially_reported(
    tmp_path: Path, vertices: bytes, indices: bytes, reason: str
) -> None:
    result = run_cli(tmp_path, vertices, indices)
    assert result.returncode == 2 and not result.stdout
    assert reason in result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize("data", [b"0x01", b"ff0", b"\xff"])
def test_hex_representation_is_explicit_and_strict(tmp_path: Path, data: bytes) -> None:
    result = run_cli(tmp_path, data, b"00" * 6, as_hex=True)
    assert result.returncode == 2 and not result.stdout
    assert "hex" in result.stderr and "Traceback" not in result.stderr
