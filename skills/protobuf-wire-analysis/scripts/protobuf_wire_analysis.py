"""Map the top-level wire boundaries of one local Protobuf teaching sample."""

import argparse
import json
from pathlib import Path

MAX_INPUT_BYTES = 1 << 20
MAX_FIELDS = 10_000


def read_message(path: Path, as_hex: bool) -> bytes:
    """Read a bounded raw message or ASCII hex pairs, never a stream of frames."""
    if not path.is_file():
        raise ValueError("expected a regular local file")
    with path.open("rb") as stream:
        data = stream.read(MAX_INPUT_BYTES + 1)
    if len(data) > MAX_INPUT_BYTES:
        raise ValueError(f"input exceeds the {MAX_INPUT_BYTES}-byte limit")
    if not as_hex:
        return data
    try:
        return bytes.fromhex(data.decode("ascii"))
    except ValueError as exc:
        raise ValueError(
            "expected ASCII hex pairs separated only by whitespace"
        ) from exc


def varint(data: bytes, start: int, bits: int) -> tuple[int, int]:
    """Return the unsigned integer and next offset; bound width and final bits."""
    value = 0
    offset = start
    for shift in range(0, bits, 7):
        if offset == len(data):
            raise ValueError(f"offset {start}: truncated varint")
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            if value >= 1 << bits:
                break
            return value, offset
    raise ValueError(f"offset {start}: varint exceeds {bits} bits")


def map_fields(data: bytes) -> dict[str, object]:
    """Record each occurrence in wire order, skipping LEN bodies as opaque bytes."""
    fields: list[dict[str, int]] = []
    offset = 0
    while offset < len(data):
        if len(fields) == MAX_FIELDS:
            raise ValueError(f"offset {offset}: exceeded the {MAX_FIELDS}-field limit")
        start = offset
        tag, offset = varint(data, offset, 32)
        number, wire = tag >> 3, tag & 7
        if number == 0:
            raise ValueError(f"offset {start}: field number zero")

        match wire:
            case 0:
                _, end = varint(data, offset, 64)
            case 1:
                end = offset + 8
            case 2:
                length, offset = varint(data, offset, 31)
                end = offset + length
            case 5:
                end = offset + 4
            case 3 | 4:
                raise ValueError(f"offset {start}: groups are not supported")
            case _:
                raise ValueError(f"offset {start}: invalid wire type {wire}")
        if end > len(data):
            raise ValueError(f"offset {start}: payload extends past the message")
        fields.append(
            {
                "offset": start,
                "field_number": number,
                "wire_type": wire,
                "size_bytes": end - start,
                "payload_bytes": end - offset,
            }
        )
        offset = end
    return {"message_bytes": len(data), "fields": fields}


def main() -> None:
    """Emit only a complete structural report or a diagnostic with exit code 2."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("message", type=Path, help="one unframed local message")
    parser.add_argument("--hex", action="store_true", help="read ASCII hex pairs")
    args = parser.parse_args()
    try:
        report = map_fields(read_message(args.message, args.hex))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
