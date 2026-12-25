"""Exercise only the isolated function-table CLI, never a Wasm runtime."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "wasm_module_analysis.py"


def run(cwd: Path, before: Path, after: Path) -> subprocess.CompletedProcess[str]:
    """Capture both channels from a fresh isolated interpreter."""
    assert SCRIPT.is_file(), f"Missing CLI: {SCRIPT}"
    return subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, before, after],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def tables(**updates: object) -> dict[str, Any]:
    """Return a normalized module containing one imported and one local function."""
    return {
        "types": [
            {"params": [], "results": ["i32"]},
            {"params": ["v128"], "results": ["i32", "i64"]},
        ],
        "imports": [{"module": "host", "name": "tick", "type": 0}],
        "functions": [1],
        "exports": [{"name": "step", "func": 1}],
        **updates,
    }


def compare(cwd: Path, old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """Check valid reports, input immutability and absence of generated files."""
    inputs = {
        cwd / "a.json": json.dumps(old).encode(),
        cwd / "b.json": json.dumps(new).encode(),
    }
    for path, data in inputs.items():
        path.write_bytes(data)
    result = run(cwd, *inputs)
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    assert {p: p.read_bytes() for p in cwd.iterdir()} == inputs
    return json.loads(result.stdout)


def test_bundled_example_resolves_import_prefix_and_reexport(tmp_path: Path) -> None:
    result = run(tmp_path, ROOT / "assets/before.json", ROOT / "assets/after.json")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["imports"] == [
        {"module": "log", "name": "mark", "before": [], "after": ["(i32)->()"]},
        {
            "module": "ui",
            "name": "notify",
            "before": ["(i32)->()"],
            "after": ["(i64)->()"],
        },
    ]
    assert report["exports"] == [
        {"name": "clear", "after": "(i32)->()"},
        {"name": "reset", "before": "(i32)->()"},
        {"name": "step", "before": "(f32,i32)->(i32)", "after": "(i32,f32)->(i32)"},
    ]
    assert report["resolved"]["before"]["stamp"] == {
        "func": 1,
        "type": 2,
        "signature": "()->(i64)",
    }
    assert report["resolved"]["after"]["stamp"] == {
        "func": 0,
        "type": 0,
        "signature": "()->(i64)",
    }
    assert report["resolved"]["after"]["step"]["func"] == 4


def test_repeated_import_name_is_a_multiset_and_aliases_are_legal(
    tmp_path: Path,
) -> None:
    a = {"module": "m.n", "name": "p", "type": 0}
    b = {"module": "m", "name": "n.p", "type": 1}
    aliases = [{"name": "", "func": 0}, {"name": "dup", "func": 0}]
    report = compare(
        tmp_path,
        tables(imports=[a, b, a], exports=aliases),
        tables(imports=[a, b], exports=aliases),
    )
    assert report["imports"] == [
        {
            "module": "m.n",
            "name": "p",
            "before": ["()->(i32)", "()->(i32)"],
            "after": ["()->(i32)"],
        }
    ]
    assert report["exports"] == []
    assert report["resolved"]["before"][""] == report["resolved"]["before"]["dup"]


def test_reindexing_and_equal_type_rows_do_not_change_the_contract(
    tmp_path: Path,
) -> None:
    original = tables()
    new = tables(
        types=original["types"] + [original["types"][1]],
        functions=[0, 2],
        exports=[{"name": "step", "func": 2}],
    )
    report = compare(tmp_path, original, new)
    assert report["imports"] == report["exports"] == []
    assert report["resolved"]["after"]["step"]["signature"] == "(v128)->(i32,i64)"


def test_empty_module_and_removed_import(tmp_path: Path) -> None:
    report = compare(
        tmp_path, tables(), tables(types=[], imports=[], functions=[], exports=[])
    )
    assert report["imports"] == [
        {"module": "host", "name": "tick", "before": ["()->(i32)"], "after": []}
    ]
    assert report["exports"] == [{"name": "step", "before": "(v128)->(i32,i64)"}]


@pytest.mark.parametrize(
    ("section", "bad"),
    [
        ("types", {}),
        ("types", [None]),
        ("types", [{"params": "i32", "results": []}]),
        ("types", [{"params": [], "results": ["u64"]}]),
        ("types", [{"params": [[]], "results": []}]),
        ("types", [{"params": []}]),
        ("imports", [{"module": "h", "name": None, "type": 0}]),
        ("imports", [{"module": 0, "name": "x", "type": 0}]),
        ("imports", [{"module": "h", "name": "x", "type": -1}]),
        ("imports", [{"module": "h", "name": "x", "type": 2}]),
        ("imports", [{"module": "h", "name": "x", "type": False}]),
        ("functions", [1, 2]),
        ("functions", [True]),
        ("functions", [1.0]),
        ("exports", [{"name": "x", "func": 0}, {"name": "x", "func": 1}]),
        ("exports", [{"name": "x", "func": -1}]),
        ("exports", [{"name": "x", "func": 2}]),
        ("exports", [{"name": "x", "func": True}]),
        ("exports", [{"name": "x", "kind": "memory", "func": 0}]),
    ],
)
def test_refuse_invalid_or_ambiguous_tables(
    tmp_path: Path, section: str, bad: object
) -> None:
    before, after = tmp_path / "a.json", tmp_path / "b.json"
    before.write_bytes(json.dumps(tables()).encode())
    after.write_bytes(json.dumps(tables(**{section: bad})).encode())
    result = run(tmp_path, before, after)
    assert result.returncode == 2 and not result.stdout
    assert section in result.stderr and "b.json" in result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "data", [None, b"\xff", b"{}", b"[", b"Infinity", b'{"a":0,"a":0}']
)
def test_refuse_bad_document_without_partial_output(
    tmp_path: Path, data: bytes | None
) -> None:
    path = tmp_path / "bad.json"
    if data is not None:
        path.write_bytes(data)
    result = run(tmp_path, path, ROOT / "assets/after.json")
    assert result.returncode == 2 and not result.stdout
    assert "bad.json" in result.stderr and "Traceback" not in result.stderr
    if data and b'"a"' in data:
        assert "duplicate" in result.stderr
