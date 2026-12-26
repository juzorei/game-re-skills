"""Resolve relative start slots plus one exclusive terminal offset into physical spans."""

import json
import sys
from pathlib import Path

LIMIT = 64 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


def analyze(data, args):
    keys = {"--table", "--count", "--width", "--order", "--base", "--end"}
    require(len(args) == 12 and set(args[::2]) == keys, "supply each table option once")
    fields = dict(zip(args[::2], args[1::2]))
    order = fields.pop("--order")
    require(order in ("little", "big"), "order must be little or big")
    table, count, width, base, end = (int(fields[k], 0) for k in ("--table", "--count", "--width", "--base", "--end"))
    require(width in (1, 2, 4, 8) and 1 <= count <= 65536, "need 1..65536 slots and 1, 2, 4 or 8 byte words")
    table_end = table + (count + 1) * width
    require(0 <= table < table_end <= base < end <= len(data), "table or payload exceeds its bounds")
    raw = [int.from_bytes(data[p:p+width], order) for p in range(table, table_end, width)]
    terminal = base + raw.pop()
    require(terminal == end, f"terminal resolves to {terminal}, expected {end}")
    groups = {}
    for slot, offset in enumerate(raw):
        start = base + offset
        require(start < end, f"slot {slot} resolves to {start}, outside [{base}, {end})")
        groups.setdefault(start, []).append(slot)
    starts = sorted(groups)
    spans = []
    mapping = [None] * count
    for start, stop in zip(starts, starts[1:] + [terminal]):
        for slot in groups[start]:
            mapping[slot] = len(spans)
        spans.append({"range": [start, stop], "slots": groups[start]})
    return {"table": [table, table_end], "raw": raw, "terminal": terminal, "prefix_bytes": starts[0] - base,
            "spans": spans, "slot_to_span": mapping}


def main():
    try:
        require(len(sys.argv) >= 3, "usage: indexed_offset_spans.py FILE --table N --count N --width N --order little|big --base N --end N")
        path = Path(sys.argv[1])
        require(path.is_file(), "expected a local regular file")
        with path.open("rb") as stream:
            data = stream.read(LIMIT + 1)
        require(len(data) <= LIMIT, f"input exceeds {LIMIT} bytes")
        report = analyze(data, sys.argv[2:])
        print(json.dumps(report, allow_nan=False))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
