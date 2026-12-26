"""Verify passive coverage diagrams and exact half-open intervals via the CLI."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "binary_structure_visualizer.py"


def run(cwd: Path, path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run from outside the skill; no input is interpreted as executable content."""
    assert SCRIPT.is_file(), f"Missing standalone CLI: {SCRIPT}"
    return subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, path, *args],
        cwd=cwd,
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )


def diagram(cwd: Path, size: int, rows: list[tuple[str, int, int]]) -> dict[str, Any]:
    """Check the input remains the only file, with no generated active document."""
    path = cwd / "layout.json"
    raw = json.dumps(
        {
            "size": size,
            "ranges": [{"name": n, "start": a, "end": b} for n, a, b in rows],
        }
    ).encode()
    path.write_bytes(raw)
    result = run(cwd, path)
    assert result.returncode == 0 and not result.stderr
    assert list(cwd.iterdir()) == [path] and path.read_bytes() == raw
    return json.loads(result.stdout)


def test_worked_map_marks_overlap_and_counts_holes(tmp_path: Path) -> None:
    result = run(tmp_path, ROOT / "assets" / "layout.json")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["diagram"] == "AAAA..BBBB!!CC.." and report["mode"] == "bytes"
    assert report["legend"] == {"A": "Header", "B": "Tiles", "C": "Notes"}
    assert report["gap_bytes"] == 4 and report["overlap_bytes"] == 2
    assert report["spans"] == [
        {"range": [0, 4], "owners": ["A"]},
        {"range": [4, 6], "owners": []},
        {"range": [6, 10], "owners": ["B"]},
        {"range": [10, 12], "owners": ["B", "C"]},
        {"range": [12, 14], "owners": ["C"]},
        {"range": [14, 16], "owners": []},
    ]


def test_unsorted_ranges_and_touching_endpoints(tmp_path: Path) -> None:
    report = diagram(tmp_path, 6, [("second", 2, 6), ("first", 0, 2)])
    assert report["diagram"] == "BBAAAA"
    assert report["gap_bytes"] == report["overlap_bytes"] == 0


def test_identical_ranges_and_triple_coverage_count_each_byte_once(
    tmp_path: Path,
) -> None:
    report = diagram(
        tmp_path, 7, [("outer", 0, 7), ("inner", 1, 5), ("alias", 1, 5), ("tail", 5, 7)]
    )
    assert report["diagram"] == "A!!!!!!" and report["overlap_bytes"] == 6
    assert report["spans"][1:] == [
        {"range": [1, 5], "owners": ["A", "B", "C"]},
        {"range": [5, 7], "owners": ["A", "D"]},
    ]


def test_large_sparse_map_is_exact_and_bounded(tmp_path: Path) -> None:
    report = diagram(tmp_path, 10**12, [("last", 10**12 - 1, 10**12)])
    assert report["mode"] == "runs" and report["diagram"] == ".*999999999999 A*1"
    assert report["gap_bytes"] == 10**12 - 1


@pytest.mark.parametrize("size", [0, 3, 128])
def test_empty_inventory_is_all_gap_not_an_unknown_owner(
    tmp_path: Path, size: int
) -> None:
    report = diagram(tmp_path, size, [])
    assert report["diagram"] == "." * size and report["gap_bytes"] == size
    assert len(report["spans"]) == int(size > 0)


def test_large_manifest_is_rejected_before_parsing(tmp_path: Path) -> None:
    path = tmp_path / "oversized.json"
    path.write_bytes(b'{"size":0,"ranges":[]}' + b" " * 65536)
    result = run(tmp_path, path)
    assert result.returncode == 2 and not result.stdout
    assert "65536" in result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize(
    "doc",
    [
        None,
        b"{",
        b"\xff",
        b'{"size":0,"size":2,"ranges":[]}',
        {"size": False, "ranges": []},
        {"size": -1, "ranges": []},
        {"size": 2, "ranges": {}},
        {"size": 2, "ranges": [None]},
        *(
            {"size": 2, "ranges": [{"name": name, "start": a, "end": b}]}
            for name, a, b in [
                ("X", -1, 1),
                ("X", 1, 1),
                ("X", 2, 1),
                ("X", 0, 3),
                ("X", 0, True),
                ("X", 0, 1.0),
                ("<svg>", 0, 1),
                ("\x1b[31m", 0, 2),
                ("", 0, 1),
            ]
        ),
        {"size": 2, "ranges": [{"name": "x", "start": 0, "end": 2}] * 2},
        {
            "size": 1,
            "ranges": [{"name": f"x{i}", "start": 0, "end": 1} for i in range(27)],
        },
    ],
)
def test_invalid_and_nonpassive_maps_fail_cleanly(tmp_path: Path, doc: object) -> None:
    path = tmp_path / "bad.json"
    if doc is not None:
        path.write_bytes(doc if isinstance(doc, bytes) else json.dumps(doc).encode())
    result = run(tmp_path, path)
    assert result.returncode == 2 and not result.stdout
    assert "error:" in result.stderr and "Traceback" not in result.stderr


