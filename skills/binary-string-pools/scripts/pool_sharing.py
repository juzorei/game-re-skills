"""Separate physical duplicates, identical targets, aliases and UTF-8 suffix sharing."""

import json
import sys
from pathlib import Path

LIMIT = 4 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


def analyze(data, args):
    require(data.endswith(b"\0"), "expected a nonempty pool ending in NUL")
    require(data.count(b"\0") <= 65536 and len(args) <= 8192, "too many records or references")
    data.decode("utf-8", errors="strict")
    refs = {}
    for i, raw in enumerate(args):
        offset = int(raw, 0)
        require(0 <= offset < len(data), f"slot {i} outside pool")
        require((data[offset] & 0xc0) != 0x80, f"slot {i} points inside a UTF-8 code point")
        refs.setdefault(offset, []).append(i)
    addresses = sorted(refs)
    physical, targets = {}, {}
    suffixes, unused = [], []
    owner = cursor = logical = covered = compared = 0
    while owner < len(data):
        end = data.index(b"\0", owner) + 1
        physical.setdefault(data[owner:end], []).append(owner)
        if cursor == len(addresses) or addresses[cursor] >= end:
            unused.append(owner)
        else:
            # All suffixes in the record terminate at the same byte; the earliest covers the union.
            covered += end - addresses[cursor]
        while cursor < len(addresses) and addresses[cursor] < end:
            pos = addresses[cursor]
            compared += end - pos
            require(compared <= 16 * 1024 * 1024, "distinct target slices exceed 16 MiB")
            targets.setdefault(data[pos:end], []).append(pos)
            logical += len(refs[pos]) * (end - pos)
            if pos != owner:
                suffixes.append({"offset": pos, "owner": owner, "end": end})
            cursor += 1
        owner = end
    return {"pool_bytes": len(data), "logical_bytes": logical, "covered_bytes": covered,
            "aliases": [{"offset": p, "slots": refs[p]} for p in addresses if len(refs[p]) > 1],
            "physical_duplicates": [g for g in physical.values() if len(g) > 1],
            "equal_targets": [g for g in targets.values() if len(g) > 1],
            "suffixes": suffixes, "unreferenced_starts": unused}


def main():
    try:
        require(len(sys.argv) >= 3, "usage: pool_sharing.py FILE OFFSET [OFFSET ...]")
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
