"""Lay out raw, unsigned TMJ tile words without resolving tilesets or flags."""

import base64
import json
import math
import struct
import sys
import zlib
from pathlib import Path

MAX_INPUT = 8 * 1024 * 1024
MAX_CELLS = 262144
MAX_BLOCKS = 4096
WINDOW = {"zlib": zlib.MAX_WBITS, "gzip": zlib.MAX_WBITS + 16}


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON member")
    return obj


def finite(token):
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("nonfinite number")
    return value


def integer(value, label, low=-(2**31), high=2**31 - 1):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"invalid {label}")
    return value


def decode(data, encoding, compression, count):
    if encoding == "csv":
        if not isinstance(data, list) or len(data) != count:
            raise ValueError(f"expected array of {count} words")
        for word in data:
            integer(word, "unsigned tile word", 0, 2**32 - 1)
        return data
    if not isinstance(data, str):
        raise ValueError("expected base64 string")
    payload = base64.b64decode(data, validate=True)
    if base64.b64encode(payload).decode("ascii") != data:
        raise ValueError("noncanonical base64")
    expected = count * 4
    if compression:
        stream = zlib.decompressobj(WINDOW[compression])
        # One sentinel byte detects overflow without materializing the rest.
        payload = stream.decompress(payload, expected + 1)
        if len(payload) > expected or stream.unconsumed_tail:
            raise ValueError("expanded data exceeds the declared rectangle")
        if not stream.eof or stream.unused_data:
            raise ValueError("truncated stream or trailing bytes")
    if len(payload) != expected:
        raise ValueError(f"expected {expected} bytes, got {len(payload)}")
    return list(struct.unpack(f"<{count}I", payload))


def tile_layers(layers, seen, depth=0):
    if not isinstance(layers, list) or depth > 32:
        raise ValueError("expected layers array, at most 32 nested groups")
    for layer in layers:
        if not isinstance(layer, dict):
            raise ValueError("invalid layer")
        number = integer(layer.get("id"), "layer id", 1)
        if number in seen or len(seen) >= 4096:
            raise ValueError("duplicate layer id or too many layers")
        seen.add(number)
        kind = layer.get("type")
        if kind == "group":
            for axis in ("x", "y"):
                integer(layer.get(axis, 0), "group origin", 0, 0)
            yield from tile_layers(layer.get("layers"), seen, depth + 1)
        elif kind == "tilelayer":
            yield layer
        elif kind not in ("objectgroup", "imagelayer"):
            raise ValueError("unsupported layer type")


def decode_layer(layer, infinite, budget):
    encoding = layer.get("encoding", "csv")
    codec = layer.get("compression", "")
    if encoding not in ("csv", "base64") or codec not in ("", "zlib", "gzip"):
        raise ValueError("unsupported encoding or compression")
    if codec and encoding != "base64":
        raise ValueError("compression requires base64")
    if infinite:
        blocks = layer.get("chunks")
        if "data" in layer or not isinstance(blocks, list):
            raise ValueError("expected chunks without layer data")
        for axis in ("x", "y"):
            integer(layer.get(axis, 0), "infinite layer origin", 0, 0)
    else:
        if "chunks" in layer or "data" not in layer:
            raise ValueError("expected finite layer data without chunks")
        blocks = [layer]
    budget["blocks"] += len(blocks)
    if budget["blocks"] > MAX_BLOCKS:
        raise ValueError("block budget exceeded")
    result, occupied = [], set()
    for part in blocks:
        if not isinstance(part, dict) or (infinite and ("encoding" in part or "compression" in part)):
            raise ValueError("invalid block or chunk-level encoding")
        width = integer(part.get("width"), "width", 1)
        height = integer(part.get("height"), "height", 1)
        x = integer(part.get("x", None if infinite else 0), "x")
        y = integer(part.get("y", None if infinite else 0), "y")
        count = width * height
        budget["cells"] += count
        if budget["cells"] > MAX_CELLS:
            raise ValueError("map exceeds 262144-cell decoded budget")
        words = decode(part.get("data"), encoding, codec, count)
        rows = [words[start:start + width] for start in range(0, count, width)]
        if infinite:
            for j in range(y, y + height):
                for i in range(x, x + width):
                    if (i, j) in occupied:
                        raise ValueError(f"chunks overlap at ({i}, {j})")
                    occupied.add((i, j))
        result.append(dict(origin=[x, y], width=width, height=height, rows=rows))
    return dict(id=layer["id"], encoding=encoding, compression=codec, blocks=result)


def analyze(path):
    if not path.is_file():
        raise ValueError("expected a local file")
    with path.open("rb") as source:
        raw = source.read(MAX_INPUT + 1)
    if len(raw) > MAX_INPUT:
        raise ValueError("map exceeds 8 MiB")
    doc = json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                     parse_float=finite, parse_constant=finite)
    if not isinstance(doc, dict) or doc.get("type") != "map" or type(doc.get("infinite")) is not bool:
        raise ValueError("expected a map with boolean infinite")
    budget = dict(cells=0, blocks=0)
    layers = []
    for layer in tile_layers(doc.get("layers"), set()):
        try:
            layers.append(decode_layer(layer, doc["infinite"], budget))
        except (ValueError, zlib.error) as exc:
            raise ValueError(f"layer {layer['id']}: {exc}") from None
    if not layers:
        raise ValueError("no tile layers")
    return dict(infinite=doc["infinite"], cells=budget["cells"],
                decoded_bytes=4 * budget["cells"], layers=layers)


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError("usage: decode_tmj_blocks.py FILE")
        output = json.dumps(analyze(Path(sys.argv[1])))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
    print(output)
