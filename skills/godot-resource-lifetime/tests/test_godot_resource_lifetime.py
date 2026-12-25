"""Run the Godot lifetime worksheet against synthetic debug exports."""

import csv
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def observations(change: str = "") -> list[sqlite3.Row]:
    """Use a private in-memory copy; run the template in query-only mode."""
    sql = (ROOT / "templates" / "lifetime.sql").read_text(encoding="utf-8")
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.execute(
            "CREATE TABLE checkpoints(session, series, cycle, checkpoint, phase, source_path, path_cached, expected_tokens, resource_count, node_count, orphan_count)"
        )
        db.execute("CREATE TABLE probes(session, cycle, token, weak_alive)")
        for name, statement in (
            ("checkpoints", "INSERT INTO checkpoints VALUES (?,?,?,?,?,?,?,?,?,?,?)"),
            ("probes", "INSERT INTO probes VALUES (?,?,?,?)"),
        ):
            with (ROOT / "assets" / f"{name}.csv").open(
                encoding="utf-8", newline=""
            ) as stream:
                rows = csv.reader(stream, strict=True)
                assert next(rows) == [
                    col[1] for col in db.execute(f"PRAGMA table_info({name})")
                ]
                db.executemany(statement, rows)
        if change:
            db.execute(change)
        db.execute("PRAGMA query_only=ON")
        return db.execute(sql).fetchall()


def test_live_clones_drop_after_clear_while_the_source_remains_cached() -> None:
    rows = observations()
    assert [r["live_clones"] for r in rows if r["series"] == "control"] == [
        0,
        0,
        0,
        0,
        0,
    ]
    history = [r for r in rows if r["series"] == "exercise"]
    assert [r["cycle"] for r in history] == [0, 1, 2, 3, 4]
    assert [r["live_clones"] for r in history] == [0, 1, 2, 3, 0]
    assert [r["resource_count"] for r in history] == [40, 41, 42, 43, 40]
    assert all(
        r["path_cached"] == 1 and r["node_count"] == 12 and r["orphan_count"] == 0
        for r in rows
    )


@pytest.mark.parametrize(
    "change",
    [
        "DELETE FROM probes WHERE session='history-4' AND cycle='4' AND token='copy-1'",
        "UPDATE probes SET weak_alive='unknown' WHERE session='history-4' AND cycle='4'",
        "UPDATE probes SET token='copy-1' WHERE session='history-4' AND cycle='4'",
    ],
)
def test_unreliable_probe_roster_is_not_reported_as_released(change: str) -> None:
    row = observations(change)[-1]
    assert row["series"] == "exercise" and row["phase"] == "clear"
    assert row["live_clones"] is None