CHANGES = "binary-change-map"
RECORDS = "variable-length-records"
FIELDS = "protobuf-wire-analysis"
RANGES = "re-ranges/v1"


def example(name: str) -> dict[str, Any]:
    return json.loads((ROOT / "assets" / f"{name}.json").read_bytes())


def invoke(cwd: Path, doc: object, *args: str) -> subprocess.CompletedProcess[str]:
    path = cwd / "report.json"
    raw = doc if isinstance(doc, bytes) else json.dumps(doc).encode()
    path.write_bytes(raw)
    result = run(cwd, path, *args)
    assert list(cwd.iterdir()) == [path] and path.read_bytes() == raw
    return result


def adapt(cwd: Path, fmt: str, doc: object, *args: str) -> dict[str, Any]:
    result = invoke(cwd, doc, "--format", fmt, *args)
    assert result.returncode == 0 and not result.stderr, result.stderr
    return json.loads(result.stdout)


def reject(cwd: Path, doc: object, *args: str) -> str:
    result = invoke(cwd, doc, *args)
    assert result.returncode == 2 and not result.stdout
    assert "error:" in result.stderr and "Traceback" not in result.stderr
    return result.stderr


def test_schema_is_explicit_and_keeps_the_entire_legacy_report(tmp_path: Path) -> None:
    legacy = run(tmp_path, ROOT / "assets" / "layout.json")
    doc = example("ranges")
    assert adapt(tmp_path, RANGES, doc) == json.loads(legacy.stdout)
    reject(tmp_path, doc)
    reject(tmp_path, example("layout"), "--format", RANGES)
    reject(tmp_path, example("changes"))


@pytest.mark.parametrize(
    ("args", "diagram"),
    [
        ([], ".AAA...B.."),
        (["--group", "changed", "--include-tail"], ".AAA...BCC"),
        (["--group", "candidates"], ".A.B...C.."),
        (["--group", "ambiguous"], "..A......."),
        (["--group", "uncontrolled"], ".........."),
        (["--group", "control_changes", "--include-tail"], "..A..B.."),
    ],
)
def test_select_one_change_group_without_double_counting(
    tmp_path: Path, args: list[str], diagram: str
) -> None:
    report = adapt(tmp_path, CHANGES, example("changes"), *args)
    assert report["size"] == len(diagram) and report["diagram"] == diagram
    assert report["overlap_bytes"] == 0 and report["gap_bytes"] == diagram.count(".")
    if diagram.endswith("CC"):
        assert report["legend"]["C"] == "tail_after"


def test_repeated_group_option_is_rejected(tmp_path: Path) -> None:
    reject(tmp_path, example("changes"), "--format", CHANGES, "--group", "candidates", "--group", "ambiguous")


def test_independent_action_and_control_suffixes(tmp_path: Path) -> None:
    doc = example("changes")
    doc.update(
        after_size=7,
        changed=[[1, 4]],
        candidates=[[1, 2], [3, 4]],
        tail={"only_in": "before", "range": [7, 8]},
        control_size=10,
        control_tail={"only_in": "control", "range": [8, 10]},
    )
    action = adapt(tmp_path, CHANGES, doc, "--include-tail")
    idle = adapt(tmp_path, CHANGES, doc, "--group", "control_changes", "--include-tail")
    assert action["diagram"] == ".AAA...B" and action["legend"]["B"] == "tail_before"
    assert idle["diagram"] == "..A..B..CC"
    assert idle["legend"]["C"] == "control_tail_control"


