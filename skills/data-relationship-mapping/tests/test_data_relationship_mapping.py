"""Black-box evidence checks for a proposed child-to-parent CSV link."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "data_relationship_mapping.py"


def run_cli(
    cwd: Path, child: bytes, parent: bytes | None
) -> subprocess.CompletedProcess[str]:
    """Check both files and the working directory for side effects."""
    assert SCRIPT.is_file(), f"Missing standalone CLI: {SCRIPT}"
    inputs = {"drops.csv": child}
    if parent is not None:
        inputs["items.csv"] = parent
    for name, data in inputs.items():
        (cwd / name).write_bytes(data)
    result = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, "drops.csv", "item_id", "items.csv", "id"],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert {p.name: p.read_bytes() for p in cwd.iterdir()} == inputs
    return result


def compare(cwd: Path, child: str, parent: str) -> dict[str, Any]:
    """Read one aggregate report from a successful invocation."""
    result = run_cli(cwd, child.encode(), parent.encode())
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    return json.loads(result.stdout)


def test_example_separates_repeated_keys_orphans_and_ambiguous_rows(
    tmp_path: Path,
) -> None:
    assets = ROOT / "assets"
    assert compare(
        tmp_path,
        (assets / "drops.csv").read_text(encoding="utf-8"),
        (assets / "items.csv").read_text(encoding="utf-8"),
    ) == {
        "child": {
            "column": "item_id",
            "rows": 6,
            "blank_rows": 1,
            "distinct_keys": 3,
            "repeated_keys": 2,
            "extra_rows": 2,
        },
        "parent": {
            "column": "id",
            "rows": 4,
            "blank_rows": 0,
            "distinct_keys": 3,
            "repeated_keys": 1,
            "extra_rows": 1,
        },
        "unique_match_rows": 2,
        "ambiguous_rows": 1,
        "orphan_rows": 2,
        "orphan_keys": 1,
        "unreferenced_parent_keys": 1,
        "verdict": "contradicted",
    }


def test_repeated_children_and_unused_parents_are_allowed(tmp_path: Path) -> None:
    report = compare(
        tmp_path, '\ufeffa,item_id\nq,"x,y"\nb,"x,y"\nc,"x,y"', 'id\n"x,y"\nz'
    )
    assert report["verdict"] == "consistent"
    assert report["child"]["repeated_keys"] == 1
    assert report["child"]["extra_rows"] == 2
    assert report["unique_match_rows"] == 3
    assert report["unreferenced_parent_keys"] == 1


def test_compare_literal_strings_do_not_invent_matches(tmp_path: Path) -> None:
    report = compare(tmp_path, "item_id\n01\na\nX \n0\nNULL", "id\n1\nA\nX\n0\nNULL")
    assert report["verdict"] == "contradicted"
    assert report["unique_match_rows"] == 2
    assert report["orphan_rows"] == report["orphan_keys"] == 3
    assert report["child"]["blank_rows"] == 0


def test_unreferenced_duplicate_still_breaks_parent_uniqueness(tmp_path: Path) -> None:
    report = compare(tmp_path, "item_id\na", "id\na\nb\nb")
    assert report["verdict"] == "contradicted"
    assert report["ambiguous_rows"] == report["orphan_rows"] == 0
    assert report["parent"]["repeated_keys"] == 1


@pytest.mark.parametrize(
    ("child", "parent"),
    [("", "a"), ("a", ""), ('""', '""'), ("a\n  ", "a"), ("a", "a\n \n ")],
)
def test_missing_evidence_is_not_positive_support(
    tmp_path: Path, child: str, parent: str
) -> None:
    report = compare(tmp_path, "item_id\n" + child, "id\n" + parent)
    assert report["verdict"] == "inconclusive"
    assert report["parent"]["repeated_keys"] == 0
    assert report["ambiguous_rows"] == 0
    assert report["unique_match_rows"] == int("a" in child and "a" in parent)


@pytest.mark.parametrize(
    "bad",
    [
        None,
        b"",
        b"other\nx",
        b"id,id\na,b",
        b"id, \na,b",
        b"id\na,b",
        b"id,x\na",
        b'id\n"open',
        b"id\na\x00",
        b"id\n\xff",
        b"id\n\n",
    ],
)
def test_bad_parent_has_no_partial_report(tmp_path: Path, bad: bytes | None) -> None:
    result = run_cli(tmp_path, b"item_id\nx", bad)
    assert result.returncode == 2 and result.stdout == ""
    assert "items.csv" in result.stderr and "Traceback" not in result.stderr


def test_bad_child_is_not_skipped(tmp_path: Path) -> None:
    result = run_cli(tmp_path, b"item_id\na\nb,extra", b"id\na")
    assert result.returncode == 2 and result.stdout == ""
    assert "drops.csv" in result.stderr and "Traceback" not in result.stderr
