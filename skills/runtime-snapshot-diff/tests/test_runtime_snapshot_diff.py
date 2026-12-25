"""Exercise the snapshot CLI from outside its directory."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "runtime_snapshot_diff.py"


def snapshot(sample: int, **changes: object) -> dict[str, Any]:
    """Build a minimal export with optional test-specific replacements."""
    return {
        "engine": "unity",
        "session": "lab-1",
        "sample": sample,
        "memory_bytes": {},
        "objects": [],
        **changes,
    }


def run(cwd: Path, before: Path, after: Path) -> subprocess.CompletedProcess[str]:
    """Run only the standalone script with an isolated interpreter."""
    assert SCRIPT.is_file(), f"Missing CLI: {SCRIPT}"
    return subprocess.run(
        [sys.executable, "-I", SCRIPT, before, after],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def compare(cwd: Path, before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Verify JSON output and that the CLI leaves the input directory intact."""
    files = {cwd / "before.json": before, cwd / "after.json": after}
    originals = {path: json.dumps(doc).encode() for path, doc in files.items()}
    for path, data in originals.items():
        path.write_bytes(data)
    result = run(cwd, *files)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert {p: p.read_bytes() for p in cwd.iterdir()} == originals
    return json.loads(result.stdout)


@pytest.mark.parametrize("engine", ["unity", "unreal", "godot"])
def test_match_by_id_not_position(tmp_path: Path, engine: str) -> None:
    stable = {"id": "player", "fields": {"label": "ready"}}
    before = [stable, {"id": "crate", "fields": {"y": 1.5}}, {"id": "a", "fields": {}}]
    after = [{"id": "b", "fields": {}}, {"id": "crate", "fields": {"y": 2}}, stable]
    report = compare(
        tmp_path,
        snapshot(0, engine=engine, objects=before),
        snapshot(4, engine=engine, objects=after),
    )
    assert report["engine"] == engine and report["session"] == "lab-1"
    assert report["sample"] == {"before": 0, "after": 4}
    assert report["added_ids"] == ["b"] and report["removed_ids"] == ["a"]
    assert report["field_changes"] == {"crate": {"y": {"before": 1.5, "after": 2}}}


def test_null_absence_and_boolean_types(tmp_path: Path) -> None:
    old = {"gone": None, "active": True, "state": 0, "same": 2, "nil": None}
    new = {"added": None, "active": 1, "state": False, "same": 2.0, "nil": None}
    report = compare(
        tmp_path,
        snapshot(1, objects=[{"id": "0", "fields": old}]),
        snapshot(2, objects=[{"id": "0", "fields": new}]),
    )
    fields = report["field_changes"]["0"]
    assert set(fields) == {"gone", "added", "active", "state"}
    assert fields["gone"] == {"before": None} and fields["added"] == {"after": None}
    assert fields["active"]["before"] is True and type(fields["active"]["after"]) is int
    assert type(fields["state"]["before"]) is int and fields["state"]["after"] is False
    assert report["added_ids"] == report["removed_ids"] == []


def test_counters_do_not_invent_zero_or_delta(tmp_path: Path) -> None:
    old = {"used": 10, "pool": 0, "gone": 4, "a": None, "b": 0, "c": None, "same": 8}
    new = {"used": 3, "pool": 4, "new": 0, "a": 8, "b": None, "c": None, "same": 8}
    report = compare(
        tmp_path, snapshot(1, memory_bytes=old), snapshot(2, memory_bytes=new)
    )
    assert report["field_changes"] == {}
    assert report["memory_bytes"] == {
        "used": {"before": 10, "after": 3, "delta": -7},
        "pool": {"before": 0, "after": 4, "delta": 4},
        "same": {"before": 8, "after": 8, "delta": 0},
        "gone": {"before": 4},
        "new": {"after": 0},
        "a": {"before": None, "after": 8},
        "b": {"before": 0, "after": None},
        "c": {"before": None, "after": None},
    }


def reject(cwd: Path, data: bytes | None, reason: str) -> None:
    """Expect a diagnostic, not a crash, partial report or silent success."""
    before, after = cwd / "before.json", cwd / "after.json"
    before.write_text(json.dumps(snapshot(1)), encoding="utf-8")
    if data is not None:
        after.write_bytes(data)
    result = run(cwd, before, after)
    assert result.returncode == 2 and result.stdout == ""
    assert "Traceback" not in result.stderr and reason in result.stderr


