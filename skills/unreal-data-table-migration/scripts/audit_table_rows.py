"""Audit flat Unreal DataTable CSV exports using explicit one-step aliases."""

import csv
import re
import json
import sys
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def reject_number(token):
    raise ValueError(f"expected an integer, not {token}")


def load(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object,
                      parse_constant=reject_number, parse_float=reject_number)
    require(isinstance(data, dict), f"{path.name}: expected an object")
    return data


def text(value, label):
    require(isinstance(value, str) and value.strip() and value == value.strip(),
            f"expected nonblank, unpadded text for {label}")
    value.encode("utf-8")
    return value


def fields(obj, keys, label):
    require(isinstance(obj, dict) and set(obj) == set(keys.split()),
            f"{label}: expected exactly {keys}")


def row_id(value):
    require(re.fullmatch(r"[A-Za-z0-9_]+", text(value, "row name")) and value.lower() != "none",
            f"unsupported row name: {value}")
    return value.lower()


def table(path, key):
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, [])
        require(len(header) >= 2 and header[0] == key, f"{path.name}: expected {key} first and a data column")
        labels = [text(x, "header").casefold() for x in header]
        require(len(set(labels)) == len(labels), f"{path.name}: ambiguous header")
        rows = {}
        identities = {}
        for record in reader:
            require(len(record) == len(header), f"{path.name}:{reader.line_num}: wrong field count")
            name = record[0]
            identity = row_id(name)
            require(identity not in identities, f"{path.name}: colliding row name {name}")
            identities[identity] = name
            rows[name] = dict(zip(header[1:], record[1:]))
    return header[1:], rows, identities


def align(old, new, aliases, label, folded=None):
    require(isinstance(aliases, dict), f"expected an object for {label} aliases")
    old, new = set(old), set(new)
    for source, target in aliases.items():
        require(source in old and text(target, label) in new, f"unobserved {label} alias: {source} -> {target}")
    pairs = {}
    claimed = set()
    for name in sorted(old):
        fallback = folded.get(name.lower()) if folded is not None else name
        target = aliases.get(name, fallback)
        if target not in new:
            continue
        require(target not in claimed, f"multiple {label}s map to {target}")
        claimed.add(target)
        pairs[name] = target
    return pairs, sorted(new - claimed), sorted(old - pairs.keys())


def analyze(plan_path, before, after):
    plan = load(plan_path)
    fields(plan, "key rename_rows rename_columns", "alias plan")
    key = text(plan["key"], "key")
    left, a, _ = table(before, key)
    right, b, identities = table(after, key)
    rows, added, removed = align(a, b, plan["rename_rows"], "row", identities)
    columns, extra, missing = align(left, right, plan["rename_columns"], "column")
    changes = []
    for source, target in rows.items():
        for old, new in columns.items():
            x, y = a[source][old], b[target][new]
            if x != y:
                changes.append({"row": target, "column": new, "before": x, "after": y})
    return {
        "matched_rows": len(rows), "matched_columns": len(columns),
        "renamed_rows": {x: y for x, y in rows.items() if x != y},
        "renamed_columns": {x: y for x, y in columns.items() if x != y},
        "added_rows": added, "removed_rows": removed,
        "added_columns": extra, "removed_columns": missing, "changed_cells": changes,
    }


def main():
    try:
        paths = [Path(arg) for arg in sys.argv[1:]]
        require(len(paths) == 3, "usage: audit_table_rows.py ALIASES.json BEFORE.csv AFTER.csv")
        report = analyze(*paths)
        output = json.dumps(report, indent=2, allow_nan=False)
    except (OSError, ValueError, RecursionError, csv.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
