"""Trace a literal last-assignment-wins profile over ordered INI files."""

import json
import re
import sys
from pathlib import Path

MAX_LAYER = 1024 * 1024
SECTION = re.compile(r"\[([^\[\]]+)\]")
KEY = re.compile(r"[A-Za-z0-9_.-]+")


def assignments(path, layer):
    if not path.is_file():
        raise ValueError("expected a local file")
    with path.open("rb") as source:
        raw = source.read(MAX_LAYER + 1)
    if len(raw) > MAX_LAYER:
        raise ValueError("layer exceeds 1 MiB")
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    if "\x00" in text or "\r" in text:
        raise ValueError("NUL or bare CR")
    section = None
    count = 0
    for number, line in enumerate(text.split("\n"), 1):
        line = line.strip(" \t")
        if not line or line.startswith(("#", ";")):
            continue
        if match := SECTION.fullmatch(line):
            section = match[1].strip(" \t")
            if not section or not section.isprintable() or len(section) > 128:
                raise ValueError(f"line {number}: invalid section")
            continue
        key, equals, value = line.partition("=")
        key = key.rstrip(" \t")
        if section is None or not equals or not KEY.fullmatch(key):
            raise ValueError(f"line {number}: expected [section] then key=value")
        count += 1
        yield (section, key.lower()), dict(layer=layer, line=number, spelling=key,
                                            value=value.lstrip(" \t"))
    if not count:
        raise ValueError("no assignments")


def trace(paths):
    if not 1 <= len(paths) <= 32:
        raise ValueError("usage: trace_ini_overrides.py BASE [OVERRIDE ...] (1 to 32 files)")
    history = {}
    count = 0
    for layer, path in enumerate(paths, 1):
        try:
            for identity, row in assignments(Path(path), layer):
                count += 1
                if count > 50_000:
                    raise ValueError("more than 50000 assignments")
                history.setdefault(identity, []).append(row)
        except (OSError, ValueError) as exc:
            raise ValueError(f"layer {layer}: {exc}") from None
    keys = []
    for (section, key), rows in history.items():
        changes = sum(a["value"] != b["value"] for a, b in zip(rows, rows[1:]))
        keys.append(dict(section=section, key=key, history=rows, changes=changes, winner=rows[-1]))
    return dict(layers=len(paths), assignments=count, keys=keys)


if __name__ == "__main__":
    try:
        output = json.dumps(trace(sys.argv[1:]))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
    print(output)
