"""Run the standalone APK inventory comparison without importing project code."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "apk_comparison.py"


def run(
    cwd: Path, before: Path, after: Path, *options: str
) -> subprocess.CompletedProcess[str]:
    """Invoke the installed script from a directory separate from the exports."""
    assert SCRIPT.is_file(), f"Missing CLI: {SCRIPT}"
    return subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, *options, before, after],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )


def inventory(**updates: object) -> dict[str, Any]:
    """Supply the smallest comparable APK inventory for a single split."""
    return {
        "application_id": "org.example.maps",
        "variant": "fullRelease",
        "split": "base",
        "build": "a",
        "raw_bytes": 500,
        "download_bytes": None,
        "entries": [{"path": "AndroidManifest.xml", "raw_bytes": 50}],
        **updates,
    }


def export(folder: Path, name: str, data: object) -> Path:
    """Write a synthetic UTF-8 export, preserving literal invalid JSON when given."""
    path = folder / name
    path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
    return path


def test_bundled_builds_separate_raw_from_download_and_account_for_all_leaves(
    tmp_path: Path,
) -> None:
    result = run(tmp_path, ROOT / "assets/before.json", ROOT / "assets/after.json")
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    report = json.loads(result.stdout)
    assert report["builds"] == {"before": "trail-41", "after": "trail-42"}
    assert report["split"] == "universal"
    assert report["raw_bytes"] == {"before": 12400, "after": 13400, "delta": 1000}
    assert report["download_bytes"] == {"before": 9000, "after": 8700, "delta": -300}
    assert report["entry_raw_bytes"] == {"before": 11400, "after": 12400, "delta": 1000}
    assert report["added"] == {
        "classes2.dex": 600,
        "lib/x86_64/libtrail.so": 2600,
        "res/raw/wind.ogg": 200,
    }
    assert report["removed"] == {"assets/old-theme.ogg": 2000}
    assert report["resized"] == {
        "classes.dex": {"before": 5000, "after": 4600, "delta": -400}
    }
    groups = report["group_raw_bytes"]
    assert groups["dex"] == {"before": 5000, "after": 5200, "delta": 200}
    assert groups["lib/x86_64"] == {"before": 0, "after": 2600, "delta": 2600}
    assert groups["lib/arm64-v8a"]["delta"] == 0
    assert groups["assets"]["delta"] == -2000
    assert groups["resources"]["delta"] == 200
    assert sum(group["delta"] for group in groups.values()) == 1000


def test_reordering_and_missing_estimates_do_not_invent_changes(tmp_path: Path) -> None:
    entries = inventory()["entries"] + [
        {"path": "assets/A.map", "raw_bytes": 0},
        {"path": "assets/a.map", "raw_bytes": 1},
        {"path": "META-INF/test", "raw_bytes": 2},
    ]
    before = export(tmp_path, "a.json", inventory(entries=entries))
    after = export(
        tmp_path, "b.json", inventory(entries=entries[::-1], download_bytes=0)
    )
    original = {p: p.read_bytes() for p in tmp_path.iterdir()}
    result = run(tmp_path, before, after)
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    assert {p: p.read_bytes() for p in tmp_path.iterdir()} == original
    report = json.loads(result.stdout)
    assert report["download_bytes"] == {"before": None, "after": 0}
    assert report["added"] == report["removed"] == report["resized"] == {}
    assert report["group_raw_bytes"]["other"]["before"] == 2


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("variant", "debug"),
        ("application_id", "org.example.other"),
        ("split", "config.arm64_v8a"),
        ("raw_bytes", False),
        ("raw_bytes", 10),
        ("raw_bytes", 100.5),
        ("download_bytes", -1),
        ("download_bytes", True),
        ("build", " "),
        ("entries", {}),
        ("entries", []),
        ("entries", [None]),
        ("entries", [{"path": "AndroidManifest.xml", "raw_bytes": False}]),
        ("entries", [{"path": "AndroidManifest.xml", "raw_bytes": 12}] * 2),
    ],
)
def test_reject_incomparable_or_invalid_export(
    tmp_path: Path, field: str, value: object
) -> None:
    before = export(tmp_path, "old.json", inventory())
    after = export(tmp_path, "new.json", inventory(**{field: value}))
    result = run(tmp_path, before, after)
    assert result.returncode == 2 and not result.stdout
    assert field in result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize("path", ["", "a/", "/x", "a//b", "a/../b", "a\\b", "a\x00b"])
def test_reject_noncanonical_leaf_paths(tmp_path: Path, path: str) -> None:
    doc = inventory()
    doc["entries"].append({"path": path, "raw_bytes": 0})
    bad = export(tmp_path, "bad.json", doc)
    result = run(tmp_path, bad, bad)
    assert result.returncode == 2 and not result.stdout
    assert "bad.json" in result.stderr and "path" in result.stderr


@pytest.mark.parametrize(
    "raw", [None, b"\xff", b"{", b"[]", b"NaN", b'{"entries":[{"n":1,"n":2}]}']
)
def test_bad_input_never_produces_partial_json(
    tmp_path: Path, raw: bytes | None
) -> None:
    bad = tmp_path / "bad.json"
    if raw is not None:
        bad.write_bytes(raw)
    result = run(tmp_path, bad, export(tmp_path, "ok.json", inventory()))
    assert result.returncode == 2 and not result.stdout
    assert "bad.json" in result.stderr and "Traceback" not in result.stderr
    if raw and b'"n"' in raw:
        assert "duplicate" in result.stderr


def test_apkanalyzer_counts_files_not_directories_or_bytes(tmp_path: Path) -> None:
    old = ROOT / "assets/before.files.txt"
    new = ROOT / "assets/after.files.txt"
    result = run(tmp_path, old, new, "--format", "apkanalyzer")
    assert result.returncode == 0 and not result.stderr, result.stderr
    assert json.loads(result.stdout) == {
        "format": "apkanalyzer",
        "added": ["classes2.dex", "lib/x86_64/libtrail.so"],
        "removed": ["assets/old theme.ogg"],
        "common_count": 3,
        "group_file_counts": {
            "assets": {"before": 1, "after": 0, "delta": -1},
            "dex": {"before": 1, "after": 2, "delta": 1},
            "lib/arm64-v8a": {"before": 1, "after": 1, "delta": 0},
            "lib/x86_64": {"before": 0, "after": 1, "delta": 1},
            "manifest": {"before": 1, "after": 1, "delta": 0},
        },
    }
    assert run(tmp_path, old, new).returncode == 2


def test_apkanalyzer_keeps_literal_case_and_utf8(tmp_path: Path) -> None:
    old = tmp_path / "old.txt"
    new = tmp_path / "new.txt"
    old.write_bytes("/AndroidManifest.xml\r\n/assets/É.a\r\n".encode("utf-8-sig"))
    new.write_bytes("/assets/é.a\n/AndroidManifest.xml".encode())
    result = run(tmp_path, old, new, "--format", "apkanalyzer")
    assert result.returncode == 0 and not result.stderr, result.stderr
    report = json.loads(result.stdout)
    assert report["removed"] == ["assets/É.a"] and report["added"] == ["assets/é.a"]


@pytest.mark.parametrize("data", [
    b"", b"\xff", b"/classes.dex\n", b"/AndroidManifest.xml\n/AndroidManifest.xml",
    b"/AndroidManifest.xml\nrelative", b"/AndroidManifest.xml\n/assets/../",
    b"/AndroidManifest.xml\n//name", b"/AndroidManifest.xml\n/a\\b",
    b"/AndroidManifest.xml\n/assets/x\x00", b"/AndroidManifest.xml\n/assets/\n/assets",
])
def test_bad_apkanalyzer_list_cannot_imply_removals(tmp_path: Path, data: bytes) -> None:
    bad = export(tmp_path, "bad.txt", data)
    result = run(tmp_path, ROOT / "assets/before.files.txt", bad, "--format", "apkanalyzer")
    assert result.returncode == 2 and not result.stdout
    assert "bad.txt" in result.stderr and "Traceback" not in result.stderr
