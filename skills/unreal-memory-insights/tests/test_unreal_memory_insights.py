"""Reproduce the example Memory Insights query in a disposable database."""

import csv
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def observations() -> list[sqlite3.Row]:
    """Load the two synthetic exports as text and execute only the bundled SELECT."""
    sql = (ROOT / "templates" / "live_at.sql").read_text(encoding="utf-8")
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.execute(
            "CREATE TABLE checkpoints(session, series, cycle, checkpoint, at_us)"
        )
        db.execute(
            "CREATE TABLE allocations(session, lifetime, alloc_us, free_us, size_bytes, tag, callsite)"
        )
        for name, statement in (
            ("checkpoints", "INSERT INTO checkpoints VALUES (?,?,?,?,?)"),
            ("allocations", "INSERT INTO allocations VALUES (?,?,?,?,?,?,?)"),
        ):
            with (ROOT / "assets" / f"{name}.csv").open(
                encoding="utf-8", newline=""
            ) as stream:
                rows = csv.reader(stream, strict=True)
                assert next(rows) == [
                    col[1] for col in db.execute(f"PRAGMA table_info({name})")
                ]
                db.executemany(statement, rows)
        db.execute("PRAGMA query_only=ON")
        return db.execute(sql).fetchall()


def test_end_exclusive_free_and_inclusive_allocation_match_the_checkpoint() -> None:
    rows = [r for r in observations() if r["callsite"] == "Inventory::BuildRows"]
    assert [r["live_bytes"] for r in rows if r["series"] == "control"] == [
        1024,
        2048,
        2048,
        2048,
    ]
    shop = [r for r in rows if r["series"] == "exercise"]
    assert [r["cycle"] for r in shop] == [0, 1, 2, 3]
    assert [r["live_count"] for r in shop] == [1, 2, 2, 3]
    assert [r["live_bytes"] for r in shop] == [1024, 3072, 4096, 6144]
    assert [r["new_live_bytes"] for r in shop] == [0, 2048, 4096, 6144]


def test_shared_lifetime_labels_never_join_across_sessions() -> None:
    rows = [r for r in observations() if r["tag"] == "World"]
    assert len(rows) == 8
    assert all(r["live_count"] == 1 and r["live_bytes"] == 8192 for r in rows)
    assert all(r["new_live_bytes"] == 0 for r in rows)
