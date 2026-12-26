"""Black-box tests for the two-inventory comparison, without any listed files."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "reproducible_build_diff.py"
ASSETS = ROOT / "assets"


def invoke(cwd: Path, *args: Path | str) -> subprocess.CompletedProcess[str]:
    assert SCRIPT.is_file(), f"Missing inventory CLI: {SCRIPT}"
    return subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, *args], cwd=cwd,
        capture_output=True, text=True, timeout=10, check=False,
    )


def test_bundled_inventories_keep_metadata_changes_on_changed_content(tmp_path: Path) -> None:
    result = invoke(tmp_path, ASSETS / "build_a.json", ASSETS / "build_b.json")
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    assert json.loads(result.stdout) == {
        "builds": ["local-A", "local-B"],
        "added": ["notes/new.txt"],
        "removed": ["notes/old.txt"],
        "unchanged": ["ui/hud.txt"],
        "metadata_only": [{"path": "data/wind.txt", "changes": {"mtime": [1700000000, 1700000060]}}],
        "content_changed": [{
            "path": "data/map.txt",
            "changes": {
                "sha256": [
                    "ac43de5d2c41af85a0e5cb2f8e8272cc5967746bc24ee1a70cbebbe1fddfa0be",
                    "177f243f728915493372ec2599864a243335239a8dbf179cde67a1df7ef2e815",
                ],
                "mtime": [1700000000, 1700000060],
            },
        }],
    }


ITEM = {"path": "pkg/a", "size": 2, "sha256": "a" * 64, "mode": "0644", "mtime": 0}


def inventory(*items: dict) -> bytes:
    return json.dumps({"build": "local", "artifacts": items}).encode()


def test_literal_case_order_and_metadata_only_are_preserved_read_only(tmp_path: Path) -> None:
    left, right = tmp_path / "a.json", tmp_path / "b.json"
    extra = dict(ITEM, path="pkg/A")
    files = {
        left: inventory(ITEM, extra, dict(ITEM, path="z")),
        right: b"\xef\xbb\xbf" + inventory(
            dict(ITEM, path="z", mode="0755"), extra, dict(ITEM, sha256="A" * 64),
        ),
    }
    for path, contents in files.items():
        path.write_bytes(contents)
    result = invoke(tmp_path, left, right)
    assert result.returncode == 0, result.stderr
    assert {p: p.read_bytes() for p in tmp_path.iterdir()} == files
    diff = json.loads(result.stdout)
    assert diff["unchanged"] == ["pkg/A", "pkg/a"]
    assert diff["metadata_only"] == [{"path": "z", "changes": {"mode": ["0644", "0755"]}}]
    assert not diff["content_changed"] and not diff["added"] and not diff["removed"]


def test_size_change_and_empty_side_keep_direction(tmp_path: Path) -> None:
    left, right = tmp_path / "a.json", tmp_path / "b.json"
    left.write_bytes(inventory(ITEM))
    right.write_bytes(inventory(dict(ITEM, size=3, sha256="b" * 64)))
    result = invoke(tmp_path, left, right)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["content_changed"] == [{
        "path": "pkg/a", "changes": {"size": [2, 3], "sha256": ["a" * 64, "b" * 64]},
    }]
    right.write_bytes(inventory())
    assert json.loads(invoke(tmp_path, right, left).stdout)["added"] == ["pkg/a"]
    assert json.loads(invoke(tmp_path, left, right).stdout)["removed"] == ["pkg/a"]


@pytest.mark.parametrize("bad", [
    None, b"\xff", b"{", b"[]", b'{"build":"A","artifacts":{}}',
    b'{"build":"A","build":"B","artifacts":[]}',
    b'{"build":" ","artifacts":[]}', b'{"build":"A","artifacts":[null]}',
    inventory(ITEM, ITEM), inventory({"path": "pkg/a"}), inventory(dict(ITEM, other=0)),
    inventory(dict(ITEM, path="")), inventory(dict(ITEM, path="../a")),
    inventory(dict(ITEM, path="/a")), inventory(dict(ITEM, path="dir//a")),
    inventory(dict(ITEM, path="dir/./a")), inventory(dict(ITEM, path="C:/a")),
    inventory(dict(ITEM, path="dir\\a")), inventory(dict(ITEM, path="a\x00b")),
    inventory(dict(ITEM, size=True)), inventory(dict(ITEM, size=-1)),
    inventory(dict(ITEM, mtime=0.5)), inventory(dict(ITEM, mtime=False)),
    inventory(dict(ITEM, mode="0888")), inventory(dict(ITEM, sha256="a" * 63)),
    inventory(dict(ITEM, sha256="g" * 64)), inventory(dict(ITEM, sha256=None)),
    inventory(dict(ITEM, size=3)),
    inventory(ITEM, dict(ITEM, path="other", size=4)),
])
def test_incomplete_or_inconsistent_inventory_never_yields_a_diff(
    tmp_path: Path, bad: bytes | None,
) -> None:
    left, right = tmp_path / "ok.json", tmp_path / "bad.json"
    left.write_bytes(inventory(ITEM))
    if bad is not None:
        right.write_bytes(bad)
    result = invoke(tmp_path, left, right)
    assert result.returncode == 2 and not result.stdout
    assert "bad.json" in result.stderr and "Traceback" not in result.stderr


def test_sha256sum_never_claims_sizes_or_metadata_agree(tmp_path: Path) -> None:
    left, right = ASSETS / "build_a.sha256.txt", ASSETS / "build_b.sha256.txt"
    result = invoke(tmp_path, "--format", "sha256sum", left, right)
    assert result.returncode == 0 and not result.stderr, result.stderr
    assert json.loads(result.stdout) == {
        "format": "sha256sum",
        "unavailable": ["size", "mode", "mtime"],
        "added": ["notes/new.txt"],
        "removed": ["notes/old.txt"],
        "matching_sha256": ["data/wind.txt", "ui/hud.txt"],
        "content_changed": [{
            "path": "data/map.txt",
            "changes": {"sha256": [
                "ac43de5d2c41af85a0e5cb2f8e8272cc5967746bc24ee1a70cbebbe1fddfa0be",
                "177f243f728915493372ec2599864a243335239a8dbf179cde67a1df7ef2e815",
            ]},
        }],
    }
    assert invoke(tmp_path, left, right).returncode == 2


def test_sha256sum_markers_are_not_permissions_and_spaces_are_literal(tmp_path: Path) -> None:
    left, right = tmp_path / "a", tmp_path / "b"
    left.write_bytes(b"\xef\xbb\xbf" + b"A" * 64 + b" *./pkg/a  b.txt\r\n")
    right.write_bytes(b"a" * 64 + b"  pkg/a  b.txt")
    result = invoke(tmp_path, "--format", "sha256sum", left, right)
    assert result.returncode == 0 and not result.stderr, result.stderr
    assert json.loads(result.stdout)["matching_sha256"] == ["pkg/a  b.txt"]
    assert set(tmp_path.iterdir()) == {left, right}


DIGEST = b"a" * 64


@pytest.mark.parametrize("data", [
    b"", b"\xff", b"g" * 64 + b"  a", b"a" * 63 + b"  a", DIGEST + b" a",
    DIGEST + b" ?a", DIGEST + b"  ", DIGEST + b"  -", DIGEST + b"  /a",
    DIGEST + b"  ../a", DIGEST + b"  C:/x", DIGEST + b"  a\\b", DIGEST + b"  a\x00",
    b"\\" + DIGEST + b"  a\\nb", b"SHA256 (a) = " + DIGEST,
    DIGEST + b"  x\n" + DIGEST + b" *./x", DIGEST + b"  x\nmalformed",
])
def test_sha256sum_rejects_incomplete_or_noncanonical_lists(tmp_path: Path, data: bytes) -> None:
    bad = tmp_path / "bad.txt"
    bad.write_bytes(data)
    result = invoke(tmp_path, "--format", "sha256sum", ASSETS / "build_a.sha256.txt", bad)
    assert result.returncode == 2 and not result.stdout
    assert "bad.txt" in result.stderr and "Traceback" not in result.stderr
