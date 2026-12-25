"""Compare live object cohorts at matched post-warm-up Unity checkpoints."""

import argparse
import csv
import json
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

HEADER = (
    "context",
    "session",
    "series",
    "cycle",
    "checkpoint",
    "cohort",
    "live_count",
    "live_bytes",
)
SERIES = ("control", "exercise")


@dataclass(frozen=True)
class Reading:
    """One population and its non-overlapping byte measurement."""

    count: int
    size: int


Samples = dict[str, dict[int, dict[str, Reading]]]


def number(text: str, field: str, line: int) -> int:
    """Parse an unsigned decimal within the normalized signed 64-bit range."""
    if (
        not (text.isascii() and text.isdecimal() and len(text) <= 19)
        or int(text) >= 2**63
    ):
        raise ValueError(f"line {line}: expected {field} in 0..2^63-1 (decimal)")
    return int(text)


def paired_cycles(samples: Samples) -> list[int]:
    """Reject missing observations rather than manufacturing zero populations."""
    control, exercise = samples["control"], samples["exercise"]
    if not control or not exercise:
        raise ValueError("expected both control and exercise series")
    cycles = sorted(control)
    if control.keys() != exercise.keys():
        raise ValueError("cycle sets differ between control and exercise")
    if len(cycles) < 3 or any(index != cycle for index, cycle in enumerate(cycles)):
        raise ValueError("expected consecutive cycles from 0 through at least 2")
    cohorts = control[0].keys()
    for series, observations in samples.items():
        for cycle, readings in observations.items():
            if readings.keys() != cohorts:
                raise ValueError(
                    f"{series} cycle {cycle}: cohort set differs from control cycle 0"
                )
    return cycles


def summarize(values: list[int]) -> dict[str, int | list[int]]:
    """Preserve the shape of the series as well as the endpoint difference."""
    return {
        "values": values,
        "step_deltas": [later - earlier for earlier, later in pairwise(values)],
        "net_delta": values[-1] - values[0],
    }


def compare(control: list[int], exercise: list[int]) -> dict[str, object]:
    """Subtract the control change, not its absolute final level."""
    return {
        "control": summarize(control),
        "exercise": summarize(exercise),
        "net_over_control": (exercise[-1] - exercise[0]) - (control[-1] - control[0]),
    }


def analyze(path: Path) -> dict[str, object]:
    """Read one complete unity-retention/v1 CSV and compare matched cohorts."""
    if not path.is_file():
        raise ValueError("expected a local CSV file")
    labels = None
    sessions: dict[str, str] = {}
    samples: Samples = {series: {} for series in SERIES}
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        if tuple(next(reader, [])) != HEADER:
            raise ValueError(f"expected header {','.join(HEADER)}")
        for row in reader:
            line = reader.line_num
            if len(row) != len(HEADER):
                raise ValueError(f"line {line}: expected {len(HEADER)} fields")
            for field, value in zip(HEADER, row):
                if not value or not value.isprintable() or value != value.strip():
                    raise ValueError(f"line {line}: blank or invalid {field}")
            context, session, series, index, checkpoint, cohort, count, size = row
            if labels is None:
                labels = context, checkpoint
            if labels != (context, checkpoint):
                raise ValueError(f"line {line}: context or checkpoint changed")
            if series not in SERIES:
                raise ValueError(f"line {line}: series must be control or exercise")
            if sessions.setdefault(series, session) != session:
                raise ValueError(f"line {line}: session changed within {series}")
            cycle = number(index, "cycle", line)
            reading = Reading(
                number(count, "live_count", line), number(size, "live_bytes", line)
            )
            if reading.count == 0 and reading.size:
                raise ValueError(
                    f"line {line}: nonzero live_bytes without live objects"
                )
            readings = samples[series].setdefault(cycle, {})
            if cohort in readings:
                raise ValueError(f"line {line}: duplicate series/cycle/cohort")
            readings[cohort] = reading
    if labels is None:
        raise ValueError("expected data rows")
    cycles = paired_cycles(samples)
    if sessions["control"] == sessions["exercise"]:
        raise ValueError("control and exercise need distinct sessions")
    cohorts = {}
    for cohort in sorted(samples["control"][0]):
        control = [samples["control"][i][cohort] for i in cycles]
        exercise = [samples["exercise"][i][cohort] for i in cycles]
        cohorts[cohort] = {
            "live_count": compare(
                [r.count for r in control], [r.count for r in exercise]
            ),
            "live_bytes": compare(
                [r.size for r in control], [r.size for r in exercise]
            ),
        }
    return {
        "format": "unity-retention/v1",
        "context": labels[0],
        "checkpoint": labels[1],
        "sessions": sessions,
        "cycles": cycles,
        "cohorts": cohorts,
    }


def main() -> None:
    """Print one JSON document or report an input error with status 2."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("csv", type=Path, help="local unity-retention/v1 CSV")
    args = parser.parse_args()
    try:
        result = analyze(args.csv)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(f"{args.csv}: {exc}")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
