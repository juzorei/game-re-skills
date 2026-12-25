"""Read specified numeric fields and padding gaps from one known byte span."""

import argparse
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


@dataclass(frozen=True)
class Field:
    """A named half-open interval in the caller's bit numbering convention."""

    name: str
    start: int
    end: int
    signed: bool


def parse_field(spec: str) -> Field:
    """Parse a field declaration without interpreting expressions or file content."""
    match = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*):([0-9]+):([0-9]+)(:signed)?", spec)
    if match is None:
        raise argparse.ArgumentTypeError("expected NAME:START:WIDTH[:signed]")
    name, first, width, signed = match.groups()
    start = int(first)
    if int(width) == 0:
        raise argparse.ArgumentTypeError(f"{name}: width must be positive")
    return Field(name, start, start + int(width), signed is not None)


def read_span(path: Path, offset: int, length: int) -> bytes:
    """Read only a complete 1-8 byte word at a nonnegative absolute file offset."""
    if offset < 0 or not 1 <= length <= 8:
        raise ValueError("offset must be nonnegative and length must be 1..8 bytes")
    if not path.is_file():
        raise ValueError(f"{path}: expected a regular file")
    with path.open("rb") as source:
        if offset + length > os.fstat(source.fileno()).st_size:
            raise ValueError(f"{path}: requested span extends beyond end of file")
        source.seek(offset)
        data = source.read(length)
    if len(data) != length:
        raise ValueError(f"{path}: short read at offset {offset}")
    return data


def decode(
    data: bytes,
    byte_order: Literal["little", "big"],
    bit_order: Literal["lsb0", "msb0"],
    fields: list[Field],
) -> dict[str, object]:
    """Number the assembled word, preserving numeric significance within each slice."""
    bits = len(data) * 8
    word = int.from_bytes(data, byte_order)

    def extract(start: int, end: int, signed: bool = False) -> int:
        """Return an unsigned or two's-complement integer without reversing bits."""
        shift = start if bit_order == "lsb0" else bits - end
        width = end - start
        value = (word >> shift) & ((1 << width) - 1)
        if signed and value & (1 << (width - 1)):
            value -= 1 << width
        return value

    values: dict[str, dict[str, object]] = {}
    padding: list[dict[str, object]] = []
    cursor = 0
    for field in sorted(fields, key=lambda f: f.start):
        if field.name in values:
            raise ValueError(f"duplicate field name: {field.name}")
        if field.end > bits:
            raise ValueError(f"{field.name}: field extends beyond {bits} bits")
        if field.start < cursor:
            raise ValueError(f"{field.name}: overlapping fields")
        if field.start > cursor:
            padding.append(
                {"range": [cursor, field.start], "value": extract(cursor, field.start)}
            )
        values[field.name] = {
            "range": [field.start, field.end],
            "signed": field.signed,
            "value": extract(field.start, field.end, field.signed),
        }
        cursor = field.end
    if cursor < bits:
        padding.append({"range": [cursor, bits], "value": extract(cursor, bits)})
    return {
        "bytes_hex": data.hex(),
        "length": len(data),
        "byte_order": byte_order,
        "bit_order": bit_order,
        "fields": values,
        "padding": padding,
    }


def main() -> None:
    """Emit one complete JSON layout or an exit-2 diagnostic."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("file", type=Path)
    parser.add_argument(
        "--offset", type=lambda s: int(s, 16 if s.lower().startswith("0x") else 10),
        required=True, help="byte offset in decimal or 0x-prefixed hexadecimal",
    )
    parser.add_argument("--length", type=int, required=True, help="word size in bytes")
    parser.add_argument("--byte-order", choices=("little", "big"), required=True)
    parser.add_argument("--bit-order", choices=("lsb0", "msb0"), required=True)
    parser.add_argument(
        "--field",
        type=parse_field,
        action="append",
        required=True,
        metavar="NAME:START:WIDTH[:signed]",
    )
    args = parser.parse_args()
    try:
        data = read_span(args.file, args.offset, args.length)
        report = decode(data, args.byte_order, args.bit_order, args.field)
        print(json.dumps({"offset": args.offset, **report}, indent=2))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
