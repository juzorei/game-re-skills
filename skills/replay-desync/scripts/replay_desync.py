"""Find the earliest observed difference in a state field at shared replay ticks."""

import argparse
import csv
import json
from collections.abc import Iterable, Iterator
from pathlib import Path

Trace = dict[int, str]


def text_lines(lines: Iterable[str]) -> Iterator[str]:
    """Reject binary contamination that csv.reader accepts as state text."""
    for number, line in enumerate(lines, 1):
        if "\x00" in line:
            raise ValueError(f"line {number}: unexpected NUL byte in CSV")
        yield line


def load(path: Path, field: str) -> Trace:
    """Validate the entire CSV before using its insertion order as tick order."""
    trace: Trace = {}
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = csv.reader(text_lines(stream), strict=True)
            header = next(rows, [])
            if any(not h.strip() for h in header) or len(header) != len(set(header)):
                raise ValueError("expected unique, nonblank column names")
            if "tick" not in header or field not in header:
                raise ValueError(f"expected columns 'tick' and {field!r}")
            tick_col, state_col = header.index("tick"), header.index(field)
            previous = -1
            for row in rows:
                line = rows.line_num
                if len(row) != len(header):
                    raise ValueError(f"line {line}: expected {len(header)} columns")
                token, state = row[tick_col], row[state_col]
                if not token.isascii() or not token.isdecimal():
                    raise ValueError(
                        f"line {line}: expected a nonnegative integer tick"
                    )
                tick = int(token)
                if tick <= previous:
                    raise ValueError(f"line {line}: ticks must strictly increase")
                if not state.strip():
                    raise ValueError(f"line {line}: empty {field!r} state")
                trace[tick] = state
                previous = tick
        if not trace:
            raise ValueError("expected at least one data row")
    except (OSError, ValueError, csv.Error) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    return trace


def gaps(trace: Trace, start: int, end: int) -> list[tuple[int, int]]:
    """Return inclusive gaps in the joint window without expanding sparse ticks."""
    missing = []
    expected = start
    for tick in trace:
        if tick > expected:
            missing.append((expected, tick - 1))
        expected = tick + 1
    if expected <= end:
        missing.append((expected, end))
    return missing


def compare(left: Trace, right: Trace, field: str) -> dict[str, object]:
    """Compare shared ticks only, keeping sampling gaps separate from differences."""
    start = min(next(iter(left)), next(iter(right)))
    end = max(next(reversed(left)), next(reversed(right)))
    missing = {"left": gaps(left, start, end), "right": gaps(right, start, end)}
    common = 0
    last_match = None
    difference = None
    earlier_gap = None
    for tick, state in left.items():
        if tick not in right:
            continue
        common += 1
        if difference is not None:
            continue
        if state == right[tick]:
            last_match = tick
        else:
            difference = {"tick": tick, "left": state, "right": right[tick]}
            earlier_gap = any(
                ranges and ranges[0][0] < tick for ranges in missing.values()
            )
    return {
        "field": field,
        "window": [start, end],
        "common_ticks": common,
        "missing_ranges": missing,
        "last_match_before": last_match,
        "first_observed_difference": difference,
        "earlier_gap": earlier_gap,
    }


def main() -> None:
    """Emit one JSON report or an actionable diagnostic and exit status 2."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    parser.add_argument(
        "--field", default="state", help="stable state column (default: state)"
    )
    args = parser.parse_args()
    if args.field == "tick" or not args.field.strip():
        parser.error("--field must name a nonblank column other than 'tick'")
    try:
        left = load(args.left, args.field)
        right = load(args.right, args.field)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(compare(left, right, args.field), indent=2))


if __name__ == "__main__":
    main()
