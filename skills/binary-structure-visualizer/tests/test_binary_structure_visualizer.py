"""Verify passive coverage diagrams and exact half-open intervals via the CLI."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "binary_structure_visualizer.py"


def run(cwd: Path, path: Path) -> subprocess.CompletedProcess[str]:
    """Run from outside the skill; no input is interpreted as executable content."""
    assert SCRIPT.is_file(), f"Missing standalone CLI: {SCRIPT}"
    return subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, path],
        cwd=cwd,
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )


def diagram(cwd: Path, size: int, rows: list[tuple[str, int, int]]) -> dict[str, Any]:
    """Check the input remains the only file, with no generated active document."""
    path = cwd / "layout.json"
    raw = json.dumps(
        {
            "size": size,
            "ranges": [{"name": n, "start": a, "end": b} for n, a, b in rows],
        }
    ).encode()
    path.write_bytes(raw)
    result = run(cwd, path)
    assert result.returncode == 0 and not result.stderr
    assert list(cwd.iterdir()) == [path] and path.read_bytes() == raw
    return json.loads(result.stdout)


def test_worked_map_marks_overlap_and_counts_holes(tmp_path: Path) -> None:
    result = run(tmp_path, ROOT / "assets" / "layout.json")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["diagram"] == "AAAA..BBBB!!CC.." and report["mode"] == "bytes"
    assert report["legend"] == {"A": "Header", "B": "Tiles", "C": "Notes"}
    assert report["gap_bytes"] == 4 and report["overlap_bytes"] == 2
    assert report["spans"] == [
        {"range": [0, 4], "owners": ["A"]},
        {"range": [4, 6], "owners": []},
        {"range": [6, 10], "owners": ["B"]},
        {"range": [10, 12], "owners": ["B", "C"]},
        {"range": [12, 14], "owners": ["C"]},
        {"range": [14, 16], "owners": []},
    ]


def test_unsorted_ranges_and_touching_endpoints(tmp_path: Path) -> None:
    report = diagram(tmp_path, 6, [("second", 2, 6), ("first", 0, 2)])
    assert report["diagram"] == "BBAAAA"
    assert report["gap_bytes"] == report["overlap_bytes"] == 0


def test_identical_ranges_and_triple_coverage_count_each_byte_once(
    tmp_path: Path,
) -> None:
    report = diagram(
        tmp_path, 7, [("outer", 0, 7), ("inner", 1, 5), ("alias", 1, 5), ("tail", 5, 7)]
    )
    assert report["diagram"] == "A!!!!!!" and report["overlap_bytes"] == 6
    assert report["spans"][1:] == [
        {"range": [1, 5], "owners": ["A", "B", "C"]},
        {"range": [5, 7], "owners": ["A", "D"]},
    ]


def test_large_sparse_map_is_exact_and_bounded(tmp_path: Path) -> None:
    report = diagram(tmp_path, 10**12, [("last", 10**12 - 1, 10**12)])
    assert report["mode"] == "runs" and report["diagram"] == ".*999999999999 A*1"
    assert report["gap_bytes"] == 10**12 - 1


@pytest.mark.parametrize("size", [0, 3, 128])
def test_empty_inventory_is_all_gap_not_an_unknown_owner(
    tmp_path: Path, size: int
) -> None:
    report = diagram(tmp_path, size, [])
    assert report["diagram"] == "." * size and report["gap_bytes"] == size
    assert len(report["spans"]) == int(size > 0)


def test_large_manifest_is_rejected_before_parsing(tmp_path: Path) -> None:
    path = tmp_path / "oversized.json"
    path.write_bytes(b'{"size":0,"ranges":[]}' + b" " * 65536)
    result = run(tmp_path, path)
    assert result.returncode == 2 and not result.stdout
    assert "65536" in result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "doc",
    [
        None,
        b"{",
        b"\xff",
        b'{"size":0,"size":2,"ranges":[]}',
        {"size": False, "ranges": []},
        {"size": -1, "ranges": []},
        {"size": 2, "ranges": {}},
        {"size": 2, "ranges": [None]},
        *(
            {"size": 2, "ranges": [{"name": name, "start": a, "end": b}]}
            for name, a, b in [
                ("X", -1, 1),
                ("X", 1, 1),
                ("X", 2, 1),
                ("X", 0, 3),
                ("X", 0, True),
                ("X", 0, 1.0),
                ("<svg>", 0, 1),
                ("\x1b[31m", 0, 2),
                ("", 0, 1),
            ]
        ),
        {"size": 2, "ranges": [{"name": "x", "start": 0, "end": 2}] * 2},
        {
            "size": 1,
            "ranges": [{"name": f"x{i}", "start": 0, "end": 1} for i in range(27)],
        },
    ],
)
def test_invalid_and_nonpassive_maps_fail_cleanly(tmp_path: Path, doc: object) -> None:
    path = tmp_path / "bad.json"
    if doc is not None:
        path.write_bytes(doc if isinstance(doc, bytes) else json.dumps(doc).encode())
    result = run(tmp_path, path)
    assert result.returncode == 2 and not result.stdout
    assert "error:" in result.stderr and "Traceback" not in result.stderr
