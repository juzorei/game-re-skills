"""Relate a normalized pixel history to exported event state from one's own app."""

import argparse
import csv
import json
import re
from pathlib import Path

TARGET = ("capture", "target", "mip", "slice")
PIXEL = (*TARGET, "sample", "x", "y")
STATE = ("depth_compare", "blend", "write_mask")
HISTORY = (*PIXEL, "event", "pre", "post", "status")
PIPELINE = (*TARGET, "event", *STATE)


def read_rows(path: Path, columns: tuple[str, ...]) -> list[dict[str, str]]:
    """Validate a fixed transcription template before joining records."""
    if not path.is_file():
        raise ValueError("expected a regular CSV file")
    result = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        if next(rows, []) != list(columns):
            raise ValueError(f"expected header {','.join(columns)}")
        for row in rows:
            if len(row) != len(columns) or any(not v.strip() or "\0" in v for v in row):
                raise ValueError(f"line {rows.line_num}: incomplete or malformed row")
            result.append(dict(zip(columns, row, strict=True)))
    return result


def integer(value: str) -> int:
    """Parse unsigned decimal event IDs, coordinates and subresource indices."""
    if not value.isascii() or not value.isdecimal():
        raise ValueError("expected a nonnegative decimal integer")
    return int(value)


def identity(row: dict[str, str], columns: tuple[str, ...]) -> dict[str, str | int]:
    """Match exact frame and resource labels, but compare coordinates numerically."""
    return {
        k: row[k] if k in ("capture", "target") else integer(row[k]) for k in columns
    }


def pipeline_states(
    path: Path, target: dict[str, str | int]
) -> dict[int, dict[str, str]]:
    """Reject ambiguous or cross-frame state instead of taking the nearest event."""
    states: dict[int, dict[str, str]] = {}
    for row in read_rows(path, PIPELINE):
        event = integer(row["event"])
        if identity(row, TARGET) != target:
            raise ValueError(f"event {event}: different capture or subresource")
        if event in states:
            raise ValueError(f"event {event}: duplicate pipeline state")
        states[event] = {key: row[key] for key in STATE}
    return states


def analyze(history: Path, pipeline: Path) -> dict[str, object]:
    """Find observed RGBA changes without equating a passed test with a write."""
    source = history
    try:
        rows = read_rows(history, HISTORY)
        if not rows:
            raise ValueError("expected at least one pixel observation")
        pixel = identity(rows[0], PIXEL)
        source = pipeline
        states = pipeline_states(pipeline, identity(rows[0], TARGET))
        source = history
        events = []
        previous_event = -1
        previous_post = None
        last_change = None
        for row in rows:
            event = integer(row["event"])
            if identity(row, PIXEL) != pixel or event <= previous_event:
                raise ValueError(
                    f"event {event}: require one pixel and strictly increasing EIDs"
                )
            pre, post = row["pre"].lower(), row["post"].lower()
            if not all(re.fullmatch(r"[0-9a-f]{8}", color) for color in (pre, post)):
                raise ValueError(f"event {event}: expected eight RGBA8 hex digits")
            status = row["status"]
            if status not in {"passed", "failed", "unknown"}:
                raise ValueError(f"event {event}: unsupported test status")
            if pre != post:
                if status == "failed":
                    raise ValueError(
                        f"event {event}: failed tests contradict a color change"
                    )
                last_change = event
            events.append(
                {
                    "event": event,
                    "status": status,
                    "changed": pre != post,
                    "gap_before": previous_post is not None and previous_post != pre,
                    "state": states.get(event),
                }
            )
            previous_event, previous_post = event, post
    except (OSError, ValueError, csv.Error) as exc:
        raise ValueError(f"{source}: {exc}") from exc
    return {"pixel": pixel, "last_change_event": last_change, "events": events}


def main() -> None:
    """Emit a JSON observation timeline or exit 2 without a partial report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "history", type=Path, help="normalized per-event pixel history CSV"
    )
    parser.add_argument("pipeline", type=Path, help="normalized pipeline state CSV")
    args = parser.parse_args()
    try:
        report = analyze(args.history, args.pipeline)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
