"""Compare a fixed set of CSV dialects without guessing from a sample."""

import json
import sys
from pathlib import Path

DELIMITERS = {"comma": ",", "semicolon": ";", "tab": "\t", "pipe": "|"}
MAX_INPUT = 4 * 1024 * 1024


def records(text, delimiter):
    # A quote may open only at a field boundary; after a closing quote only
    # another quote, a delimiter or a record boundary is legal.
    state = "start"
    field, row = [], []
    start = line = 1
    for char in text:
        if state == "quoted":
            if char == '"':
                state = "closed"
            else:
                field.append(char)
        elif char == delimiter or char == "\n":
            row.append("".join(field))
            if len(row) > 4096:
                raise ValueError(f"line {line}: more than 4096 columns")
            field = []
            state = "start"
            if char == "\n":
                yield start, line, row
                row = []
                start = line + 1
        elif char == '"' and state in ("start", "closed"):
            if state == "closed":
                field.append(char)
            state = "quoted"
        elif char == '"' or state == "closed":
            raise ValueError(f"line {line}: misplaced quote or text after closing quote")
        else:
            state = "plain"
            field.append(char)
        if char == "\n":
            line += 1
    if state == "quoted":
        raise ValueError(f"record starting on line {start}: unclosed quote")


def inspect(text, name):
    header = None
    multiline = []
    empty = count = 0
    for start, end, row in records(text, DELIMITERS[name]):
        count += 1
        if header is None:
            if len(row) < 2:
                raise ValueError("single-column header")
            if any(not label.strip() for label in row) or len(set(row)) != len(row):
                raise ValueError("blank or repeated header label")
            header = row
        elif len(row) != len(header):
            raise ValueError(f"record {count}, line {start}: expected {len(header)} cells, got {len(row)}")
        if end != start:
            multiline.append(dict(record=count, lines=[start, end]))
        empty += row.count("")
    if count < 2:
        raise ValueError("need a header and at least one data record")
    return dict(delimiter=name, header=header, width=len(header), records=count,
                multiline=multiline, empty_cells=empty)


def probe(path, choices):
    if not path.is_file():
        raise ValueError("expected a local file")
    with path.open("rb") as source:
        raw = source.read(MAX_INPUT + 1)
    if not raw or len(raw) > MAX_INPUT:
        raise ValueError("expected 1 byte to 4 MiB")
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    if "\r" in text or "\x00" in text:
        raise ValueError("bare CR or NUL")
    if not text.endswith("\n"):
        text += "\n"
    matches, rejected = [], {}
    for name in choices:
        if name not in DELIMITERS:
            raise ValueError("choose comma, semicolon, tab or pipe")
        try:
            matches.append(inspect(text, name))
        except ValueError as exc:
            rejected[name] = str(exc)
    if not matches:
        raise ValueError("; ".join(f"{name}: {reason}" for name, reason in rejected.items()))
    selected = matches[0]["delimiter"] if len(matches) == 1 else None
    return dict(utf8_bom=raw.startswith(b"\xef\xbb\xbf"), selected=selected,
                matches=matches, rejected=rejected)


if __name__ == "__main__":
    try:
        if len(sys.argv) not in (2, 3):
            raise ValueError("usage: probe_csv_dialects.py FILE [comma|semicolon|tab|pipe]")
        output = json.dumps(probe(Path(sys.argv[1]), sys.argv[2:] or DELIMITERS))
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
    print(output)
