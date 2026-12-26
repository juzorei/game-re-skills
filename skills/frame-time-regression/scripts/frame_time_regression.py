"""Compare two local CSV captures of frame durations in milliseconds."""

import argparse
import csv
import json
import math
import re
from pathlib import Path

# PresentMon 1.x used a lower-case 'ms' prefix. Require the chosen spelling
# in both files; display residence and Present() cadence are not substitutes.
METRICS = {
    "MsBetweenPresents": "presented",
    "msBetweenPresents": "presented",
    "MsBetweenDisplayChange": "displayed",
    "msBetweenDisplayChange": "displayed",
    "DisplayedTime": "displayed",
    "FrameTime": "cpu",
}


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


def stream_ids(pid: str, address: str) -> tuple[int, int]:
    """Compare numeric identifiers even when hex case or padding differs."""
    if not re.fullmatch(r"[0-9]{1,10}", pid) or int(pid) >= 2**32:
        raise ValueError("expected a decimal 32-bit PID")
    if re.fullmatch(r"0[xX][0-9a-fA-F]{1,16}", address):
        chain = int(address, 16)
    elif re.fullmatch(r"[0-9]{1,20}", address) and int(address) < 2**64:
        chain = int(address)
    else:
        raise ValueError("expected a decimal or 0x-prefixed 64-bit swapchain address")
    return int(pid), chain


def metric_sample(row: dict[str, str], metric: str) -> float | None:
    """Only display metrics can exclude an explicitly undisplayed frame."""
    dropped = row.get("Dropped")
    if dropped not in (None, "0", "1"):
        raise ValueError("Dropped must be 0 or 1")
    value = row[metric]
    if METRICS[metric] == "displayed":
        if dropped == "1":
            if value != "NA" and not re.fullmatch(r"0+(?:\.0+)?", value):
                raise ValueError(f"Dropped=1 conflicts with {metric}={value!r}")
            return None
        if dropped is None and metric == "DisplayedTime" and value == "NA":
            return None
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?", value):
        raise ValueError(f"expected a duration in {metric}, got {value!r}")
    return milliseconds(value, metric)


def read_presentmon(
    path: Path, application: str, stream: list[str], metric: str
) -> tuple[dict[str, object], list[float]]:
    """Validate stream keys before selecting one application's swap chain."""
    frames = []
    other = excluded = 0
    frame_type = None
    try:
        pid, chain = stream_ids(*stream)
        if not pid or not chain:
            raise ValueError("select a nonzero PID and swapchain address")
        if not path.is_file():
            raise ValueError("expected a local PresentMon CSV file")
        with path.open(encoding="utf-8-sig", newline="") as source:
            rows = csv.reader(source, strict=True)
            header = next(rows, [])
            required = ("Application", "ProcessID", "SwapChainAddress", metric)
            if (
                len({key.casefold() for key in header}) != len(header)
                or any(not key.strip() or not key.isprintable() for key in header)
                or not set(required).issubset(header)
            ):
                raise ValueError(
                    f"expected unique columns including {', '.join(required)}"
                )
            for fields in rows:
                if len(fields) != len(header):
                    raise ValueError(
                        f"line {rows.line_num}: expected {len(header)} fields"
                    )
                row = dict(zip(header, fields))
                try:
                    app = row["Application"]
                    if not app.strip() or not app.isprintable():
                        raise ValueError("invalid Application")
                    ids = stream_ids(row["ProcessID"], row["SwapChainAddress"])
                    if app != application or ids != (pid, chain):
                        other += 1
                        continue
                    if "FrameType" in row:
                        kind = row["FrameType"]
                        if (
                            not kind.strip()
                            or not kind.isprintable()
                            or frame_type not in (None, kind)
                        ):
                            raise ValueError(
                                "expected one nonempty FrameType per stream"
                            )
                        frame_type = kind
                    sample = metric_sample(row, metric)
                except ValueError as exc:
                    raise ValueError(f"line {rows.line_num}: {exc}") from exc
                if sample is None:
                    excluded += 1
                else:
                    frames.append(sample)
        if not frames:
            raise ValueError(
                f"no usable {metric} samples for {application}, PID {pid}, {chain:#x}"
            )
    except (OSError, ValueError, csv.Error) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    return {
        "process_id": pid,
        "swapchain": hex(chain),
        "frame_type": frame_type,
        "other_rows": other,
        "excluded_not_displayed": excluded,
    }, frames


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
    return {
        "scene": context[0],
        "profile": context[1],
        **compare_samples(before, after, budget, details),
    }


def compare_presentmon(args: argparse.Namespace, budget: float) -> dict[str, object]:
    """Use the same metric and executable, but independent run-local IDs."""
    if (
        not args.application.strip()
        or not args.application.isprintable()
        or args.application == "<unknown>"
    ):
        raise ValueError("--application requires a known process name")
    a, before = read_presentmon(
        args.baseline, args.application, args.baseline_stream, args.metric
    )
    b, after = read_presentmon(
        args.candidate, args.application, args.candidate_stream, args.metric
    )
    if a["frame_type"] != b["frame_type"]:
        raise ValueError(f"FrameType mismatch: {a['frame_type']} vs {b['frame_type']}")
    return {
        "presentmon": {
            "application": args.application,
            "metric": args.metric,
            "basis": METRICS[args.metric],
            "baseline": a,
            "candidate": b,
        },
        **compare_samples(before, after, budget, args.details),
    }


def compare_samples(
    before: list[float], after: list[float], budget: float, details: bool
) -> dict[str, object]:
    """Compute diagnostics and candidate-minus-baseline deltas for either format."""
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
        "budget_ms": budget,
        "baseline": a,
        "candidate": b,
        "delta": delta,
    }
    if details:
        report["details"] = timing
    return report


class SelectOnce(argparse.Action):
    """Do not silently replace a selection with a later flag."""

    def __call__(self, parser, namespace, values, option_string=None) -> None:
        if getattr(namespace, self.dest) is not None:
            parser.error(f"specify {option_string} only once")
        setattr(namespace, self.dest, values)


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
    parser.add_argument(
        "--format",
        choices=("normalized", "presentmon"),
        action=SelectOnce,
        help="default: normalized",
    )
    pm = parser.add_argument_group("required with --format presentmon only")
    pm.add_argument(
        "--metric",
        action=SelectOnce,
        choices=METRICS,
        help="exact millisecond column for both runs",
    )
    pm.add_argument(
        "--application", action=SelectOnce, help="exact Application name for both runs"
    )
    pm.add_argument(
        "--baseline-stream", action=SelectOnce, nargs=2, metavar=("PID", "SWAPCHAIN")
    )
    pm.add_argument(
        "--candidate-stream", action=SelectOnce, nargs=2, metavar=("PID", "SWAPCHAIN")
    )
    args = parser.parse_args()
    for option in ("metric", "application", "baseline_stream", "candidate_stream"):
        flag = "--" + option.replace("_", "-")
        if getattr(args, option) is None:
            if args.format == "presentmon":
                parser.error(f"--format presentmon requires {flag}")
        elif args.format != "presentmon":
            parser.error(f"{flag} requires --format presentmon")
    try:
        budget = milliseconds(args.budget_ms, "--budget-ms")
        if args.format == "presentmon":
            report = compare_presentmon(args, budget)
        else:
            report = compare(
                args.baseline, args.candidate, budget, details=args.details
            )
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
