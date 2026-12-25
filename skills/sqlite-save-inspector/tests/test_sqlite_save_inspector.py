"""Exercise the SQLite inspector on isolated, synthetic snapshots."""

import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "sqlite_save_inspector.py"


def run_cli(cwd: Path, path: Path) -> subprocess.CompletedProcess[str]:
    """Check that neither the input bytes nor the directory contents change."""
    assert SCRIPT.is_file(), f"Missing standalone CLI: {SCRIPT}"
    before = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in cwd.iterdir()}
    result = subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, path],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert before == {
        p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in cwd.iterdir()
    }
    assert "Traceback" not in result.stderr
    return result


def report_for(path: Path) -> dict[str, Any]:
    """Expect a complete report, not an error, even for failed checks."""
    result = run_cli(path.parent, Path(path.name))
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    return json.loads(result.stdout)


def test_example_reports_an_orphan_despite_clean_integrity(tmp_path: Path) -> None:
    path = tmp_path / "demo.sqlite3"
    path.write_bytes((ROOT / "assets" / path.name).read_bytes())
    assert report_for(path) == {
        "tables": ["items", "slots"],
        "integrity_check": "ok",
        "foreign_key_check": {"violations": 1},
    }


def test_closed_wal_database_stays_standalone_and_hides_rows(tmp_path: Path) -> None:
    path = tmp_path / "slot %20 #1.sqlite3"
    with closing(sqlite3.connect(path)) as db, db:
        assert db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        db.execute('CREATE TABLE "my slot"(id INTEGER PRIMARY KEY AUTOINCREMENT, note)')
        db.execute("INSERT INTO \"my slot\"(note) VALUES ('private text')")
        db.execute('CREATE VIEW visible AS SELECT note FROM "my slot"')
    assert list(tmp_path.iterdir()) == [path]
    assert report_for(path) == {
        "tables": ["my slot"],
        "integrity_check": "ok",
        "foreign_key_check": {"violations": 0},
    }


def test_structural_failure_is_not_a_foreign_key_failure(tmp_path: Path) -> None:
    path = tmp_path / "slot.db"
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE progress(n INTEGER)")
    # Claim one free page in the header while the freelist is actually empty.
    # Read-only SQLite builds can skip CHECK expressions, so test structure.
    image = bytearray(path.read_bytes())
    image[36:40] = (1).to_bytes(4, "big")
    path.write_bytes(image)
    assert report_for(path) == {
        "tables": ["progress"],
        "integrity_check": "failed",
        "foreign_key_check": {"violations": 0},
    }


@pytest.mark.parametrize("suffix", ["-wal", "-shm", "-journal"])
def test_never_ignore_or_recover_a_sidecar(tmp_path: Path, suffix: str) -> None:
    path = tmp_path / "slot.db"
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE progress(n)")
    (tmp_path / (path.name + suffix)).touch()
    result = run_cli(tmp_path, path)
    assert result.returncode == 2 and result.stdout == ""
    assert "sidecar" in result.stderr.lower()


@pytest.mark.parametrize(
    "content", [None, b"", b"not a database", b"SQLite format 3\0" + bytes(496)]
)
def test_missing_empty_or_malformed_file_has_no_report(
    tmp_path: Path, content: bytes | None
) -> None:
    path = tmp_path / "bad.db"
    if content is not None:
        path.write_bytes(content)
    result = run_cli(tmp_path, path)
    assert result.returncode == 2 and result.stdout == ""
    assert result.stderr


def test_uncheckable_constraint_does_not_turn_into_a_pass(tmp_path: Path) -> None:
    path = tmp_path / "broken.db"
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE p(id)")
        db.execute("CREATE TABLE c(owner REFERENCES p(id))")
    result = run_cli(tmp_path, path)
    assert result.returncode == 2 and result.stdout == ""
    assert result.stderr
