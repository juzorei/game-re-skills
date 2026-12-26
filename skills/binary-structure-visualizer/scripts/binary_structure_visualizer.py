"""Draw a passive ASCII map of supplied half-open ranges, gaps and overlaps."""

import argparse
import json
import re
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from string import ascii_uppercase
from typing import Any

MAX_MANIFEST = 65536
MAX_REPORT = 2 << 20
MAX_RANGES = 10_000
MAX_OWNER_REFS = 100_000
MAX_SIZE = 2**63 - 1
BYTE_VIEW = 128
SCHEMA = "re-ranges/v1"
GROUPS = ("changed", "control_changes", "candidates", "ambiguous", "uncontrolled")
FORMATS = (
    "layout",
    SCHEMA,
    "binary-change-map",
    "variable-length-records",
    "protobuf-wire-analysis",
)


@dataclass(frozen=True)
class Region:
    """A named byte span with a generated, display-safe identifier."""

    key: str
    name: str
    start: int
    end: int


def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject ambiguous JSON fields rather than trusting the last value."""
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate JSON key")
    return data


def exact(value: object, keys: set[str], where: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != keys:
        raise ValueError(f"{where} requires exactly {', '.join(sorted(keys))}")
    return value


def uint(value: object, where: str, maximum: int = MAX_SIZE) -> int:
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(f"{where} must be an integer from 0 to {maximum}")
    return value


def entries(value: object, where: str, limit: int = MAX_RANGES) -> list[Any]:
    if not isinstance(value, list) or len(value) > limit:
        raise ValueError(f"{where} must be a list of at most {limit} items")
    return value


def numeric_row(value: object, keys: set[str], where: str) -> dict[str, int]:
    row = exact(value, keys, where)
    for key, number in row.items():
        uint(number, f"{where}.{key}")
    return row


def check_tail(value: object, before: int, other: int | None, role: str) -> None:
    """An unmatched suffix is not a paired difference, even if they touch."""
    if other is None or before == other:
        if value is not None:
            raise ValueError(f"unexpected suffix for {role}")
        return
    tail = exact(value, {"only_in", "range"}, f"suffix for {role}")
    bounds = tail["range"]
    if (
        tail["only_in"] != ("before" if before > other else role)
        or bounds != [min(before, other), max(before, other)]
        or any(type(x) is not int for x in bounds)
    ):
        raise ValueError(f"invalid unmatched suffix for {role}")


def check_groups(
    doc: dict[str, Any], before: int, after: int, control: int | None
) -> None:
    """Check maximal runs and the action partition only at changed boundaries."""
    events: dict[int, list[str]] = {}
    if control is not None:
        events[control] = []  # The control can end in the middle of a changed run.
    paired = min(before, after)
    idle_paired = min(before, control) if control is not None else 0
    for group in GROUPS:
        limit = idle_paired if group == "control_changes" else paired
        previous_end = -1
        for i, pair in enumerate(entries(doc[group], group)):
            if (
                not isinstance(pair, list)
                or len(pair) != 2
                or any(type(x) is not int for x in pair)
                or not previous_end < pair[0] < pair[1] <= limit
            ):
                raise ValueError(f"{group}[{i}] must be a maximal, ordered paired run")
            start, end = pair
            events.setdefault(start, []).append(group)
            events.setdefault(end, []).append(group)
            previous_end = end

    active: set[str] = set()
    for offset in sorted(events):
        active.symmetric_difference_update(events[offset])
        expected = set()
        if "changed" in active:
            if control is not None and offset >= control:
                expected.add("uncontrolled")
            elif "control_changes" in active:
                expected.add("ambiguous")
            else:
                expected.add("candidates")
        if active - {"changed", "control_changes"} != expected:
            raise ValueError(f"inconsistent change groups at offset {offset}")


def change_map(doc: dict[str, Any], group: str, include_tail: bool) -> dict[str, Any]:
    exact(
        doc,
        {
            "comparison",
            "before_size",
            "after_size",
            "control_size",
            "tail",
            "control_tail",
            *GROUPS,
        },
        "binary-change-map",
    )
    if doc["comparison"] != "same_offset":
        raise ValueError("expected same_offset comparison")
    before = uint(doc["before_size"], "before_size")
    after = uint(doc["after_size"], "after_size")
    control = doc["control_size"]
    if control is not None:
        uint(control, "control_size")
    check_tail(doc["tail"], before, after, "after")
    check_tail(doc["control_tail"], before, control, "control")
    check_groups(doc, before, after, control)
    other, suffix = after, "tail"
    if group == "control_changes":
        if control is None:
            raise ValueError("control_changes requires a supplied control")
        other, suffix = control, "control_tail"
    rows = [
        {"name": f"{group}_{i}", "start": start, "end": end}
        for i, (start, end) in enumerate(doc[group], 1)
    ]
    tail = doc[suffix]
    if include_tail and tail is not None:
        start, end = tail["range"]
        rows.append({"name": f"{suffix}_{tail['only_in']}", "start": start, "end": end})
    return {"size": max(before, other), "ranges": rows}


def record_map(doc: dict[str, Any]) -> dict[str, Any]:
    """Use absolute whole-record bounds; declared units need not be bytes."""
    exact(
        doc,
        {
            "input_bytes",
            "start",
            "end",
            "width",
            "endian",
            "length",
            "unit",
            "record_count",
            "records",
        },
        "variable-length-records",
    )
    size = uint(doc["input_bytes"], "input_bytes", 1 << 20)
    end = uint(doc["end"], "end", size)
    pos = uint(doc["start"], "start", end)
    width = uint(doc["width"], "width")
    if width not in (1, 2, 4) or doc["endian"] not in ("little", "big"):
        raise ValueError("invalid prefix width or byte order")
    length, unit = doc["length"], doc["unit"]
    if (length, unit) not in (
        ("record", "bytes"),
        ("payload", "bytes"),
        ("payload", "utf8-codepoints"),
    ):
        raise ValueError("invalid record length convention")
    records = entries(doc["records"], "records")
    if uint(doc["record_count"], "record_count") != len(records):
        raise ValueError("record_count does not match records")
    rows = []
    keys = {"start", "declared", "payload_start", "payload_bytes", "end"}
    for i, item in enumerate(records):
        row = numeric_row(item, keys, f"records[{i}]")
        payload, declared = row["payload_bytes"], row["declared"]
        stop = pos + width + payload
        if (
            row["start"] != pos
            or row["payload_start"] != pos + width
            or row["end"] != stop
            or stop > end
            or declared >= 1 << (8 * width)
        ):
            raise ValueError(f"inconsistent record bounds at records[{i}]")
        if unit == "utf8-codepoints":
            valid = declared <= payload <= 4 * declared
        else:
            valid = declared == (payload if length == "payload" else width + payload)
        if not valid:
            raise ValueError(f"inconsistent declared length at records[{i}]")
        rows.append({"name": f"record_{i + 1}", "start": pos, "end": stop})
        pos = stop
    if pos != end:
        raise ValueError("records must cover the entire declared section")
    return {"size": size, "ranges": rows}


def field_map(doc: dict[str, Any]) -> dict[str, Any]:
    """Preserve every top-level occurrence, including tag and LEN prefix."""
    exact(doc, {"message_bytes", "fields"}, "protobuf-wire-analysis")
    size = uint(doc["message_bytes"], "message_bytes", 1 << 20)
    rows = []
    pos = 0
    keys = {"offset", "field_number", "wire_type", "size_bytes", "payload_bytes"}
    for i, item in enumerate(entries(doc["fields"], "fields")):
        row = numeric_row(item, keys, f"fields[{i}]")
        number, wire = row["field_number"], row["wire_type"]
        whole, payload = row["size_bytes"], row["payload_bytes"]
        if not 1 <= number < 2**29 or wire not in (0, 1, 2, 5):
            raise ValueError(f"unsupported field number or wire type at fields[{i}]")
        # The producer allows non-minimal varints (up to five bytes per header part).
        minimum = ((number << 3 | wire).bit_length() + 6) // 7
        maximum = 5
        if wire == 2:
            minimum += max(1, (payload.bit_length() + 6) // 7)
            maximum += 5
        elif (wire == 0 and not 1 <= payload <= 10) or (
            wire in (1, 5) and payload != (8 if wire == 1 else 4)
        ):
            raise ValueError(f"invalid payload size at fields[{i}]")
        stop = pos + whole
        if (
            row["offset"] != pos
            or stop > size
            or not minimum <= whole - payload <= maximum
        ):
            raise ValueError(f"inconsistent field bounds at fields[{i}]")
        rows.append({"name": f"field_{number}_{i + 1}", "start": pos, "end": stop})
        pos = stop
    if pos != size:
        raise ValueError("fields must cover the entire message")
    return {"size": size, "ranges": rows}


def legend_key(index: int) -> str:
    """Keep A through Z, then use unambiguous spreadsheet-style keys."""
    key = ""
    index += 1
    while index:
        index, digit = divmod(index - 1, len(ascii_uppercase))
        key = ascii_uppercase[digit] + key
    return key


def read_map(
    path: Path,
    fmt: str = "layout",
    group: str | None = None,
    include_tail: bool = False,
) -> tuple[int, list[Region]]:
    """Validate one local JSON file only; never follow paths inside the data."""
    if fmt != "binary-change-map" and (group is not None or include_tail):
        raise ValueError(
            "--group and --include-tail require --format binary-change-map"
        )
    if not path.is_file():
        raise ValueError(f"{path}: expected a regular file")
    limit = MAX_MANIFEST if fmt == "layout" else MAX_REPORT
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError(f"manifest exceeds {limit} bytes")
    doc = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    if fmt == "binary-change-map":
        doc = change_map(doc, group or "changed", include_tail)
    elif fmt == "variable-length-records":
        doc = record_map(doc)
    elif fmt == "protobuf-wire-analysis":
        doc = field_map(doc)
    elif fmt == SCHEMA:
        exact(doc, {"schema", "size", "ranges"}, SCHEMA)
        if doc["schema"] != SCHEMA:
            raise ValueError(f"expected schema {SCHEMA}")
    else:
        exact(doc, {"size", "ranges"}, "layout")

    size = uint(doc["size"], "size")
    count_limit = len(ascii_uppercase) if fmt == "layout" else MAX_RANGES
    rows = entries(doc["ranges"], "ranges", count_limit)
    names: set[str] = set()
    regions: list[Region] = []
    for i, row in enumerate(rows):
        exact(row, {"name", "start", "end"}, f"ranges[{i}]")
        name, start, end = row["name"], row["start"], row["end"]
        if not isinstance(name, str) or not re.fullmatch(
            r"[A-Za-z][A-Za-z0-9_-]{0,47}", name
        ):
            raise ValueError(f"ranges[{i}] needs a plain ASCII identifier")
        if name in names:
            raise ValueError(f"duplicate name at ranges[{i}]")
        if (
            type(start) is not int
            or type(end) is not int
            or not 0 <= start < end <= size
        ):
            raise ValueError(
                f"ranges[{i}] must satisfy 0 <= start < end <= size in integer bytes"
            )
        names.add(name)
        regions.append(Region(legend_key(i), name, start, end))
    return size, regions


def draw(size: int, regions: list[Region]) -> dict[str, object]:
    """Sweep endpoints; bound the total owner lists, not just the input rows."""
    events: dict[int, list[int]] = {0: [], size: []}
    for i, region in enumerate(regions):
        events.setdefault(region.start, []).append(i)
        events.setdefault(region.end, []).append(i)
    spans: list[dict[str, object]] = []
    parts: list[str] = []
    active: set[int] = set()
    gaps = overlaps = references = 0
    compact = size > BYTE_VIEW or len(regions) > len(ascii_uppercase)
    for start, end in pairwise(sorted(events)):
        # Each validated region toggles exactly twice. Apply touching ends together.
        active.symmetric_difference_update(events[start])
        references += len(active)
        if references > MAX_OWNER_REFS:
            raise ValueError(
                f"map exceeds {MAX_OWNER_REFS} owner references across spans"
            )
        owners = [regions[i].key for i in sorted(active)]
        spans.append({"range": [start, end], "owners": owners})
        length = end - start
        if not owners:
            mark = "."
            gaps += length
        elif len(owners) > 1:
            mark = "!"
            overlaps += length
        else:
            mark = owners[0]
        parts.append(f"{mark}*{length}" if compact else mark * length)
    return {
        "size": size,
        "legend": {r.key: r.name for r in regions},
        "mode": "runs" if compact else "bytes",
        "diagram": (" " if compact else "").join(parts),
        "gap_bytes": gaps,
        "overlap_bytes": overlaps,
        "spans": spans,
    }


def main() -> None:
    """Emit one JSON map, or a diagnostic without a partial drawing."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("map", type=Path, help="local UTF-8 JSON file")
    parser.add_argument(
        "--format",
        choices=FORMATS,
        default="layout",
        help="input format (default: layout)",
    )
    parser.add_argument(
        "--group", action="append", choices=GROUPS,
        help="one binary-change-map group (default: changed)",
    )
    parser.add_argument(
        "--include-tail",
        action="store_true",
        help="add the selected comparison's unpaired suffix as a separate range",
    )
    args = parser.parse_args()
    if args.group and len(args.group) > 1:
        parser.error("specify --group only once")
    group = args.group[0] if args.group else None
    try:
        size, regions = read_map(args.map, args.format, group, args.include_tail)
        report = draw(size, regions)
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
