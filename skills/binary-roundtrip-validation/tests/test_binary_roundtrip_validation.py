"""Independently audit the supplied inventory candidates, not a simulated writer."""

import json
from itertools import zip_longest
from pathlib import Path
from struct import Struct

import pytest

ASSETS = Path(__file__).resolve().parents[1] / "assets"
VECTORS = json.loads((ASSETS / "inventory_vectors.json").read_text(encoding="utf-8"))
SOURCE = bytes.fromhex(VECTORS["source_hex"])
CASES = VECTORS["cases"]
ROW = Struct("<HH2s")


def decode(raw: bytes):
    if len(raw) < 6 or raw[:3] != b"IT\x01" or len(raw) != 6 + raw[3] * ROW.size:
        return None
    quantities, opaque = {}, {}
    for key, quantity, unknown in ROW.iter_unpack(raw[4:-2]):
        if key in quantities:
            return None
        quantities[key] = quantity
        opaque[key] = unknown
    return quantities, opaque, raw[-2:]


def changed_ranges(original: bytes, candidate: bytes) -> list[list[int]]:
    spans = []
    for offset, (before, after) in enumerate(zip_longest(original, candidate)):
        if before != after:
            if spans and spans[-1][1] == offset:
                spans[-1][1] += 1
            else:
                spans.append([offset, offset + 1])
    return spans


def audit(candidate: bytes, edit: dict | None) -> dict:
    target, owners, trailer = decode(SOURCE)
    allowed = range(0)
    if edit is not None:
        key = edit["id"]
        start = 4 + list(target).index(key) * ROW.size + 2
        allowed = range(start, start + 2)
        target[key] = edit["value"]

    spans = changed_ranges(SOURCE, candidate)
    in_bounds = all(start in allowed and end - 1 in allowed for start, end in spans)
    decoded = decode(candidate)
    semantic_ok = opaque_ok = None
    if decoded is not None:
        actual, actual_owners, actual_trailer = decoded
        semantic_ok = actual == target
        opaque_ok = actual_owners == owners and actual_trailer == trailer
    return {
        "valid": decoded is not None,
        "semantic_ok": semantic_ok,
        "opaque_ok": opaque_ok,
        "bytes_equal_input": candidate == SOURCE,
        "changed_ranges": spans,
        "pass": decoded is not None and semantic_ok and opaque_ok and in_bounds,
    }


def test_original_and_eight_trial_contracts() -> None:
    assert decode(SOURCE) == ({42: 3, 77: 5}, {42: b"\x80\x01", 77: b"\xaa\x7e"}, b"\xfe\x00")
    edit = {"id": 42, "value": 259}
    assert len(CASES) == 8
    assert {case["id"]: case["set_quantity"] for case in CASES} == {
        "no-op": None,
        "reordered": None,
        "discarded-unknowns": None,
        "unrequested-change": None,
        "intentional-change": edit,
        "edit-ignored": edit,
        "duplicate-key": None,
        "missing-tail-byte": None,
    }


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_inventory_candidate(case: dict) -> None:
    result = audit(bytes.fromhex(case["candidate_hex"]), case["set_quantity"])
    assert result == case["expected"]
    assert result["pass"] is (case["id"] in {"no-op", "intentional-change"})


def test_same_output_requires_the_declared_quantity_edit() -> None:
    outputs = {case["id"]: bytes.fromhex(case["candidate_hex"]) for case in CASES}
    assert outputs["unrequested-change"] == outputs["intentional-change"]
    assert outputs["intentional-change"] == SOURCE[:6] + b"\x03\x01" + SOURCE[8:]


def test_swapping_only_opaque_fields_preserves_values_but_changes_owners() -> None:
    swapped = bytearray(SOURCE)
    swapped[8:10], swapped[14:16] = swapped[14:16], swapped[8:10]
    assert audit(bytes(swapped), None) == {
        "valid": True,
        "semantic_ok": True,
        "opaque_ok": False,
        "bytes_equal_input": False,
        "changed_ranges": [[8, 10], [14, 16]],
        "pass": False,
    }


def test_correct_edit_plus_row_reordering_exceeds_the_allowed_quantity_span() -> None:
    edited = next(case for case in CASES if case["id"] == "intentional-change")
    raw = bytes.fromhex(edited["candidate_hex"])
    reordered = raw[:4] + raw[10:16] + raw[4:10] + raw[16:]
    result = audit(reordered, edited["set_quantity"])
    assert result["semantic_ok"] and result["opaque_ok"]
    assert not result["pass"]
