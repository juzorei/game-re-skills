"""Compare package byte totals and logical chunk memberships across two cooks."""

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


def array(value, label):
    require(isinstance(value, list), f"expected an array for {label}")
    return value


def integer(value, label, low=0, high=2**64 - 1):
    require(type(value) is int and low <= value <= high, f"invalid integer for {label}")
    return value


def snapshot(path):
    data = load(path)
    fields(data, "engine target profile coverage revision packages", path.name)
    for field in ("engine", "target", "profile", "revision"):
        text(data[field], field)
    require(data["coverage"] == "all-cooked-packages", "expected complete cook coverage")
    packages = {}
    for i, row in enumerate(array(data["packages"], "packages")):
        fields(row, "package cookedBytes chunks", f"packages[{i}]")
        name = text(row["package"], "package")
        require(re.fullmatch(r"(?:/[A-Za-z0-9_-]+){2,}", name), f"expected a long package name: {name}")
        key = name.lower()
        require(key not in packages, f"duplicate or case-colliding package: {name}")
        integer(row["cookedBytes"], "cookedBytes")
        chunks = array(row["chunks"], "chunks")
        for chunk in chunks:
            integer(chunk, "chunk ID", 0, 2**31 - 1)
        require(len(set(chunks)) == len(chunks), f"duplicate chunk: {name}")
        packages[key] = {**row, "chunks": sorted(chunks)}
    return data, packages


def size(rows):
    return sum(row["cookedBytes"] for row in rows)


def analyze(before, after):
    old, a = snapshot(before)
    new, b = snapshot(after)
    for field in ("engine", "target", "profile"):
        require(old[field] == new[field], f"incompatible {field}")
    added = [b[key] for key in sorted(b.keys() - a.keys())]
    removed = [a[key] for key in sorted(a.keys() - b.keys())]
    resized, reassigned, unchanged = [], [], []
    for key in sorted(a.keys() & b.keys()):
        left, right = a[key], b[key]
        name = left["package"]
        require(name == right["package"], f"inconsistent package casing across snapshots: {name}")
        if left == right:
            unchanged.append(name)
        delta = right["cookedBytes"] - left["cookedBytes"]
        if delta:
            resized.append({"package": name, "before": left["cookedBytes"],
                            "after": right["cookedBytes"], "delta": delta})
        x, y = set(left["chunks"]), set(right["chunks"])
        if x != y:
            reassigned.append({"package": name, "lost": sorted(x - y), "gained": sorted(y - x)})
    resized.sort(key=lambda p: (-abs(p["delta"]), p["package"]))
    first, last = size(a.values()), size(b.values())
    return {
        "revisions": [old["revision"], new["revision"]], "target": old["target"],
        "totals": {"before": first, "after": last, "delta": last - first},
        "contributions": {"added": size(added), "removed": -size(removed),
                          "retained": sum(row["delta"] for row in resized)},
        "added": added, "removed": removed, "resized": resized,
        "reassigned": reassigned, "unchanged": unchanged,
    }


def main():
    try:
        paths = [Path(arg) for arg in sys.argv[1:]]
        require(len(paths) == 2, "usage: compare_cooked_packages.py BEFORE.json AFTER.json")
        report = analyze(*paths)
        output = json.dumps(report, indent=2, allow_nan=False)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
