"""Recompute the recorded compile-only experiment without running a compiler."""

import csv
import hashlib
from pathlib import Path
from statistics import median

import pytest

ASSETS = Path(__file__).resolve().parents[1] / "assets"


@pytest.fixture
def blocks() -> dict[str, list[dict]]:
    grouped = {}
    with (ASSETS / "trials.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            grouped.setdefault(row["block"], []).append(row)
    return grouped


def measure(rows: list[dict]) -> dict:
    # A nonzero exit invalidates the whole block, even with a stale object on disk.
    for row in rows:
        if int(row["compile_exit"]) != 0:
            raise ValueError(f"failed compile: {row['run']}")
    sizes = {
        preset: [int(row["object_bytes"]) for row in rows if row["preset"] == preset]
        for preset in ("/Od", "/O2")
    }
    return {
        "ranges": {key: max(values) - min(values) for key, values in sizes.items()},
        "delta": median(sizes["/O2"]) - median(sizes["/Od"]),
    }


def test_measurements_are_paired_with_the_recorded_lf_source() -> None:
    source = (ASSETS / "reward.cpp").read_bytes()
    assert len(source) == 421
    assert hashlib.sha256(source).hexdigest() == (
        "2ed0a60b434f5a8b69115b2bf2fa6ee9951903f9c50b646908f9b5a8c1ccfef9"
    )


@pytest.mark.parametrize("block, path_length", [("A", 55), ("B", 60)])
def test_matched_abba_runs_have_zero_spread_and_the_same_delta(
    blocks: dict, block: str, path_length: int
) -> None:
    rows = blocks[block]
    assert [row["run"] for row in rows] == [f"{block}{i}" for i in range(1, 5)]
    assert [row["preset"] for row in rows] == ["/Od", "/O2", "/O2", "/Od"]
    assert {int(row["working_directory_characters"]) for row in rows} == {path_length}
    assert measure(rows) == {"ranges": {"/Od": 0, "/O2": 0}, "delta": -680}
    first, second, third, last = (int(row["object_bytes"]) for row in rows)
    assert (second - first, third - last) == (-680, -680)


def test_mixing_workspaces_biases_the_observed_difference(blocks: dict) -> None:
    assert set(blocks) == {"A", "B"}
    a = [int(row["object_bytes"]) for row in blocks["A"]]
    b = [int(row["object_bytes"]) for row in blocks["B"]]
    assert a == [1463, 783, 783, 1463]
    assert [y - x for x, y in zip(a, b, strict=True)] == [4, 4, 4, 4]
    assert b[1] - a[0] == -676


@pytest.mark.parametrize("stale", [True, False], ids=["stale-object", "no-object"])
def test_failed_trial_invalidates_its_block_before_reading_sizes(blocks: dict, stale: bool) -> None:
    rows = blocks["B"]
    rows[1]["compile_exit"] = "1"
    rows[1]["object_bytes"] = rows[0]["object_bytes"] if stale else ""
    with pytest.raises(ValueError, match="failed compile: B2"):
        measure(rows)
    assert measure(blocks["A"])["delta"] == -680
