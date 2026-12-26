"""Run the Godot lifetime worksheet against synthetic debug exports."""

import csv
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SUBSTITUTION = (
    "UPDATE probes SET token='copy-99' "
    "WHERE session='history-4' AND cycle='4' AND token='copy-1'"
)


def observations(change: str = "", *, legacy: bool = False) -> list[sqlite3.Row]:
    """Use a private in-memory copy; run the template in query-only mode."""
    template = "lifetime.sql" if legacy else "lifetime_strict.sql"
    sql = (ROOT / "templates" / template).read_text(encoding="utf-8")
    tables = {
        "checkpoints": (
            "session, series, cycle, checkpoint, phase, source_path, path_cached, "
            "expected_tokens, resource_count, node_count, orphan_count"
        ),
        "probes": "session, cycle, token, weak_alive",
    }
    if not legacy:
        tables["creations"] = "session, created_cycle, token"
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        for name, columns in tables.items():
            db.execute(f"CREATE TABLE {name}({columns})")
            with (ROOT / "assets" / f"{name}.csv").open(
                encoding="utf-8", newline=""
            ) as stream:
                rows = csv.reader(stream, strict=True)
                header = next(rows)
                assert header == columns.split(", ")
                placeholders = ",".join("?" for _ in header)
                db.executemany(f"INSERT INTO {name} VALUES ({placeholders})", rows)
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


def test_substituted_token_is_not_reported_as_released() -> None:
    row = observations(SUBSTITUTION)[-1]
    assert row["series"] == "exercise" and row["phase"] == "clear"
    assert row["observed_tokens"] == row["expected_tokens"] == 3
    assert row["live_clones"] is None


def test_legacy_v1_needs_only_two_tables_and_cannot_detect_substitution() -> None:
    assert observations(legacy=True) == observations()
    row = observations(SUBSTITUTION, legacy=True)[-1]
    assert row["live_clones"] == 0


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE creations SET token='other' WHERE session='history-4' AND token='copy-1'",
        "DELETE FROM creations WHERE session='history-4' AND token='copy-1'",
        "INSERT INTO creations VALUES ('history-4','4','copy-4')",
        "INSERT INTO creations VALUES ('history-4','4','copy-1')",
        "UPDATE creations SET created_cycle='10' "
        "WHERE session='history-4' AND token='copy-3'",
        "UPDATE creations SET created_cycle='unknown' "
        "WHERE session='history-4' AND token='copy-3'",
    ],
)
def test_invalid_creation_roster_does_not_invalidate_other_session(change: str) -> None:
    rows = observations(change)
    assert rows[-1]["live_clones"] is None
    assert [r["live_clones"] for r in rows if r["series"] == "control"] == [0] * 5


def test_future_token_cannot_stand_in_for_an_existing_one() -> None:
    rows = observations(
        "UPDATE probes SET token='copy-3' "
        "WHERE session='history-4' AND cycle='2' AND token='copy-2'"
    )
    history = [r["live_clones"] for r in rows if r["series"] == "exercise"]
    assert history == [0, 1, None, 3, 0]


@pytest.mark.parametrize(
    "change",
    [
        "INSERT INTO probes VALUES ('history-4','4','copy-4','0')",
        "UPDATE checkpoints SET expected_tokens='2' WHERE session='history-4' AND cycle='4'",
        "DELETE FROM probes WHERE session='history-4' AND cycle='4' AND token='copy-1'",
        "UPDATE probes SET weak_alive='unknown' WHERE session='history-4' AND cycle='4'",
        "UPDATE probes SET token='copy-1' WHERE session='history-4' AND cycle='4'",
    ],
)
@pytest.mark.parametrize("legacy", [False, True], ids=["strict", "legacy"])
def test_unreliable_probe_roster_is_not_reported_as_released(
    change: str, legacy: bool
) -> None:
    row = observations(change, legacy=legacy)[-1]
    assert row["series"] == "exercise" and row["phase"] == "clear"
    assert row["live_clones"] is None