def test_no_control_is_not_a_zero_byte_control(tmp_path: Path) -> None:
    doc = example("changes")
    doc.update(
        control_size=None, control_changes=[], ambiguous=[], candidates=doc["changed"]
    )
    assert (
        adapt(tmp_path, CHANGES, doc, "--group", "candidates")["diagram"]
        == ".AAA...B.."
    )
    reject(tmp_path, doc, "--format", CHANGES, "--group", "control_changes")
    doc.update(
        control_size=0,
        candidates=[],
        uncontrolled=doc["changed"],
        control_tail={"only_in": "before", "range": [0, 8]},
    )
    assert (
        adapt(tmp_path, CHANGES, doc, "--group", "uncontrolled")["diagram"]
        == ".AAA...B.."
    )
    idle = adapt(tmp_path, CHANGES, doc, "--group", "control_changes", "--include-tail")
    assert idle["diagram"] == "AAAAAAAA" and idle["legend"] == {
        "A": "control_tail_before"
    }


def test_records_keep_absolute_offsets_and_empty_payload_prefix(tmp_path: Path) -> None:
    report = adapt(tmp_path, RECORDS, example("records"))
    assert report["size"] == 16 and report["diagram"] == "..AAAAABBCCCCCC."
    assert report["gap_bytes"] == 3 and report["overlap_bytes"] == 0
    assert report["spans"][2] == {"range": [7, 9], "owners": ["B"]}


def test_big_endian_whole_record_lengths(tmp_path: Path) -> None:
    doc = example("records")
    doc.update(
        input_bytes=9,
        start=0,
        end=9,
        endian="big",
        length="record",
        unit="bytes",
        records=[
            {
                "start": 0,
                "declared": 4,
                "payload_start": 2,
                "payload_bytes": 2,
                "end": 4,
            },
            {
                "start": 4,
                "declared": 2,
                "payload_start": 6,
                "payload_bytes": 0,
                "end": 6,
            },
            {
                "start": 6,
                "declared": 3,
                "payload_start": 8,
                "payload_bytes": 1,
                "end": 9,
            },
        ],
    )
    assert adapt(tmp_path, RECORDS, doc)["diagram"] == "AAAABBCCC"
    doc.update(records=[], start=9, record_count=0)
    assert adapt(tmp_path, RECORDS, doc)["diagram"] == "." * 9


def test_complete_wire_occurrences_include_tags_and_length_prefix(
    tmp_path: Path,
) -> None:
    doc = example("fields")
    report = adapt(tmp_path, FIELDS, doc)
    assert report["size"] == 12 and report["diagram"] == "AAABBBBCCCCC"
    assert report["spans"][1] == {"range": [3, 7], "owners": ["B"]}
    doc["fields"][1].update(field_number=1, payload_bytes=0, size_bytes=2)
    doc["fields"][2].update(offset=5, wire_type=1, payload_bytes=8, size_bytes=9)
    doc["message_bytes"] = 14
    repeated = adapt(tmp_path, FIELDS, doc)
    assert repeated["diagram"] == "AAABBCCCCCCCCC"
    assert repeated["legend"] == {"A": "field_1_1", "B": "field_1_2", "C": "field_3_3"}
    assert adapt(tmp_path, FIELDS, {"fields": [], "message_bytes": 0})["spans"] == []


@pytest.mark.parametrize(
    ("fmt", "name", "changes"),
    [
        (RANGES, "ranges", {"schema": "re-ranges/v2"}),
        (RANGES, "ranges", {"path": "other.json"}),
        (RANGES, "ranges", {"ranges": [{"name": "<svg>", "start": 1, "end": 2}]}),
        (RANGES, "ranges", {"ranges": [{"name": "x", "start": 0, "end": 1}] * 2}),
        (RANGES, "ranges", {"ranges": [{"name": "x", "start": False, "end": 1}]}),
        (RANGES, "ranges", {"size": 2**63}),
        (CHANGES, "changes", {"changed": [[1, 9]]}),
        (CHANGES, "changes", {"changed": [[False, 4], [7, 8]]}),
        (CHANGES, "changes", {"comparison": "aligned"}),
        (CHANGES, "changes", {"tail": None}),
        (CHANGES, "changes", {"tail": {"only_in": "before", "range": [8, 10]}}),
        (CHANGES, "changes", {"tail": {"only_in": "after", "range": [8, 10.0]}}),
        (CHANGES, "changes", {"control_changes": [[0, 1], [1, 3]]}),
        (CHANGES, "changes", {"candidates": [[1, 4], [7, 8]]}),
        (RECORDS, "records", {"record_count": 2}),
        (RECORDS, "records", {"end": 16}),
        (RECORDS, "records", {"start": 0}),
        (RECORDS, "records", {"length": "record"}),
        (FIELDS, "fields", {"message_bytes": 13}),
        (FIELDS, "fields", {"fields": [None]}),
    ],
)
def test_malformed_reports_fail_before_any_output(
    tmp_path: Path, fmt: str, name: str, changes: dict[str, Any]
) -> None:
    reject(tmp_path, example(name) | changes, "--format", fmt)


