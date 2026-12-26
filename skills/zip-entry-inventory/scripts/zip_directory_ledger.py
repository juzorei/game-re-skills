"""Inventory classic single-disk ZIP metadata without opening archive members."""

import json
import sys
from struct import unpack_from
from pathlib import Path

LIMIT = 64 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


def directory(data):
    # A signature inside a comment is not sufficient: require a matching comment extent.
    hits = []
    for end in range(len(data) - 22, max(-1, len(data) - 22 - 65536), -1):
        if data[end:end+4] == b"PK\x05\x06" and end + 22 + unpack_from("<H", data, end+20)[0] == len(data):
            hits.append(end)
    require(len(hits) == 1, "missing or ambiguous end of central directory")
    end = hits[0]
    disk, parent, local, count, size, offset = unpack_from("<4HII", data, end+4)
    require(not disk and not parent and local == count and count <= 16384, "need one disk and <=16384 entries")
    require(offset + size == end and 46 * count <= size, "central directory extent mismatch")
    return offset, end, count


def local_extent(data, offset, limit, raw, flags, method, sizes):
    require(offset + 30 <= limit, f"short local header at {offset}")
    sig, _, mode, codec, _, _, crc, packed, size, n, x = unpack_from("<4s5H3I2H", data, offset)
    require((sig, mode, codec) == (b"PK\x03\x04", flags, method), f"local fields differ at {offset}")
    start = offset + 30 + n + x
    stop = start + sizes[1]
    require(stop <= limit and data[offset+30:offset+30+n] == raw, f"local range or name differs at {offset}")
    if flags & 8:
        require((crc, packed, size) in ((0, 0, 0), sizes), "unexpected descriptor placeholders")
        matches = [p + 12 for p in (stop, stop + 4) if p + 12 <= limit
                   and (p == stop or data[stop:p] == b"PK\x07\x08") and unpack_from("<3I", data, p) == sizes]
        require(len(matches) == 1, f"missing or ambiguous data descriptor at {stop}")
        extent = matches[0]
    else:
        require((crc, packed, size) == sizes, f"local size or CRC differs at {offset}")
        extent = stop
    return [start, stop], extent


def analyze(data):
    directory_start, end, count = directory(data)
    cursor = directory_start
    entries, spans, names = [], [], {}
    name_bytes = 0
    for i in range(count):
        require(cursor + 46 <= end and data[cursor:cursor+4] == b"PK\x01\x02", f"missing central entry {i}")
        flags, method = unpack_from("<HH", data, cursor + 8)
        sizes = unpack_from("<III", data, cursor + 16)
        crc, packed, size = sizes
        n, x, comment, disk = unpack_from("<4H", data, cursor + 28)
        offset = unpack_from("<I", data, cursor + 42)[0]
        require(not disk and max(packed, size, offset) < 0xffffffff, "split or ZIP64 entry not supported")
        require(method in (0, 8) and not flags & ~0x80e, "need plain stored or DEFLATE entries")
        require(method != 0 or (size == packed and not flags & 6), "invalid stored entry")
        next_entry = cursor + 46 + n + x + comment
        name_bytes += n
        require(n and next_entry <= end and name_bytes <= 1024 * 1024, f"bad entry lengths or name budget at {i}")
        raw = data[cursor+46:cursor+46+n]
        require(b"\0" not in raw, f"NUL in name at index {i}")
        name = raw.decode("utf-8" if flags & 0x800 else "cp437")
        payload, extent = local_extent(data, offset, directory_start, raw, flags, method, sizes)
        spans.append((offset, extent))
        names.setdefault(name, []).append(i)
        entries.append({"name": name, "directory": name.endswith("/"), "method": method,
                        "local_offset": offset, "payload": payload, "compressed_bytes": packed,
                        "declared_bytes": size, "crc32": f"{crc:08x}", "descriptor": bool(flags & 8)})
        cursor = next_entry
    require(cursor == end, "unaccounted directory bytes")
    last = 0
    for start, stop in sorted(spans):
        require(last <= start, f"overlapping local records at {start}")
        last = stop
    duplicates = [{"name": k, "indices": v} for k, v in names.items() if len(v) > 1]
    return {"directory_offset": directory_start, "entries": entries, "duplicates": duplicates,
            "declared_bytes": sum(e["declared_bytes"] for e in entries),
            "compressed_bytes": sum(e["compressed_bytes"] for e in entries)}


def main():
    try:
        require(len(sys.argv) == 2, "usage: zip_directory_ledger.py FILE")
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
