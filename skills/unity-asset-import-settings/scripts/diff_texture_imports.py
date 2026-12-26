"""Compare requested TextureImporter settings for a single platform."""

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


def guid(value):
    require(re.fullmatch(r"[0-9a-f]{32}", text(value, "guid")) and value != "0" * 32,
            "expected a lowercase, nonzero asset GUID")
    return value


def settings(row, label):
    fields(row, "maxTextureSize format", label)
    integer(row["maxTextureSize"], "maxTextureSize", 1, 2**31 - 1)
    text(row["format"], "format")


def snapshot(path):
    data = load(path)
    fields(data, "unity platform revision textures", path.name)
    for k in ("unity", "platform", "revision"):
        text(data[k], k)
    by_guid = {}
    paths = set()
    for index, row in enumerate(array(data["textures"], "textures")):
        fields(row, "guid path sRGBTexture mipmapEnabled defaults platformSettings", f"textures[{index}]")
        key = guid(row["guid"])
        name = text(row["path"], "path")
        require(key not in by_guid and name not in paths, f"duplicate GUID or path: {name}")
        paths.add(name)
        for flag in ("sRGBTexture", "mipmapEnabled"):
            require(type(row[flag]) is bool, f"{name}: expected boolean {flag}")
        settings(row["defaults"], "defaults")
        platform = row["platformSettings"]
        if platform is not None:
            fields(platform, "overridden maxTextureSize format", "platformSettings")
            require(type(platform["overridden"]) is bool, "expected boolean overridden")
            settings({k: platform[k] for k in ("format", "maxTextureSize")}, "platformSettings")
        by_guid[key] = row
    return data, by_guid


def select(row):
    platform = row["platformSettings"]
    active = platform is not None and platform["overridden"]
    selected = platform if active else row["defaults"]
    values = {k: selected[k] for k in ("maxTextureSize", "format")}
    values.update({k: row[k] for k in ("sRGBTexture", "mipmapEnabled")})
    return ("platform" if active else "defaults"), values


def analyze(before, after):
    old, a = snapshot(before)
    new, b = snapshot(after)
    for key in ("unity", "platform"):
        require(old[key] == new[key], f"incompatible {key}")
    rows = []
    for key in sorted(a.keys() & b.keys()):
        left, right = a[key], b[key]
        source_a, x = select(left)
        source_b, y = select(right)
        changes = {k: [x[k], y[k]] for k in x if x[k] != y[k]}
        stored = any(left[k] != right[k] for k in ("defaults", "platformSettings"))
        rows.append({"guid": key, "paths": [left["path"], right["path"]],
                     "moved": left["path"] != right["path"], "sources": [source_a, source_b],
                     "changes": changes, "stored_only": stored and not changes})
    return {"platform": old["platform"], "revisions": [old["revision"], new["revision"]],
            "added": sorted(b.keys() - a.keys()), "removed": sorted(a.keys() - b.keys()),
            "effective_changes": sum(bool(row["changes"]) for row in rows), "textures": rows}


def main():
    try:
        paths = [Path(arg) for arg in sys.argv[1:]]
        require(len(paths) == 2, "usage: diff_texture_imports.py BEFORE.json AFTER.json")
        report = analyze(*paths)
        output = json.dumps(report, indent=2, allow_nan=False)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