@pytest.mark.parametrize(
    "key", ["engine", "session", "sample", "memory_bytes", "objects"]
)
def test_all_top_level_fields_required(tmp_path: Path, key: str) -> None:
    doc = snapshot(2)
    del doc[key]
    reject(tmp_path, json.dumps(doc).encode(), key)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("engine", "Unity"),
        ("engine", ["unity"]),
        ("engine", "godot"),
        ("session", "  "),
        ("session", 1),
        ("session", "lab-2"),
        ("sample", 1),
        ("sample", 0),
        ("sample", -1),
        ("sample", True),
        ("sample", 2.0),
        ("memory_bytes", []),
        ("memory_bytes", {"used": -1}),
        ("memory_bytes", {"used": False}),
        ("memory_bytes", {"used": 2.0}),
        ("memory_bytes", {"used": "2"}),
        ("memory_bytes", {"": 1}),
        ("objects", {}),
        ("objects", [None]),
        ("objects", [{"fields": {}}]),
        ("objects", [{"id": "a"}]),
        ("objects", [{"id": " ", "fields": {}}]),
        ("objects", [{"id": 1, "fields": {}}]),
        ("objects", [{"id": "a", "fields": []}]),
        ("objects", [{"id": "a", "fields": {"x": []}}]),
        ("objects", [{"id": "a", "fields": {"x": {}}}]),
        ("objects", [{"id": "a", "fields": {}}] * 2),
    ],
)
def test_reject_bad_or_incomparable_snapshot(
    tmp_path: Path, key: str, value: object
) -> None:
    doc = snapshot(2)
    doc[key] = value
    reject(tmp_path, json.dumps(doc).encode(), key)


@pytest.mark.parametrize("token", ["NaN", "Infinity", "-Infinity", "1e999", '1,"x":2'])
def test_reject_nonfinite_or_duplicate_nested_value(tmp_path: Path, token: str) -> None:
    doc = snapshot(2, objects=[{"id": "a", "fields": {"x": "TOKEN"}}])
    reject(tmp_path, json.dumps(doc).replace('"TOKEN"', token).encode(), "after.json")


@pytest.mark.parametrize("data", [None, b"\xff", b"{", b"[]", b"{} {}", b"null"])
def test_reject_unreadable_or_nonrecord_input(
    tmp_path: Path, data: bytes | None
) -> None:
    reject(tmp_path, data, "after.json")


@pytest.mark.parametrize(
    ("key", "value"), [("engine", "custom"), ("sample", -1), ("sample", True)]
)
def test_validate_first_snapshot_even_when_ordered(
    tmp_path: Path, key: str, value: object
) -> None:
    first, second = snapshot(0), snapshot(2)
    first[key] = value
    if key == "engine":
        second[key] = value
    before, after = tmp_path / "before.json", tmp_path / "after.json"
    before.write_text(json.dumps(first), encoding="utf-8")
    after.write_text(json.dumps(second), encoding="utf-8")
    result = run(tmp_path, before, after)
    assert result.returncode == 2 and not result.stdout
    assert (
        "before.json" in result.stderr
        and key in result.stderr
        and "Traceback" not in result.stderr
    )


@pytest.mark.parametrize(
    ("side", "token"),
    [
        ("after", "9007199254740993.0"),
        ("before", "100000000000000020.0"),
        ("after", "-100000000000000020.0"),
        ("before", "0.10000000000000001"),
        ("after", "1e-400"),
        ("after", "1e-9999999999999999999999999"),
    ],
)
def test_reject_precision_loss_in_exported_field(
    tmp_path: Path, side: str, token: str
) -> None:
    for sample, name in enumerate(("before", "after")):
        doc = snapshot(sample, objects=[{"id": "a", "fields": {"n": "TOKEN"}}])
        value = token if name == side else "9007199254740992.0"
        data = json.dumps(doc).replace('"TOKEN"', value)
        (tmp_path / f"{name}.json").write_bytes(data.encode())
    result = run(tmp_path, tmp_path / "before.json", tmp_path / "after.json")
    assert result.returncode == 2 and not result.stdout
    assert f"{side}.json" in result.stderr and "Traceback" not in result.stderr
    assert all(s in result.stderr for s in ("precision", "exact integer", "string"))


def test_safe_fraction_and_exact_integer_changes_survive(tmp_path: Path) -> None:
    old = {"n": 9007199254740992, "x": 0.1}
    new = {"n": 9007199254740993, "x": 0.2}
    report = compare(
        tmp_path,
        snapshot(0, objects=[{"id": "a", "fields": old}]),
        snapshot(1, objects=[{"id": "a", "fields": new}]),
    )
    assert report["field_changes"] == {
        "a": {
            "n": {"before": 9007199254740992, "after": 9007199254740993},
            "x": {"before": 0.1, "after": 0.2},
        }
    }


def test_bundled_example(tmp_path: Path) -> None:
    assets = ROOT / "assets"
    result = run(tmp_path, assets / "before.json", assets / "after.json")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["field_changes"] == {
        "crate-1": {"world_y": {"before": 1.5, "after": 2.5}}
    }
    assert report["added_ids"] == ["spark-1"] and report["removed_ids"] == ["dust-1"]
    assert report["memory_bytes"]["allocated"]["delta"] == 4096
    assert report["memory_bytes"]["reserved"] == {"before": 2097152, "after": None}
