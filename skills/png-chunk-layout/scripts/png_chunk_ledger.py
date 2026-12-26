"""Map static PNG chunk ranges and check core order, palette rules and CRCs."""

import json
import sys
from struct import unpack_from
from zlib import crc32
from pathlib import Path

LIMIT = 64 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


DEPTHS = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}


def analyze(data):
    require(data[:8] == b"\x89PNG\r\n\x1a\n", "missing PNG signature")
    cursor = 8
    chunks = []
    palette = idats = total = 0
    while cursor < len(data):
        require(len(chunks) < 16384, "too many chunks")
        require(len(data) - cursor >= 12, f"incomplete chunk at {cursor}")
        size, raw = unpack_from(">I4s", data, cursor)
        start = cursor + 8
        end = start + size
        require(end + 4 <= len(data), f"chunk at {cursor} needs end {end + 4}")
        require(raw.isalpha() and raw[2:3].isupper(), f"invalid type at {cursor + 4}")
        tag = raw.decode("ascii")
        actual = crc32(memoryview(data)[cursor + 4:end])
        require(actual == unpack_from(">I", data, end)[0], f"{tag} CRC disagrees at {end}")
        ancillary = tag[0].islower()
        require(tag not in ("acTL", "fcTL", "fdAT"), "APNG not supported")
        require(tag == "IHDR" or chunks, "IHDR must be first")
        if tag == "IHDR":
            require(not chunks and size == 13, "need a single leading 13-byte IHDR")
            width, height, depth, color, comp, filt, interlace = unpack_from(">IIBBBBB", data, start)
            require(0 < width < 2**31 and 0 < height < 2**31, "invalid dimensions")
            require(depth in DEPTHS.get(color, ()), "invalid color/depth combination")
            require(comp == filt == 0 and interlace in (0, 1), "unsupported PNG method")
        elif tag == "PLTE":
            require(not idats and not palette and color not in (0, 4), "unexpected PLTE")
            require(0 < size <= 768 and size % 3 == 0, "invalid PLTE length")
            palette = size // 3
            require(color != 3 or palette <= 2**depth, "palette exceeds index depth")
        elif tag == "IDAT":
            require(not idats or chunks[-1]["type"] == "IDAT", "IDAT run interrupted")
            require(color != 3 or palette, "indexed image needs PLTE before IDAT")
            idats += 1
            total += size
        elif tag == "IEND":
            require(idats and size == 0 and end + 4 == len(data), "expected empty final IEND after IDAT")
        else:
            require(ancillary, f"unknown critical type {tag}")
        chunks.append({"type": tag, "header": cursor, "payload": [start, end], "crc_offset": end,
                       "ancillary": ancillary})
        cursor = end + 4
    require(chunks and chunks[-1]["type"] == "IEND", "missing IEND")
    return {"width": width, "height": height, "color_type": color, "bit_depth": depth,
            "palette_entries": palette, "idat_count": idats, "idat_bytes": total, "chunks": chunks}


def main():
    try:
        require(len(sys.argv) == 2, "usage: png_chunk_ledger.py FILE")
        path = Path(sys.argv[1])
        require(path.is_file(), "expected a local regular file")
        with path.open("rb") as stream:
            data = stream.read(LIMIT + 1)
        require(len(data) <= LIMIT, f"input exceeds {LIMIT} bytes")
        report = analyze(data)
        print(json.dumps(report, allow_nan=False))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
