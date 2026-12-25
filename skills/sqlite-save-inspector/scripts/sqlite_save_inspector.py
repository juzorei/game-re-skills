"""Inspect a consistent, offline, standalone SQLite save without printing rows."""

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path


def check_sidecars(path: Path) -> None:
    """Refuse companions, including empty files and broken links, before opening."""
    for suffix in ("-wal", "-shm", "-journal"):
        try:
            path.with_name(path.name + suffix).lstat()
        except FileNotFoundError:
            continue
        raise ValueError(f"{suffix} sidecar present; request a standalone backup")


def inspect(path: Path) -> dict[str, object]:
    """Read a fixed inventory and two independent checks on a frozen snapshot."""
    if path.anchor.startswith(("\\\\", "//")):
        raise ValueError("use a local snapshot, not a network share")
    snapshot = path.resolve(strict=True)
    if not snapshot.is_file():
        raise ValueError("expected a regular SQLite file")
    check_sidecars(path)
    if path.is_symlink():
        check_sidecars(snapshot)
    with snapshot.open("rb") as stream:
        if stream.read(16) != b"SQLite format 3\x00":
            raise ValueError("expected a plain SQLite 3 database header")

    # Read-only alone can still create WAL companions. Immutable requires a
    # genuinely frozen, self-contained file; it is not a way to snapshot a writer.
    if sqlite3.sqlite_version_info < (3, 33, 0):
        raise ValueError("SQLite 3.33+ is required for this inspection")
    uri = snapshot.as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA temp_store=MEMORY")
        db.execute("PRAGMA query_only=ON")
        tables = [
            name
            for (name,) in db.execute(
                "SELECT name FROM main.sqlite_schema "
                "WHERE type='table' AND name NOT GLOB 'sqlite_*' ORDER BY name"
            )
        ]
        integrity_ok = list(db.execute("PRAGMA main.integrity_check")) == [("ok",)]
        violations = sum(1 for _ in db.execute("PRAGMA main.foreign_key_check"))
    check_sidecars(snapshot)
    return {
        "tables": tables,
        "integrity_check": "ok" if integrity_ok else "failed",
        "foreign_key_check": {"violations": violations},
    }


def main() -> None:
    """Print one complete report or fail without leaking SQLite diagnostics."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path, help="closed, consistent local backup")
    args = parser.parse_args()
    try:
        report = inspect(args.snapshot)
    except sqlite3.Error:
        parser.error(
            "SQLite could not complete the checks; verify the standalone export and schema"
        )
    except (OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
