"""Exercise the standalone JSON save comparison through its command line."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "savegame_diff.py"


def run_cli(cwd: Path, *args: str | Path) -> subprocess.CompletedProcess[str]:
    """Run from outside the skill with no project imports."""
    assert SCRIPT.is_file(), f"Missing standalone CLI: {SCRIPT}"
    return subprocess.run(
        [sys.executable, "-I", SCRIPT, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )


def compare(
    cwd: Path, before: str, after: str, control: str | None = None
) -> dict[str, Any]:
    """Compare literal JSON documents and verify that the inputs stay intact."""
    docs = {"before.json": before, "after.json": after}
    args = list(docs)
    if control is not None:
        docs["control.json"] = control
        args.extend(["--control", "control.json"])
    for name, data in docs.items():
        (cwd / name).write_bytes(data.encode())
    result = run_cli(cwd, *args)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert {p.name: p.read_bytes() for p in cwd.iterdir()} == {
        name: data.encode() for name, data in docs.items()
    }
    return json.loads(result.stdout)


def test_control_exposes_shared_changes_even_when_values_differ(tmp_path: Path) -> None:
    report = compare(
        tmp_path,
        '{"clock":0,"coins":3,"idle":0}',
        '{"clock":4,"coins":4,"idle":0}',
        '{"clock":5,"coins":3,"idle":1}',
    )
    assert report["control_used"] is True
    assert report["candidates"] == {"/coins": {"before": 3, "after": 4}}
    assert report["ambiguous"] == {"/clock": {"before": 0, "after": 4}}
    assert report["control_changes"] == {
        "/clock": {"before": 0, "after": 5},
        "/idle": {"before": 0, "after": 1},
    }


def test_control_overlap_includes_ancestors_not_siblings(tmp_path: Path) -> None:
    report = compare(
        tmp_path,
        '{"a":{"n":1},"ab":0,"b":{"n":1},"c":{"m":1}}',
        '{"a":{"n":2},"ab":1,"b":null,"c":{"m":2}}',
        '{"ab":0,"b":{"n":2},"c":{"m":1,"x":2}}',
    )
    assert set(report["ambiguous"]) == {"/a/n", "/b"}
    assert set(report["candidates"]) == {"/ab", "/c/m"}


def test_missing_is_not_null_and_booleans_are_not_numbers(tmp_path: Path) -> None:
    report = compare(
        tmp_path,
        '{"old":null,"x":true,"y":0,"z":1}',
        '{"new":null,"x":1,"y":false,"z":1.0}',
    )
    assert report["control_used"] is False
    assert report["ambiguous"] == report["control_changes"] == {}
    changes = report["candidates"]
    assert set(changes) == {"/old", "/new", "/x", "/y"}
    assert changes["/old"] == {"before": None}
    assert changes["/new"] == {"after": None}
    assert changes["/x"]["before"] is True and type(changes["/x"]["after"]) is int
    assert changes["/y"]["after"] is False and type(changes["/y"]["before"]) is int


def test_arrays_are_positional_and_keys_use_json_pointer_escaping(
    tmp_path: Path,
) -> None:
    report = compare(tmp_path, '{"a/b~":[1,2],"":[]}', '{"a/b~":[2],"":[null]}')
    assert report["candidates"] == {
        "/a~1b~0/0": {"before": 1, "after": 2},
        "/a~1b~0/1": {"before": 2},
        "//0": {"after": None},
    }


def test_null_control_and_root_replacement(tmp_path: Path) -> None:
    report = compare(tmp_path, '["a"]', '{"0":"a"}', "null")
    assert report["control_used"] is True
    assert report["ambiguous"] == {"": {"before": ["a"], "after": {"0": "a"}}}
    assert report["control_changes"][""]["after"] is None


def test_order_and_formatting_are_not_changes(tmp_path: Path) -> None:
    report = compare(tmp_path, '\ufeff{"a":1,"b":[]}', '{ "b": [], "a": 1 }')
    assert report["candidates"] == report["ambiguous"] == {}


@pytest.mark.parametrize(
    "data",
    [b"{", b"\xff", b'{"a":1,"a":2}', b"NaN", b"Infinity", b"1e400", b"[" * 2000, None],
)
def test_bad_control_fails_without_partial_json(
    tmp_path: Path, data: bytes | None
) -> None:
    (tmp_path / "ok.json").write_bytes(b"{}")
    if data is not None:
        (tmp_path / "bad.json").write_bytes(data)
    result = run_cli(tmp_path, "ok.json", "ok.json", "--control", "bad.json")
    assert result.returncode == 2 and result.stdout == ""
    assert "bad.json" in result.stderr and "Traceback" not in result.stderr


def test_bundled_pickup_example(tmp_path: Path) -> None:
    assets = ROOT / "assets"
    result = run_cli(
        tmp_path,
        assets / "before.json",
        assets / "after.json",
        "--control",
        assets / "idle.json",
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["candidates"] == {"/player/coins": {"before": 7, "after": 8}}
    assert report["ambiguous"] == {"/elapsed": {"before": 30, "after": 35}}
    assert report["control_changes"]["/elapsed"]["after"] == 36
