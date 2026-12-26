"""Structural KSY checks and an independent marker reader; no generated parser."""

import json
from pathlib import Path

import pytest
import yaml

ASSETS = Path(__file__).resolve().parents[1] / "assets"
SCHEMA = yaml.safe_load((ASSETS / "marker_export.ksy").read_text(encoding="utf-8"))
CASES = json.loads((ASSETS / "marker_vectors.json").read_text(encoding="utf-8"))


class ParserError(ValueError):
    """A marker contract rejection, never a schema or test harness error."""


def parse_prefix(raw: bytes) -> tuple[int, list[dict]]:
    magic, version, length, _, footer = SCHEMA["seq"]
    if len(raw) < 5 or raw[:2] != bytes(magic["contents"]):
        raise ParserError("invalid header")
    if raw[2] != version["valid"]:
        raise ParserError("unsupported version")
    size = int.from_bytes(raw[3:5], "little")
    if size > length["valid"]["max"]:
        raise ParserError("section exceeds cap")
    end = 5 + size
    if end > len(raw):
        raise ParserError("incomplete section")

    section = raw[5:end]  # The footer is not part of the record stream.
    records = []
    pos = 0
    while pos < size:
        if size - pos < 2:
            raise ParserError("missing payload length in section")
        tag, width = section[pos : pos + 2]
        pos += 2
        if width > size - pos:
            raise ParserError("payload exceeds section")
        records.append({"tag": tag, "payload_hex": section[pos : pos + width].hex()})
        pos += width
    if raw[end : end + 3] != bytes(footer["contents"]):
        raise ParserError("footer mismatch")
    return end, records


def check_file(raw: bytes) -> dict:
    try:
        offset, records = parse_prefix(raw)
    except ParserError as error:
        return {"expect": "reject-parser", "reason": str(error)}
    if len(raw) != offset + 3:
        return {"expect": "reject-envelope", "reason": "trailing data after footer"}
    return {"expect": "accept", "footer_offset": offset, "records": records}


def test_only_the_section_has_a_size_and_only_its_records_repeat() -> None:
    assert SCHEMA["meta"]["endian"] == "le"
    assert [field["id"] for field in SCHEMA["seq"]] == [
        "magic", "version", "len_entries", "entries", "footer"
    ]
    _, version, length, entries, _ = SCHEMA["seq"]
    assert (version["type"], length["type"]) == ("u1", "u2")
    assert entries == {"id": "entries", "type": "entry_section", "size": "len_entries"}
    assert SCHEMA["types"]["entry_section"]["seq"] == [
        {"id": "records", "type": "marker_record", "repeat": "eos"}
    ]
    assert SCHEMA["types"]["marker_record"]["seq"] == [
        {"id": "tag", "type": "u1"},
        {"id": "len_payload", "type": "u1"},
        {"id": "payload", "size": "len_payload"},
    ]


def test_marker_controls_keep_the_held_out_case_and_both_rejection_stages() -> None:
    assert len(CASES) == 8
    assert {case["id"]: case["expect"] for case in CASES} == {
        "two-widths": "accept",
        "empty-section": "accept",
        "held-out-embedded-footer": "accept",
        "would-borrow-footer": "reject-parser",
        "partial-record-header": "reject-parser",
        "wrong-version": "reject-parser",
        "wrong-footer": "reject-parser",
        "extra-byte": "reject-envelope",
    }


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_marker_vector_matches_both_outcome_and_details(case: dict) -> None:
    result = check_file(bytes.fromhex(case["hex"]))
    assert result == {k: v for k, v in case.items() if k not in {"id", "hex"}}


def test_trailing_byte_is_legal_for_the_prefix_parser_only() -> None:
    extra = next(case for case in CASES if case["id"] == "extra-byte")
    raw = bytes.fromhex(extra["hex"])
    assert parse_prefix(raw) == (5, [])
    assert check_file(raw)["expect"] == "reject-envelope"


def test_cap_accepts_4096_bytes_but_rejects_a_well_formed_4097_byte_section() -> None:
    # Sixteen complete records, with one extra payload byte in the second trial.
    record = b"\x10\xfe" + bytes(254)
    at_limit = record * 16
    above_limit = record * 15 + b"\x10\xff" + bytes(255)
    accepted = check_file(b"MK\x01\x00\x10" + at_limit + b"END")
    assert accepted == {
        "expect": "accept",
        "footer_offset": 4101,
        "records": [{"tag": 16, "payload_hex": "00" * 254}] * 16,
    }
    assert check_file(b"MK\x01\x01\x10" + above_limit + b"END") == {
        "expect": "reject-parser",
        "reason": "section exceeds cap",
    }
