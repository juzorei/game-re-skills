"""Compare two local CSV captures of frame durations in milliseconds."""

import argparse
import csv
import json
import math
from pathlib import Path


def milliseconds(text: str, field: str) -> float:
    """Reject missing, non-numeric, non-finite or non-positive durations."""
    try:
        value = float(text)
    except ValueError:
        raise ValueError(f"{field} must be numeric, got {text!r}") from None
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{field} must be finite and positive, got {text!r}")
    return value


def read_capture(path: Path) -> tuple[tuple[str, str], list[float]]:
    """Read exactly one scene and profile without discarding malformed samples."""
    context = None
    frames = []
    try:
        if not path.is_file():
            raise ValueError("expected a local CSV file")
        with path.open(encoding="utf-8-sig", newline="") as source:
            reader = csv.reader(source, strict=True)
            header = next(reader, [])
            required = ("scene", "profile", "frame_ms")
            if len(set(header)) != len(header) or not set(required).issubset(header):
                raise ValueError(
                    "expected unique CSV columns including scene, profile, frame_ms"
                )
            scene, profile, duration = (header.index(key) for key in required)
            for row in reader:
                line = f"line {reader.line_num}"
                if len(row) != len(header):
                    raise ValueError(f"{line}: expected {len(header)} fields")
                labels = row[scene].strip(), row[profile].strip()
                if not all(label and label.isprintable() for label in labels):
                    raise ValueError(f"{line}: missing or invalid scene/profile")
                if context is not None and labels != context:
                    raise ValueError(
                        f"{line}: scene/profile changed from {context} to {labels}"
                    )
                context = labels
                frames.append(milliseconds(row[duration], f"{line}: frame_ms"))
        if context is None:
            raise ValueError("no frame samples")
    except (OSError, ValueError, csv.Error) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    return context, frames


def summarize(frames: list[float], budget: float) -> dict[str, float]:
    """Use the midpoint median and one-based nearest ranks for the upper tail."""
    frames.sort()
    n = len(frames)
    low, high = frames[(n - 1) // 2], frames[n // 2]
    over = sum(value > budget for value in frames)
    return {
        "frames": n,
        "median_ms": low + (high - low) / 2,
        "p95_ms": frames[(95 * n - 1) // 100],
        "p99_ms": frames[(99 * n - 1) // 100],
        "over_budget": over,
        "over_budget_fraction": over / n,
    }


def frame_details(frames: list[float], budget: float) -> dict[str, object]:
    """Locate the first peak and consecutive misses in capture order."""
    peak = max(frames)
    runs = []
    start = 0
    while start < len(frames):
        if frames[start] <= budget:
            start += 1
            continue
        stop = start + 1
        while stop < len(frames) and frames[stop] > budget:
            stop += 1
        # The exclusive slice stop is also the inclusive one-based end frame.
        samples = frames[start:stop]
        runs.append(
            {
                "start_frame": start + 1,
                "end_frame": stop,
                "duration_ms": math.fsum(samples),
                "excess_ms": math.fsum(ms - budget for ms in samples),
            }
        )
        start = stop
    return {
        "max_ms": peak,
        "max_frame": frames.index(peak) + 1,
        "total_excess_ms": math.fsum(run["excess_ms"] for run in runs),
        "over_budget_runs": runs,
    }


def compare(
    baseline: Path, candidate: Path, budget: float, *, details: bool = False
) -> dict[str, object]:
    """Report candidate minus baseline only for matching capture contexts."""
    context, before = read_capture(baseline)
    other, after = read_capture(candidate)
    if context != other:
        raise ValueError(f"scene/profile mismatch: {context} vs {other}")
    # summarize sorts in place, so collect chronological evidence first.
    timing = {}
    if details:
        for name, frames in (("baseline", before), ("candidate", after)):
            try:
                timing[name] = frame_details(frames, budget)
            except OverflowError as exc:
                raise ValueError(f"{name}: frame duration or excess overflow") from exc
    a, b = summarize(before, budget), summarize(after, budget)
    delta = {key: b[key] - a[key] for key in ("median_ms", "p95_ms", "p99_ms")}
    delta["over_budget_pp"] = 100 * (
        b["over_budget_fraction"] - a["over_budget_fraction"]
    )
    report: dict[str, object] = {
        "scene": context[0],
        "profile": context[1],
        "budget_ms": budget,
        "baseline": a,
        "candidate": b,
        "delta": delta,
    }
    if details:
        report["details"] = timing
    return report


def main() -> None:
    """Print one JSON report, or reject invalid input with exit status 2."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument(
        "--budget-ms", default=str(1000 / 60), help="default: 1000/60 ms"
    )
    parser.add_argument(
        "--details",
        action="store_true",
        help="include peak frames, budget excess and consecutive over-budget runs",
    )
    args = parser.parse_args()
    try:
        budget = milliseconds(args.budget_ms, "--budget-ms")
        report = compare(args.baseline, args.candidate, budget, details=args.details)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
