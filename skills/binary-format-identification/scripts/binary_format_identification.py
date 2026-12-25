"""Check a bounded header for PNG, GIF, RIFF/WAVE or SQLite 3, ignoring the name."""

import argparse
import json
import os
import struct
import zlib
from pathlib import Path
from typing import Literal

Status = Literal["match", "incomplete", "inconsistent", "unknown"]
Report = dict[str, object]
PNG_DEPTHS = {
    0: {1, 2, 4, 8, 16},
    2: {8, 16},
    3: {1, 2, 4, 8},
    4: {8, 16},
    6: {8, 16},
}


def result(status: Status, candidate: str | None, reason: str, **fields: int) -> Report:
    """Distinguish header evidence from a claim about the entire file."""
    return {
        "status": status,
        "candidate": candidate,
        "reason": reason,
        "fields": fields,
    }


def png(header: bytes) -> Report:
    """Check the first chunk's type, size, legal IHDR values and stored CRC."""
    if not b"\0\0\0\rIHDR".startswith(header[8:16]):
        return result("inconsistent", "PNG", "expected a 13-byte IHDR first")
    if len(header) < 33:
        return result("incomplete", "PNG", "need 33 bytes through the IHDR CRC")
    width, height, depth, color, method, filt, interlace, crc = struct.unpack_from(
        ">IIBBBBBI", header, 16
    )
    if not (0 < width < 2**31 and 0 < height < 2**31):
        return result("inconsistent", "PNG", "invalid IHDR dimensions")
    if depth not in PNG_DEPTHS.get(color, set()) or method or filt or interlace > 1:
        return result("inconsistent", "PNG", "invalid IHDR color, depth or methods")
    if zlib.crc32(header[12:29]) != crc:
        return result("inconsistent", "PNG", "IHDR CRC does not match")
    return result(
        "match",
        "PNG",
        "PNG signature and 13-byte IHDR with valid fields and CRC",
        width=width,
        height=height,
        bit_depth=depth,
        color_type=color,
    )


def gif(header: bytes, size: int) -> Report:
    """Check the logical screen descriptor and any global color table bounds."""
    if len(header) < 13:
        return result("incomplete", "GIF", "need the 13-byte screen header")
    width, height, packed, background = struct.unpack_from("<HHBB", header, 6)
    if not width or not height:
        return result("inconsistent", "GIF", "zero logical screen dimension")
    colors = 2 << (packed & 7) if packed & 0x80 else 0
    if colors and background >= colors:
        return result("inconsistent", "GIF", "background index exceeds global table")
    if size < 13 + 3 * colors:
        return result("incomplete", "GIF", "global color table extends past EOF")
    return result(
        "match",
        "GIF",
        f"{header[:6].decode('ascii')} screen and global table bounds checked",
        width=width,
        height=height,
        global_colors=colors,
    )


def wave(header: bytes, size: int) -> Report:
    """Check the common RIFF/WAVE profile with a leading fmt chunk."""
    if len(header) < 12:
        return result("incomplete", "RIFF", "need the form type at bytes 8..11")
    if header[8:12] != b"WAVE":
        return result("unknown", None, "RIFF form is not WAVE")
    end = 8 + int.from_bytes(header[4:8], "little")
    if end < 36 or end % 2:
        return result("inconsistent", "WAVE", "invalid RIFF size for a WAVE header")
    if len(header) < 20:
        return result("incomplete", "WAVE", "need the first chunk header")
    if header[12:16] != b"fmt ":
        return result("unknown", None, "only WAVE with a leading fmt chunk is checked")
    length = int.from_bytes(header[16:20], "little")
    if length < 16 or 20 + length + length % 2 > end:
        return result("inconsistent", "WAVE", "fmt size conflicts with RIFF bounds")
    if size < end:
        return result("incomplete", "WAVE", "declared RIFF end exceeds EOF")
    tag, channels, rate, byte_rate, align, bits = struct.unpack_from(
        "<HHIIHH", header, 20
    )
    if not tag or not channels or not rate or not align:
        return result(
            "inconsistent", "WAVE", "zero format, channel count, rate or alignment"
        )
    if tag == 1 and (
        align != channels * ((bits + 7) // 8) or byte_rate != rate * align
    ):
        return result("inconsistent", "WAVE", "PCM frame size or byte rate disagrees")
    return result(
        "match",
        "WAVE",
        "RIFF/WAVE size and leading fmt fields checked",
        riff_end=end,
        format_tag=tag,
        channels=channels,
        sample_rate=rate,
    )


def sqlite(header: bytes, size: int) -> Report:
    """Check page geometry and fixed header fields without opening a database."""
    if len(header) < 100:
        return result("incomplete", "SQLite 3", "need the 100-byte database header")
    encoded = int.from_bytes(header[16:18], "big")
    page = 65536 if encoded == 1 else encoded
    if not 512 <= page <= 65536 or page & (page - 1) or page - header[20] < 480:
        return result("inconsistent", "SQLite 3", "invalid page or reserved size")
    if any(v not in (1, 2) for v in header[18:20]) or header[21:24] != b"\x40\x20\x20":
        return result(
            "inconsistent", "SQLite 3", "unexpected versions or payload fractions"
        )
    if size % page:
        return result("incomplete", "SQLite 3", "file ends within a page")
    declared = int.from_bytes(header[28:32], "big")
    # Ignore a stale in-header size when the change counters disagree.
    if declared and header[24:28] == header[92:96]:
        if declared > size // page:
            return result("incomplete", "SQLite 3", "declared page count exceeds EOF")
        if declared < size // page:
            return result("inconsistent", "SQLite 3", "extra pages beyond declared size")
    return result(
        "match",
        "SQLite 3",
        "SQLite signature, versions, payload fractions and page bounds checked",
        page_size=page,
        pages=size // page,
    )


def identify(header: bytes, size: int) -> Report:
    """Examine offset zero only; a partial magic is a hint, never a match."""
    signatures = {
        b"\x89PNG\r\n\x1a\n": "PNG",
        b"GIF87a": "GIF",
        b"GIF89a": "GIF",
        b"RIFF": "RIFF",
        b"SQLite format 3\0": "SQLite 3",
    }
    for signature, name in signatures.items():
        if header and len(header) < len(signature) and signature.startswith(header):
            return result(
                "incomplete", name, "only a prefix of the signature is present"
            )
        if not header.startswith(signature):
            continue
        if name == "PNG":
            return png(header)
        if name == "GIF":
            return gif(header, size)
        if name == "RIFF":
            return wave(header, size)
        return sqlite(header, size)
    return result("unknown", None, "no supported signature at offset zero")


def main() -> None:
    """Read at most 100 bytes and emit one report, including for unknown input."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        if not args.file.is_file():
            raise ValueError(f"{args.file}: expected a regular file")
        with args.file.open("rb") as source:
            size = os.fstat(source.fileno()).st_size
            header = source.read(100)
        if len(header) != min(100, size):
            raise ValueError(f"{args.file}: short read during header check")
        print(json.dumps({"size": size, **identify(header, size)}, indent=2))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
