"""Measure complete intervals in a saved, single-channel digital edge export."""

import argparse
import csv
import json
from pathlib import Path


def decimal(token: str) -> int:
    """Read a nonnegative sample index or rate without implicit unit conversion."""
    if not token.isascii() or not token.isdecimal() or len(token) > 19:
        raise ValueError("expected up to 19 unsigned decimal digits")
    return int(token)


def measure(path: Path, rate: int) -> dict[str, object]:
    """Exclude open boundary intervals and use actual rising edges for periods."""
    if rate == 0:
        raise ValueError("sample rate in Hz must be positive")
    if not path.is_file():
        raise ValueError("expected a regular local edge CSV")
    periods: list[int] = []
    intervals = []
    previous_rise = None
    previous_sample = 0
    edges = 0
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        if next(rows, []) != ["sample", "level"]:
            raise ValueError("expected sample,level header")
        baseline = next(rows, [])
        if baseline not in (["0", "0"], ["0", "1"]):
            raise ValueError("expected initial state 0,0 or 0,1")
        level = int(baseline[1])
        for row in rows:
            if len(row) != 2 or row[1] not in ("0", "1"):
                raise ValueError(
                    f"line {rows.line_num}: expected sample and binary level"
                )
            sample, new_level = decimal(row[0]), int(row[1])
            if sample <= previous_sample or new_level == level:
                raise ValueError(
                    f"line {rows.line_num}: require increasing samples and alternating levels"
                )
            if edges:
                width = sample - previous_sample
                intervals.append(
                    {
                        "start": previous_sample,
                        "end": sample,
                        "level": level,
                        "samples": width,
                        "seconds": width / rate,
                    }
                )
            if new_level == 1:
                if previous_rise is not None:
                    periods.append(sample - previous_rise)
                previous_rise = sample
            edges += 1
            previous_sample, level = sample, new_level
    return {
        "sample_hz": rate,
        "sample_period_s": 1 / rate,
        "edge_count": edges,
        "intervals": intervals,
        "one_sample_intervals": sum(row["samples"] == 1 for row in intervals),
        "rising_periods_samples": periods,
        "mean_cycle_hz": len(periods) * rate / sum(periods) if periods else None,
    }


def main() -> None:
    """Print only the complete timeline, or diagnose an invalid export on stderr."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path, help="normalized sample,level CSV")
    parser.add_argument(
        "--sample-hz",
        required=True,
        type=decimal,
        help="uniform sample rate in integer Hz",
    )
    args = parser.parse_args()
    try:
        report = measure(args.trace, args.sample_hz)
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(f"{args.trace}: {exc}")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
