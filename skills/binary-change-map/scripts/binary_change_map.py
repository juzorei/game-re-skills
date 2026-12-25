"""Map same-offset changes between local files, optionally against an idle control."""

import argparse
import json
import os
from contextlib import ExitStack
from pathlib import Path
from typing import BinaryIO

BLOCK_SIZE = 65536
MAX_RANGES = 100_000
Ranges = list[list[int]]


def mark(ranges: Ranges, offset: int) -> None:
    """Append an offset in ascending order, joining runs across read boundaries."""
    if ranges and ranges[-1][1] == offset:
        ranges[-1][1] += 1
    elif len(ranges) >= MAX_RANGES:
        raise ValueError(
            f"more than {MAX_RANGES} ranges in one list; use smaller copies"
        )
    else:
        ranges.append([offset, offset + 1])


def tail(before: int, other: int | None, label: str) -> dict[str, object] | None:
    """Describe only the unpaired suffix, not an inferred insertion or deletion."""
    if other is None or other == before:
        return None
    return {
        "only_in": "before" if before > other else label,
        "range": [min(before, other), max(before, other)],
    }


def block(source: BinaryIO, size: int, start: int, count: int) -> bytes:
    """Read the next overlapping block without padding a shorter input."""
    expected = min(count, max(0, size - start))
    data = source.read(expected)
    if len(data) != expected:
        raise ValueError(f"{source.name}: input shortened during comparison")
    return data


def compare(
    before: BinaryIO, after: BinaryIO, control: BinaryIO | None
) -> dict[str, object]:
    """Keep raw positional runs and partition them by baseline/control evidence."""
    old_size = os.fstat(before.fileno()).st_size
    new_size = os.fstat(after.fileno()).st_size
    idle_size = os.fstat(control.fileno()).st_size if control is not None else None
    changed: Ranges = []
    background: Ranges = []
    candidates: Ranges = []
    ambiguous: Ranges = []
    uncontrolled: Ranges = []

    # Both comparisons start at the baseline, even if the action file ends first.
    limit = min(old_size, max(new_size, idle_size or 0))
    for start in range(0, limit, BLOCK_SIZE):
        count = min(BLOCK_SIZE, limit - start)
        old = block(before, old_size, start, count)
        new = block(after, new_size, start, count)
        idle = b""
        if control is not None and idle_size is not None:
            idle = block(control, idle_size, start, count)
            if old != idle:
                for i, value in enumerate(idle):
                    if old[i] != value:
                        mark(background, start + i)
        if old == new:
            continue
        for i, value in enumerate(new):
            if old[i] == value:
                continue
            mark(changed, start + i)
            if control is None:
                continue
            if i >= len(idle):
                mark(uncontrolled, start + i)
            elif old[i] != idle[i]:
                mark(ambiguous, start + i)
            else:
                mark(candidates, start + i)

    return {
        "comparison": "same_offset",
        "before_size": old_size,
        "after_size": new_size,
        "control_size": idle_size,
        "changed": changed,
        "tail": tail(old_size, new_size, "after"),
        "control_changes": background,
        "control_tail": tail(old_size, idle_size, "control"),
        "candidates": changed if control is None else candidates,
        "ambiguous": ambiguous,
        "uncontrolled": uncontrolled,
    }


def open_input(stack: ExitStack, path: Path) -> BinaryIO:
    """Keep each regular file open for a single sequential comparison."""
    if not path.is_file():
        raise ValueError(f"{path}: expected a regular file")
    return stack.enter_context(path.open("rb"))


def main() -> None:
    """Print a complete JSON map or report an input problem on stderr."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--control", type=Path, help="no-action copy from the baseline")
    args = parser.parse_args()
    try:
        with ExitStack() as stack:
            before = open_input(stack, args.before)
            after = open_input(stack, args.after)
            control = open_input(stack, args.control) if args.control else None
            report = compare(before, after, control)
        print(json.dumps(report))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
