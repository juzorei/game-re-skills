"""Verify one small local gzip or zlib stream without emitting the payload."""

import argparse
import json
import zlib
from pathlib import Path

MAX_INPUT = 65536
MAX_OUTPUT = 262144


def wrapper(data: bytes) -> tuple[str, int, list[str]]:
    """Identify a supported wrapper from its header, never from the filename."""
    if data.startswith(b"\x1f\x8b"):
        if len(data) < 10 or data[2] != 8 or data[3] & 0xE0:
            raise ValueError("incomplete or unsupported gzip header")
        return "gzip", 16 + zlib.MAX_WBITS, ["crc32", "isize"]
    if len(data) < 2:
        raise ValueError("incomplete wrapper header")
    cmf, flags = data[:2]
    if cmf & 15 != 8 or cmf >> 4 > 7 or ((cmf << 8) | flags) % 31:
        raise ValueError("not a supported gzip or zlib header")
    if flags & 0x20:
        raise ValueError("preset zlib dictionaries are not supported")
    return "zlib", zlib.MAX_WBITS, ["adler32"]


def inspect(path: Path) -> dict[str, object]:
    """Limit input before decoding and cap actual output independently of any trailer."""
    if not path.is_file():
        raise ValueError(f"{path}: expected a regular file")
    with path.open("rb") as source:
        data = source.read(MAX_INPUT + 1)
    if len(data) > MAX_INPUT:
        raise ValueError(f"input exceeds {MAX_INPUT} bytes")
    kind, window, checks = wrapper(data)
    decoder = zlib.decompressobj(window)
    try:
        # A one-byte sentinel distinguishes an exact fit from over-limit output.
        length = len(decoder.decompress(data, MAX_OUTPUT + 1))
    except zlib.error as exc:
        raise ValueError(f"invalid {kind} stream or failed integrity check") from exc
    if length > MAX_OUTPUT or decoder.unconsumed_tail:
        raise ValueError(f"decoded output exceeds {MAX_OUTPUT} bytes")
    if not decoder.eof:
        raise ValueError(f"incomplete {kind} stream or missing trailer")
    if decoder.unused_data:
        raise ValueError("trailing bytes or additional members are outside this check")
    return {
        "wrapper": kind,
        "input_bytes": len(data),
        "output_bytes": length,
        "verified": checks,
    }


def main() -> None:
    """Emit only counts and verified checks, or a diagnostic with status 2."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        report = inspect(args.file)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