@pytest.mark.parametrize(
    ("name", "fmt", "changes"),
    [
        ("records", RECORDS, {"declared": 4}),
        ("records", RECORDS, {"payload_start": 5}),
        ("records", RECORDS, {"payload_bytes": True}),
        ("records", RECORDS, {"end": 8}),
        ("fields", FIELDS, {"offset": False}),
        ("fields", FIELDS, {"size_bytes": 2}),
        ("fields", FIELDS, {"field_number": 0}),
        ("fields", FIELDS, {"wire_type": 3}),
        ("fields", FIELDS, {"payload_bytes": 0}),
    ],
)
def test_contradictory_row_metadata_is_not_silently_ignored(
    tmp_path: Path, name: str, fmt: str, changes: dict[str, Any]
) -> None:
    doc = example(name)
    doc[name][0].update(changes)
    reject(tmp_path, doc, "--format", fmt)


def test_group_and_tail_flags_require_a_change_report(tmp_path: Path) -> None:
    reject(tmp_path, example("layout"), "--group", "changed")
    reject(tmp_path, example("fields"), "--format", FIELDS, "--include-tail")
    reject(tmp_path, example("changes"), "--format", CHANGES, "--group", "unknown")


def test_many_short_ranges_have_unambiguous_keys_and_runs(tmp_path: Path) -> None:
    rows = [{"name": f"r{i}", "start": i, "end": i + 1} for i in range(28)]
    doc = {"schema": RANGES, "size": 28, "ranges": rows}
    report = adapt(tmp_path, RANGES, doc)
    assert report["mode"] == "runs" and report["diagram"].endswith("Z*1 AA*1 AB*1")
    assert report["legend"]["AA"] == "r26" and len(report["spans"]) == 28
    rows[0].update(start=26, end=28)
    report = adapt(tmp_path, RANGES, doc)
    assert report["spans"][-2:] == [
        {"range": [26, 27], "owners": ["A", "AA"]},
        {"range": [27, 28], "owners": ["A", "AB"]},
    ]
    assert report["gap_bytes"] == 1 and report["overlap_bytes"] == 2


def test_ten_thousand_sparse_ranges_are_complete_or_rejected_not_truncated(
    tmp_path: Path,
) -> None:
    rows = [{"name": f"r{i}", "start": 2 * i, "end": 2 * i + 1} for i in range(10_000)]
    doc = {"schema": RANGES, "size": 2**63 - 1, "ranges": rows}
    report = adapt(tmp_path, RANGES, doc)
    assert len(report["spans"]) == 20_000 and len(report["legend"]) == 10_000
    assert report["gap_bytes"] == 2**63 - 1 - 10_000
    assert report["legend"][report["spans"][-2]["owners"][0]] == "r9999"
    rows.append({"name": "extra", "start": 20000, "end": 20001})
    assert "10000" in reject(tmp_path, doc, "--format", RANGES)


def test_bounded_owner_expansion_and_report_size(tmp_path: Path) -> None:
    rows = [{"name": f"r{i}", "start": i, "end": 2000 - i} for i in range(1000)]
    doc = {"schema": RANGES, "size": 2000, "ranges": rows}
    assert "100000" in reject(tmp_path, doc, "--format", RANGES)
    assert "2097152" in reject(tmp_path, b" " * (2**21 + 1), "--format", RANGES)
    bad = b'{"schema":"re-ranges/v1","size":1,"ranges":[{"name":"x","start":0,"start":0,"end":1}]}'
    reject(tmp_path, bad, "--format", RANGES)
    reject(tmp_path, b"[" * 5000 + b"]" * 5000, "--format", FIELDS)
