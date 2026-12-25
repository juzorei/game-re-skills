"""Validate saved educational gamepad report framing without interpreting controls."""

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

MAX_BITS = 4096 * 8


@dataclass(frozen=True)
class Layout:
    """One byte-aligned input report with an optional numeric prefix."""

    report_id: int | None
    payload_bytes: int
    zero_mask: int

    @property
    def report_bytes(self) -> int:
        """Count the optional identifier once, outside the payload."""
        return self.payload_bytes + int(self.report_id is not None)


def unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Refuse ambiguous duplicate keys at any level of the layout."""
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key in layout")
    return result


def load_layout(path: Path) -> Layout:
    """Compute the payload width and profile-specific padding mask in bit order."""
    with path.open(encoding="utf-8-sig") as stream:
        profile = json.load(stream, object_pairs_hook=unique_keys)
    if not isinstance(profile, dict) or set(profile) != {"report_id", "fields"}:
        raise ValueError("expected report_id and fields in the layout")
    report_id = profile["report_id"]
    if report_id is not None and (
        type(report_id) is not int or not 1 <= report_id <= 255
    ):
        raise ValueError("report_id must be null or an integer from 1 to 255")
    fields = profile["fields"]
    if not isinstance(fields, list) or not fields:
        raise ValueError("expected a nonempty fields array")
    offset = mask = 0
    for i, field in enumerate(fields):
        if not isinstance(field, dict) or set(field) != {"kind", "size_bits", "count"}:
            raise ValueError(f"field {i}: expected kind, size_bits and count")
        size, count = field["size_bits"], field["count"]
        if any(type(n) is not int or n <= 0 for n in (size, count)):
            raise ValueError(f"field {i}: expected positive integer size and count")
        width = size * count
        if width > MAX_BITS - offset:
            raise ValueError("payload exceeds the 4096-byte teaching limit")
        if field["kind"] == "zero_pad":
            mask |= ((1 << width) - 1) << offset
        elif field["kind"] != "data":
            raise ValueError(f"field {i}: expected data or zero_pad")
        offset += width
    if offset % 8:
        raise ValueError("layout must account for all bits including final padding")
    return Layout(report_id, offset // 8, mask)


def check_reports(path: Path, layout: Layout) -> dict[str, int | None]:
    """Check length, prefix and required-zero bits without dumping report bytes."""
    count = 0
    # Preserve universal newlines. Let fromhex reject non-ASCII on its own line,
    # not during read-ahead while a preceding report is still being checked.
    with path.open(encoding="ascii", errors="surrogateescape") as stream:
        for count, line in enumerate(stream, 1):
            try:
                report = bytes.fromhex(line)
            except ValueError as exc:
                raise ValueError(f"line {count}: invalid ASCII hex pairs") from exc
            if not report:
                raise ValueError(f"line {count}: expected a hex report")
            if len(report) != layout.report_bytes:
                raise ValueError(
                    f"line {count}: expected length {layout.report_bytes}, got {len(report)}"
                )
            if layout.report_id is not None:
                if report[0] != layout.report_id:
                    raise ValueError(f"line {count}: unexpected report ID")
                report = report[1:]
            if int.from_bytes(report, "little") & layout.zero_mask:
                raise ValueError(f"line {count}: profile requires zero padding")
    if not count:
        raise ValueError("expected at least one saved gamepad report")
    return {
        "report_id": layout.report_id,
        "payload_bits": layout.payload_bytes * 8,
        "payload_bytes": layout.payload_bytes,
        "report_bytes": layout.report_bytes,
        "zero_pad_bits": layout.zero_mask.bit_count(),
        "checked_reports": count,
    }


def main() -> None:
    """Read two regular files and return a summary or an error with status 2."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "layout", type=Path, help="published input-report layout as JSON"
    )
    parser.add_argument(
        "reports", type=Path, help="one saved report per ASCII hex line"
    )
    args = parser.parse_args()
    try:
        if not args.layout.is_file() or not args.reports.is_file():
            raise ValueError("expected two regular local files")
        report = check_reports(args.reports, load_layout(args.layout))
    except (ValueError, OSError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
