"""Measure complete intervals on one channel of a saved digital CSV export."""

import argparse
import csv
import json
import re
from collections.abc import Iterator
from decimal import Decimal, localcontext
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


def saleae_states(path: Path, channel: str) -> Iterator[tuple[Decimal, int]]:
    """Read full digital snapshots, retaining only the named channel's state."""
    if not path.is_file():
        raise ValueError("expected a regular local digital CSV")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        header = next(rows, [])
        if (
            len(header) < 2
            or header[0] != "Time [s]"
            or len(set(header)) != len(header)
            or any(not name.strip() or not name.isprintable() for name in header)
        ):
            raise ValueError(
                "expected Time [s] followed by unique digital channel names"
            )
        if channel not in header[1:]:
            raise ValueError(f"no digital channel named {channel!r}")
        index = header.index(channel)
        previous = None
        for row in rows:
            if len(row) != len(header) or any(bit not in ("0", "1") for bit in row[1:]):
                raise ValueError(
                    f"line {rows.line_num}: expected time and one bit per channel"
                )
            if not re.fullmatch(r"[+-]?[0-9]{1,18}(?:\.[0-9]{1,18})?", row[0]):
                raise ValueError(f"line {rows.line_num}: expected fixed-point seconds")
            timestamp = Decimal(row[0])
            if previous is not None and timestamp <= previous:
                raise ValueError(f"line {rows.line_num}: times must strictly increase")
            previous = timestamp
            yield timestamp, int(row[index])


def measure_saleae(path: Path, channel: str) -> dict[str, object]:
    """Subtract exported seconds directly, without inferring a sampling grid."""
    states = saleae_states(path, channel)
    initial = next(states, None)
    if initial is None:
        raise ValueError("missing initial digital state")
    last_time, level = initial
    first_edge = last_edge = previous_rise = None
    periods: list[Decimal] = []
    intervals = []
    edges = 0
    # Up to 18 whole + 18 fractional digits, plus a carry across zero.
    with localcontext(prec=40):
        for last_time, new_level in states:
            if new_level == level:
                continue  # Another channel changed, or this is a closing snapshot.
            if last_edge is None:
                first_edge = last_time
            else:
                intervals.append(
                    {
                        "start_s": format(last_edge, "f"),
                        "end_s": format(last_time, "f"),
                        "level": level,
                        "seconds": format(last_time - last_edge, "f"),
                    }
                )
            if new_level == 1:
                if previous_rise is not None:
                    periods.append(last_time - previous_rise)
                previous_rise = last_time
            edges += 1
            last_edge, level = last_time, new_level
        mean_hz = float(len(periods) / sum(periods)) if periods else None
    return {
        "format": "saleae",
        "channel": channel,
        "time_unit": "s",
        "initial": {"time_s": format(initial[0], "f"), "level": initial[1]},
        "last_observation": {"time_s": format(last_time, "f"), "level": level},
        "first_edge_s": format(first_edge, "f") if first_edge is not None else None,
        "last_edge_s": format(last_edge, "f") if last_edge is not None else None,
        "edge_count": edges,
        "intervals": intervals,
        "rising_periods_s": [format(period, "f") for period in periods],
        "mean_cycle_hz": mean_hz,
    }


class SelectOnce(argparse.Action):
    """Do not silently replace a selection with a later flag."""

    def __call__(self, parser, namespace, values, option_string=None) -> None:
        if getattr(namespace, self.dest) is not None:
            parser.error(f"specify {option_string} only once")
        setattr(namespace, self.dest, values)


def main() -> None:
    """Print only the complete timeline, or diagnose an invalid export on stderr."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path, help="local digital CSV")
    parser.add_argument(
        "--format",
        choices=("normalized", "saleae"),
        action=SelectOnce,
        help="default: normalized",
    )
    parser.add_argument(
        "--channel",
        action=SelectOnce,
        help="exact digital column name in Saleae Logic 2 CSV",
    )
    parser.add_argument(
        "--sample-hz",
        type=decimal,
        help="uniform sample rate in integer Hz (normalized only)",
    )
    args = parser.parse_args()
    try:
        if args.format == "saleae":
            if args.sample_hz is not None:
                parser.error("--sample-hz is not used with Saleae timestamps")
            if args.channel is None:
                parser.error("--format saleae requires --channel")
            report = measure_saleae(args.trace, args.channel)
        else:
            if args.channel is not None:
                parser.error("--channel requires --format saleae")
            if args.sample_hz is None:
                parser.error("the following arguments are required: --sample-hz")
            report = measure(args.trace, args.sample_hz)
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(f"{args.trace}: {exc}")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
