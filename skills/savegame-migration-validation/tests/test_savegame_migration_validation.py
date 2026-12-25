"""Check the migration audit using only its read-only CLI."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "savegame_migration_validation.py"
ASSETS = ROOT / "assets"
FILES = ("source.json", "target.json", "mapping.json")


def run_cli(cwd: Path, **changes: bytes | None) -> subprocess.CompletedProcess[str]:
    """Stage inputs in isolation and verify that even rejected files are untouched."""
    for name in FILES:
        data = changes.get(name, (ASSETS / name).read_bytes())
        if data is not None:
            (cwd / name).write_bytes(data)
    before = {p.name: p.read_bytes() for p in cwd.iterdir()}
    result = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, *FILES],
        cwd=cwd,
        timeout=10,
        capture_output=True,
        check=False,
        text=True,
    )
    assert {p.name: p.read_bytes() for p in cwd.iterdir()} == before
    return result


def report(cwd: Path, **changes: bytes) -> dict[str, Any]:
    """A complete audit returns JSON even if a valid target violates the contract."""
    result = run_cli(cwd, **changes)
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    return json.loads(result.stdout)


def test_reordering_and_renaming_preserve_identity_even_with_leading_zeros(
    tmp_path: Path,
) -> None:
    result = report(
        tmp_path,
        **{"mapping.json": b"\xef\xbb\xbf" + (ASSETS / "mapping.json").read_bytes()},
    )
    assert result == {
        "profile": "demo-slot",
        "from_version": 1,
        "to_version": 2,
        "mapped_items": 3,
        "source_slots": 3,
        "status": "consistent",
        "issues": [],
    }


def test_preserved_global_totals_and_resolving_slots_can_hide_swaps(
    tmp_path: Path,
) -> None:
    data = report(tmp_path, **{"target.json": (ASSETS / "swapped.json").read_bytes()})
    assert data["status"] == "violations"
    assert data["issues"] == [
        {
            "code": "changed_quantity",
            "source": "01",
            "target": "stack-A",
            "expected": 2,
            "actual": 5,
        },
        {
            "code": "changed_quantity",
            "source": "1",
            "target": "stack-B",
            "expected": 5,
            "actual": 2,
        },
        {
            "code": "retargeted_slot",
            "slot": "quick",
            "expected": "stack-A",
            "actual": "stack-B",
        },
    ]


def test_missing_and_extra_keys_are_not_cancelled_or_matched_by_position(
    tmp_path: Path,
) -> None:
    target = json.loads((ASSETS / "target.json").read_bytes())
    target["items"][0]["id"] = "other"
    del target["slots"]["spare"]
    target["slots"]["new"] = None
    data = report(tmp_path, **{"target.json": json.dumps(target).encode()})
    assert data["status"] == "violations"
    assert {item["code"] for item in data["issues"]} == {
        "missing_item",
        "unexpected_item",
        "missing_slot",
        "unexpected_slot",
        "dangling_slot",
    }
    assert {"code": "dangling_slot", "slot": "backup", "actual": "stack-C"} in data[
        "issues"
    ]


def test_check_kind_totals_and_null_links_independently(tmp_path: Path) -> None:
    target = json.loads((ASSETS / "target.json").read_bytes())
    target["items"][0]["kind"] = "potion"
    target["slots"]["spare"] = "stack-A"
    target["slots"]["quick"] = None
    data = report(tmp_path, **{"target.json": json.dumps(target).encode()})
    assert {
        "code": "changed_kind",
        "source": "kit",
        "target": "stack-C",
        "expected": "rope",
        "actual": "potion",
    } in data["issues"]
    assert [i for i in data["issues"] if i["code"] == "quantity_total"] == [
        {"code": "quantity_total", "kind": "potion", "expected": 7, "actual": 8},
        {"code": "quantity_total", "kind": "rope", "expected": 1, "actual": 0},
    ]
    assert {i["slot"] for i in data["issues"] if i["code"] == "retargeted_slot"} == {
        "quick",
        "spare",
    }


def test_exact_large_quantities_and_empty_target_are_audited(tmp_path: Path) -> None:
    source = (
        (ASSETS / "source.json")
        .read_bytes()
        .replace(b'"quantity": 2', b'"quantity": 9007199254740993')
    )
    target = b'{"profile":"demo-slot","version":2,"items":[],"slots":{}}'
    data = report(tmp_path, **{"source.json": source, "target.json": target})
    assert {
        "code": "quantity_total",
        "kind": "potion",
        "expected": 9007199254740998,
        "actual": 0,
    } in data["issues"]
    assert sum(issue["code"] == "missing_item" for issue in data["issues"]) == 3


@pytest.mark.parametrize(
    ("name", "old", "new", "hint"),
    [
        ("source.json", '"quick": "01"', '"quick": "404"', "slot"),
        ("source.json", '"id": "01"', '"id": "1"', "duplicate"),
        ("target.json", '"id": "stack-A"', '"id": "stack-B"', "duplicate"),
        ("target.json", '"quantity": 2', '"quantity": true', "quantity"),
        ("target.json", '"quantity": 2', '"quantity": -1', "quantity"),
        ("target.json", '"quantity": 2', '"quantity": 2.0', "quantity"),
        ("source.json", '"id": "01"', '"id": 1', "id"),
        ("source.json", '"kind": "rope"', '"kind": " "', "kind"),
        ("target.json", '"spare": null', '"spare": false', "slot"),
        ("target.json", '"profile": "demo-slot"', '"profile": "other"', "profile"),
        ("mapping.json", '"to_version": 2', '"to_version": 3', "version"),
        ("mapping.json", '"from_version": 1', '"from_version": true', "version"),
        ("mapping.json", '"to_version": 2', '"to_version": 1', "version"),
        ("mapping.json", '"1": "stack-B",', "", "keys"),
        ("mapping.json", '"1": "stack-B",', '"stale":"X", "1":"stack-B",', "keys"),
        ("mapping.json", '"stack-B"', '"stack-A"', "one-to-one"),
        ("mapping.json", '"stack-B"', '" "', "keys"),
        ("mapping.json", '"kit":', '"kit":"lost", "kit":', "duplicate"),
        ("source.json", '"quantity": 2', '"quantity": 2, "extra": 0', "fields"),
    ],
)
def test_invalid_contract_or_ambiguous_identity_is_an_input_error(
    tmp_path: Path, name: str, old: str, new: str, hint: str
) -> None:
    payload = (ASSETS / name).read_text(encoding="utf-8")
    assert old in payload
    result = run_cli(tmp_path, **{name: payload.replace(old, new).encode()})
    assert result.returncode == 2 and result.stdout == ""
    assert "error:" in result.stderr and hint in result.stderr.lower()
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize(
    ("name", "field", "invalid", "expected_type"),
    [
        ("target.json", "items", {}, "array"),
        ("source.json", "slots", [], "object"),
        ("mapping.json", "keys", [], "object"),
    ],
)
def test_bad_collection_type_identifies_the_invalid_field(
    tmp_path: Path, name: str, field: str, invalid: object, expected_type: str
) -> None:
    doc = json.loads((ASSETS / name).read_bytes())
    doc[field] = invalid
    result = run_cli(tmp_path, **{name: json.dumps(doc).encode()})
    assert result.returncode == 2 and not result.stdout
    assert f"{name}: {field} must be an {expected_type}" in result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "bad",
    [
        None,
        b"",
        b"\xff",
        b"[]",
        b"{",
        b'{"n":NaN}',
        b"[" * 1500 + b"]" * 1500,
        b" " * 1048577,
    ],
    ids=[
        "missing",
        "empty",
        "encoding",
        "array",
        "syntax",
        "nonfinite",
        "depth",
        "too-large",
    ],
)
def test_unreadable_exports_are_named_without_partial_json(
    tmp_path: Path, bad: bytes | None
) -> None:
    result = run_cli(tmp_path, **{"target.json": bad})
    assert result.returncode == 2 and not result.stdout
    assert "target.json" in result.stderr and "Traceback" not in result.stderr
