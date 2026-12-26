"""Resolve unsigned GIDs in finite JSON tile layers with embedded tilesets."""

from bisect import bisect_right
import json
import math
import sys
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def finite_float(token):
    value = float(token)
    require(math.isfinite(value), f"non-finite number: {token}")
    return value


def load(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object,
                      parse_constant=finite_float, parse_float=finite_float)
    require(isinstance(data, dict), f"{path.name}: expected an object")
    return data


def text(value, label):
    require(isinstance(value, str) and value.strip() and value == value.strip(),
            f"expected nonblank, unpadded text for {label}")
    value.encode("utf-8")
    return value


def array(value, label):
    require(isinstance(value, list), f"expected an array for {label}")
    return value


def integer(value, label, low=0, high=2**64 - 1):
    require(type(value) is int and low <= value <= high, f"invalid integer for {label}")
    return value


MAX_GID = 0x0FFFFFFF


def tilesets(data):
    starts, sets = [], []
    last = 0
    for item in array(data.get("tilesets"), "tilesets"):
        require(isinstance(item, dict) and "source" not in item, "expected an embedded tileset")
        first = integer(item.get("firstgid"), "firstgid", 1, MAX_GID)
        name = text(item.get("name"), "tileset name")
        count = integer(item.get("tilecount"), "tilecount", 1, MAX_GID)
        require(first > last and (starts or first == 1), "unordered, overlapping or invalid firstgid")
        if "image" in item:
            text(item["image"], "atlas image")
            ids = range(count)
            last = first + count - 1
        else:
            ids = set()
            for tile in array(item.get("tiles"), "collection tiles"):
                require(isinstance(tile, dict), "invalid collection tile")
                text(tile.get("image"), "tile image")
                local = integer(tile.get("id"), "local id", 0, MAX_GID)
                require(local not in ids, f"duplicate tile ID in {name}")
                ids.add(local)
            require(len(ids) == count, f"tilecount mismatch in {name}")
            last = first + max(ids)
        require(last <= MAX_GID, f"tileset exceeds GID mask: {name}")
        starts.append(first)
        sets.append((name, ids))
    require(starts, "at least one embedded tileset is required")
    return starts, sets


def decode(raw, is_hex, starts, sets):
    integer(raw, "raw GID", 0, 0xFFFFFFFF)
    names = ["horizontal", "vertical", "rotate_60" if is_hex else "diagonal",
             "rotate_120" if is_hex else "unused_bit_29"]
    flags = [name for i, name in enumerate(names) if raw & (0x80000000 >> i)]
    gid = raw & MAX_GID
    cell = {"raw": raw, "gid": gid, "flags": flags}
    if gid == 0:
        return {**cell, "status": "flagged_empty" if flags else "empty"}
    index = bisect_right(starts, gid) - 1
    name, ids = sets[index]
    local = gid - starts[index]
    return {**cell, "tileset": name, "firstgid": starts[index], "local_id": local,
            "status": "mapped" if local in ids else "missing_local_id"}


def analyze(path):
    data = load(path)
    require(data.get("type") == "map" and data.get("infinite") is False, "expected a finite Tiled map")
    orientation = data.get("orientation")
    require(orientation in ("orthogonal", "isometric", "staggered", "hexagonal"), "unsupported orientation")
    starts, sets = tilesets(data)
    cells, seen = [], set()
    for layer in array(data.get("layers"), "layers"):
        require(isinstance(layer, dict) and layer.get("type") == "tilelayer", "only tile layers are supported")
        require(not {"encoding", "compression", "chunks"}.intersection(layer), "expected a plain numeric array")
        layer_id = integer(layer.get("id"), "layer ID", 1)
        require(layer_id not in seen, "duplicate layer ID")
        seen.add(layer_id)
        width = integer(layer.get("width"), "width", 1)
        height = integer(layer.get("height"), "height", 1)
        values = array(layer.get("data"), "data")
        require(len(values) == width * height, f"layer {layer_id}: incorrect cell count")
        for i, raw in enumerate(values):
            result = decode(raw, orientation == "hexagonal", starts, sets)
            cells.append({"layer": layer_id, "x": i % width, "y": i // width, **result})
    require(seen, "expected at least one tile layer")
    return {"orientation": orientation, "cells": cells}


def main():
    try:
        paths = [Path(arg) for arg in sys.argv[1:]]
        require(len(paths) == 1, "usage: resolve_tile_gids.py MAP.tmj")
        report = analyze(*paths)
        output = json.dumps(report, indent=2, allow_nan=False)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
