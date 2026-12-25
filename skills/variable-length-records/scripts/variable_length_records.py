"""Walk one bounded local table of unsigned length-prefixed records."""

import argparse
import codecs
import json
from pathlib import Path
from typing import Literal

MAX_BYTES = 1 << 20
MAX_RECORDS = 10_000


def read_table(path: Path, as_hex: bool) -> bytes:
    """Read raw bytes or ASCII hex pairs without loading an unbounded file."""
    if not path.is_file():
        raise ValueError("expected a local file")
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError(f"input exceeds {MAX_BYTES} bytes")
    if not as_hex:
        return raw
    try:
        return bytes.fromhex(raw.decode("ascii"))
    except ValueError as exc:
        raise ValueError(
            "expected ASCII hex pairs with optional whitespace between bytes"
        ) from exc


def utf8_end(data: bytes, pos: int, end: int, count: int) -> int:
    """Consume exactly count Unicode scalar values without reading the next header."""
    decoder = codecs.getincrementaldecoder("utf-8")(errors="strict")
    while count:
        if pos == end:
            raise ValueError("insufficient UTF-8 payload before section end")
        try:
            if decoder.decode(data[pos : pos + 1]):
                count -= 1
        except UnicodeDecodeError as exc:
            raise ValueError(f"invalid UTF-8 at byte {pos}") from exc
        pos += 1
    return pos


def walk(
    data: bytes,
    *,
    start: int,
    end: int,
    width: int,
    endian: Literal["little", "big"],
    length: Literal["record", "payload"],
    unit: Literal["bytes", "utf8-codepoints"],
    count: int | None,
) -> dict[str, object]:
    """Check each range against the declared section, including the final record."""
    if not 0 <= start <= end <= len(data):
        raise ValueError("require 0 <= start <= end <= input size")
    if count is not None and not 0 <= count <= MAX_RECORDS:
        raise ValueError(f"count must be in 0..{MAX_RECORDS}")
    if length == "record" and unit != "bytes":
        raise ValueError("whole-record lengths must use bytes, not characters")
    records = []
    pos = start
    while pos < end:
        if len(records) == MAX_RECORDS:
            raise ValueError(f"more than {MAX_RECORDS} records at offset {pos}")
        if width > end - pos:
            raise ValueError(f"offset {pos}: incomplete length prefix")
        payload = pos + width
        declared = int.from_bytes(data[pos:payload], endian)
        units = declared - width if length == "record" else declared
        if units < 0:
            raise ValueError(f"offset {pos}: record length is smaller than its prefix")
        if units > end - payload:
            raise ValueError(
                f"offset {pos}: declared payload cannot fit before section end"
            )
        if unit == "utf8-codepoints":
            try:
                stop = utf8_end(data, payload, end, units)
            except ValueError as exc:
                raise ValueError(f"offset {pos}: {exc}") from exc
        else:
            stop = payload + units
        records.append(
            {
                "start": pos,
                "declared": declared,
                "payload_start": payload,
                "payload_bytes": stop - payload,
                "end": stop,
            }
        )
        pos = stop
    if count is not None and len(records) != count:
        raise ValueError(f"expected count {count}, observed {len(records)}")
    return {
        "input_bytes": len(data),
        "start": start,
        "end": end,
        "width": width,
        "endian": endian,
        "length": length,
        "unit": unit,
        "record_count": len(records),
        "records": records,
    }


def main() -> None:
    """Emit a complete map or one diagnostic with exit 2, never a partial map."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("file", type=Path)
    parser.add_argument(
        "--hex",
        action="store_true",
        help="decode ASCII hex pairs before applying bounds",
    )
    parser.add_argument(
        "--start", type=int, default=0, help="inclusive byte offset (default: 0)"
    )
    parser.add_argument(
        "--end", type=int, help="exclusive byte offset (default: end of input)"
    )
    parser.add_argument(
        "--width",
        type=int,
        choices=(1, 2, 4),
        default=2,
        help="prefix bytes (default: 2)",
    )
    parser.add_argument("--endian", choices=("little", "big"), default="little")
    parser.add_argument(
        "--length",
        choices=("payload", "record"),
        default="payload",
        help="whether the prefix excludes or includes itself",
    )
    parser.add_argument("--unit", choices=("bytes", "utf8-codepoints"), default="bytes")
    parser.add_argument(
        "--count", type=int, help="independent expected number of records"
    )
    args = parser.parse_args()
    try:
        data = read_table(args.file, args.hex)
        report = walk(
            data,
            start=args.start,
            end=len(data) if args.end is None else args.end,
            width=args.width,
            endian=args.endian,
            length=args.length,
            unit=args.unit,
            count=args.count,
        )
    except (OSError, ValueError) as exc:
        parser.error(f"{args.file}: {exc}")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
