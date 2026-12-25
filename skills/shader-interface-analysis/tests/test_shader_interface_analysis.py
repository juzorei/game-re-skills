"""Check stage matching on published, decoded interface tables."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "shader_interface_analysis.py"
HEADER = "stage,location,component,scalar,lanes,name\n"


def run_cli(cwd: Path, data: bytes) -> subprocess.CompletedProcess[str]:
    """Run on an isolated reflection export and verify it was not rewritten."""
    assert SCRIPT.is_file(), f"Missing CLI: {SCRIPT}"
    path = cwd / "reflection.csv"
    path.write_bytes(data)
    result = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, path],
        cwd=cwd,
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )
    assert list(cwd.iterdir()) == [path] and path.read_bytes() == data
    return result


def test_example_compares_locations_and_types_not_variable_names(
    tmp_path: Path,
) -> None:
    result = run_cli(tmp_path, (ROOT / "assets/reflection.csv").read_bytes())
    assert result.returncode == 0 and not result.stderr
    report = json.loads(result.stdout)
    assert report["compatible"] is False
    assert report["slots"] == [
        {
            "location": 0,
            "component": 0,
            "vertex": "f32x2",
            "fragment": "f32x2",
            "status": "match",
        },
        {
            "location": 1,
            "component": 0,
            "vertex": "f32x3",
            "fragment": "f32x4",
            "status": "type_mismatch",
        },
        {
            "location": 2,
            "component": 0,
            "vertex": "u32x1",
            "fragment": None,
            "status": "unused_output",
        },
        {
            "location": 3,
            "component": 0,
            "vertex": None,
            "fragment": "u32x1",
            "status": "missing_output",
        },
    ]


def test_disjoint_components_and_unused_outputs_are_allowed(tmp_path: Path) -> None:
    rows = "frag_in,10,2,f32,2,\nvert_out,10,2,f32,2,uv\nvert_out,10,0,f32,2,x\nvert_out,2,0,u32,1,z"
    result = run_cli(tmp_path, ("\ufeff" + HEADER + rows).encode())
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["compatible"] is True
    assert [(s["location"], s["component"], s["status"]) for s in report["slots"]] == [
        (2, 0, "unused_output"),
        (10, 0, "unused_output"),
        (10, 2, "match"),
    ]


def test_integer_signedness_and_component_start_matter(tmp_path: Path) -> None:
    rows = "vert_out,1,0,u32,1,a\nfrag_in,1,0,i32,1,a\nvert_out,2,0,f32,2,b\nfrag_in,2,1,f32,2,b"
    result = run_cli(tmp_path, (HEADER + rows).encode())
    assert result.returncode == 0, result.stderr
    assert [s["status"] for s in json.loads(result.stdout)["slots"]] == [
        "type_mismatch",
        "unused_output",
        "missing_output",
    ]


@pytest.mark.parametrize(
    "row",
    [
        "vert_out,1,1,f32,1,overlap",
        "frag_in,0,0,f32,2,duplicate",
        "vert_out,2,3,f32,2,crosses",
        "frag_in,3,0,f64,1,unsupported",
        "vert_out,-1,0,f32,1,negative",
        "vert_out,1,0,f32,0,zero",
        "vert_out,2,0,f32,5,wide",
        "other,4,0,f32,2,unknown",
        "vert_out,4,0,f32,2",
        'frag_in,2,0,f32,1,"open',
        "frag_in,2,0,f32,1,bad\0name",
    ],
)
def test_invalid_or_overlapping_reflection_is_rejected(
    tmp_path: Path, row: str
) -> None:
    result = run_cli(
        tmp_path,
        (HEADER + "vert_out,1,0,f32,2,a\nfrag_in,0,0,f32,2,b\n" + row).encode(),
    )
    assert result.returncode == 2 and not result.stdout
    assert result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\x03\x02\x23\x07",
        HEADER.encode(),
        (HEADER + "vert_out,0,0,f32,1,x").encode(),
        b"stage,stage\na,b",
    ],
)
def test_require_two_decoded_interfaces(tmp_path: Path, data: bytes) -> None:
    result = run_cli(tmp_path, data)
    assert (
        result.returncode == 2
        and not result.stdout
        and "Traceback" not in result.stderr
    )
