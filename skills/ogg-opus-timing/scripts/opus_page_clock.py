"""Reconcile page granules and Opus packet durations for one zero-origin Ogg stream."""

import json
import sys
from struct import unpack_from
from pathlib import Path

LIMIT = 16 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


def crc_entry(value):
    value <<= 24
    for _ in range(8):
        value = ((value << 1) ^ (0x04C11DB7 if value >> 31 else 0)) & 0xffffffff
    return value


CRC_TABLE = tuple(map(crc_entry, range(256)))


def page_crc(page):
    buf = bytearray(page)
    buf[22:26] = bytes(4)
    value = 0
    for b in buf:
        value = ((value << 8) & 0xffffffff) ^ CRC_TABLE[(value >> 24) ^ b]
    return value


def duration(packet):
    require(packet, "empty Opus packet")
    config, code = packet[0] >> 3, packet[0] & 3
    if config < 12:
        samples = (480, 960, 1920, 2880)[config % 4]
    elif config < 16:
        samples = (480, 960)[config % 2]
    else:
        samples = (120, 240, 480, 960)[config % 4]
    if code == 3:
        require(len(packet) >= 2, "missing Opus frame count")
        count = packet[1] & 63
    else:
        count = 1 if code == 0 else 2
    require(0 < samples * count <= 5760, "invalid Opus packet duration")
    return samples * count


def check_tags(packet):
    require(packet[:8] == b"OpusTags" and len(packet) >= 16, "expected OpusTags")
    pos = 12 + unpack_from("<I", packet, 8)[0]
    require(pos + 4 <= len(packet), "truncated vendor")
    count = unpack_from("<I", packet, pos)[0]
    pos += 4
    require(count <= 16384, "too many comments")
    for _ in range(count):
        require(pos + 4 <= len(packet), "missing comment length")
        pos += 4 + unpack_from("<I", packet, pos)[0]
        require(pos <= len(packet), "truncated comment")


def analyze(data):
    cursor = decoded = 0
    pages = []
    pending = bytearray()
    finished = False
    while cursor < len(data):
        seq = len(pages)
        require(not finished and seq < 16384, "trailing data, chained stream or page limit")
        require(cursor + 27 <= len(data), f"short Ogg header at {cursor}")
        magic, version, flags, gp, sid, number, crc, n = unpack_from("<4sBBqIIIB", data, cursor)
        require(magic == b"OggS" and version == 0 and flags < 8, f"bad page header at {cursor}")
        if not seq:
            serial = sid
        require(number == seq and sid == serial, f"expected page {seq} of serial {serial}")
        require(bool(flags & 2) == (seq == 0), f"unexpected BOS state at page {seq}")
        require(bool(flags & 1) == bool(pending), f"continuation mismatch at page {seq}")
        finished = bool(flags & 4)
        pos = cursor + 27 + n
        laces = data[cursor + 27:pos]
        end = pos + sum(laces)
        require(n and end <= len(data), f"empty or incomplete page {seq}")
        require(page_crc(data[cursor:end]) == crc, f"Ogg CRC disagrees on page {seq}")
        packets = []
        for size in laces:
            pending.extend(data[pos:pos+size])
            pos += size
            require(len(pending) <= 1024 * 1024, "packet exceeds 1 MiB")
            if size < 255:
                packets.append(bytes(pending))
                pending.clear()
        if seq < 2:
            require(gp == 0 and not finished and len(packets) == 1 and not pending,
                    "need one complete header packet on each of the first two pages")
            if seq == 0:
                head = packets[0]
                require(len(head) == 19 and head[:9] == b"OpusHead\x01" and head[9] in (1, 2)
                        and head[18] == 0, "need OpusHead v1 mono/stereo family 0")
                skip, hint = unpack_from("<HI", head, 10)
            else:
                check_tags(packets[0])
        else:
            before = decoded
            decoded += sum(map(duration, packets))
            if finished:
                require(packets and not pending and before <= gp <= decoded and gp >= skip,
                        "EOS granule outside last page or before pre-skip")
            else:
                require(gp == (decoded if packets else -1), f"zero-origin granule mismatch on page {seq}")
        pages.append({"offset": cursor, "granule": gp, "packets": len(packets), "decoded_end": decoded})
        cursor = end
    require(finished, "missing audio EOS page")
    return {"serial": serial, "input_rate_hint": hint, "pre_skip": skip, "decoded_samples": decoded,
            "end_trim": decoded - gp, "playable_samples": gp - skip, "seconds": (gp - skip) / 48000,
            "pages": pages}


def main():
    try:
        require(len(sys.argv) == 2, "usage: opus_page_clock.py FILE")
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
