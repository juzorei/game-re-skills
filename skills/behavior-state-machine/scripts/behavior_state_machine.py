"""Summarize observed one-tick transitions in a post-event offline CSV."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path

Edge = tuple[str, str, str]
COLUMNS = ("run", "tick", "state", "event")


def observations(path: Path) -> Iterator[tuple[int, str, int, str, str]]:
    """Yield the ending line number and fields in canonical column order."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        header = next(rows, [])
        if sorted(header) != sorted(COLUMNS):
            raise ValueError("expected exactly run,tick,state,event in any order")
        order = [header.index(name) for name in COLUMNS]
        for row in rows:
            line = rows.line_num
            if len(row) != len(COLUMNS):
                raise ValueError(f"line {line}: expected four columns")
            if any(not value.strip() or "\x00" in value for value in row):
                raise ValueError(f"line {line}: blank field or NUL byte")
            run, token, state, event = (row[i] for i in order)
            if not token.isascii() or not token.isdecimal():
                raise ValueError(f"line {line}: expected a nonnegative integer tick")
            yield line, run, int(token), state, event


def summarize(path: Path) -> dict[str, object]:
    previous: dict[str, tuple[int, str]] = {}
    counts: Counter[Edge] = Counter()
    first: dict[Edge, dict[str, str | int]] = {}
    states: set[str] = set()
    gaps = []
    total = 0
    for line, run, tick, state, event in observations(path):
        if run in previous:
            last_tick, source = previous[run]
            if tick <= last_tick:
                raise ValueError(f"line {line}: ticks must strictly increase per run")
            if tick == last_tick + 1:
                edge = (source, event, state)
                counts[edge] += 1
                first.setdefault(edge, {"run": run, "tick": tick})
            else:
                gaps.append({
                    "run": run, "first_missing": last_tick + 1, "last_missing": tick - 1,
                })
        previous[run] = tick, state
        states.add(state)
        total += 1
    if not total:
        raise ValueError("expected at least one observation")

    outcomes: dict[tuple[str, str], list[str]] = defaultdict(list)
    transitions = []
    for edge in sorted(counts):
        source, event, target = edge
        outcomes[source, event].append(target)
        transitions.append({
            "from": source, "event": event, "to": target,
            "count": counts[edge], "first": first[edge],
        })
    return {
        "observations": total,
        "runs": len(previous),
        "states": sorted(states),
        "gaps": gaps,
        "transitions": transitions,
        "contradictions": [
            {"from": source, "event": event, "targets": targets}
            for (source, event), targets in outcomes.items() if len(targets) > 1
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path, help="CSV with run,tick,state,event")
    args = parser.parse_args()
    try:
        report = summarize(args.trace)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(f"{args.trace}: {exc}")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
