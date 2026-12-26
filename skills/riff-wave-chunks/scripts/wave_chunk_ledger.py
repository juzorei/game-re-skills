"""Walk classic RIFF/WAVE top-level chunks and account for integer PCM frames."""

import json
import sys
from struct import unpack_from
from pathlib import Path

LIMIT = 64 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


def analyze(data):
    require(len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE",
            "expected classic RIFF/WAVE at byte 0")
    end = 8 + unpack_from("<I", data, 4)[0]
    require(12 <= end <= len(data), f"RIFF end {end} outside copy")
    cursor = 12
    chunks = []
    fmt = frames = None
    while cursor < end:
        require(len(chunks) < 16384, "too many chunks")
        require(end - cursor >= 8, f"short chunk header at {cursor}")
        tag, size = unpack_from("<4sI", data, cursor)
        require(all(32 <= b < 127 for b in tag), f"non-printable FOURCC at {cursor}")
        start = cursor + 8
        stop = start + size
        pad = size % 2
        require(stop + pad <= end, f"chunk at {cursor} needs bytes through {stop + pad - 1}")
        require(not pad or data[stop] == 0, f"expected zero pad at {stop}")
        chunks.append({"id": tag.decode("ascii"), "header": cursor, "payload": [start, stop], "pad": pad})
        if tag == b"fmt ":
            require(fmt is None and size in (16, 18), "expected one 16 or 18 byte PCM fmt")
            require(size == 16 or data[start+16:stop] == b"\0\0", "unsupported PCM extension")
            fmt = unpack_from("<HHIIHH", data, start)
            code, channels, rate, byte_rate, align, bits = fmt
            require(code == 1 and channels > 0 and rate > 0 and bits in (8, 16, 24, 32),
                    "expected integer PCM with positive channels and sample rate")
            require(align == channels * (bits // 8), "PCM block alignment mismatch")
            require(byte_rate == rate * align, "PCM byte rate mismatch")
        elif tag == b"data":
            require(fmt is not None and frames is None, "need one data chunk after fmt")
            require(size % align == 0, "partial PCM frame")
            frames = size // align
        cursor = stop + pad
    require(frames is not None, "missing PCM data")
    return {"riff_end": end, "trailing_bytes": len(data) - end, "chunks": chunks,
            "channels": channels, "sample_rate": rate, "bits": bits, "block_align": align,
            "byte_rate": byte_rate, "frames": frames, "seconds": frames / rate}


def main():
    try:
        require(len(sys.argv) == 2, "usage: wave_chunk_ledger.py FILE")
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
