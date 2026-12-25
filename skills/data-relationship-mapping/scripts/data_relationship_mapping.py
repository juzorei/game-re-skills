"""Test a proposed many-to-one link between two columns in local CSV exports."""

import argparse
import csv
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Column:
    """Retain key multiplicities rather than entire CSV rows."""

    name: str
    counts: Counter[str]
    blanks: int

    def summary(self) -> dict[str, str | int]:
        """Separate repeated key values from the rows beyond their first uses."""
        nonblank = self.counts.total()
        return {
            "column": self.name,
            "rows": nonblank + self.blanks,
            "blank_rows": self.blanks,
            "distinct_keys": len(self.counts),
            "repeated_keys": sum(n > 1 for n in self.counts.values()),
            "extra_rows": nonblank - len(self.counts),
        }


def load(path: Path, name: str) -> Column:
    """Validate the entire export and count exact, nonblank key strings."""
    counts: Counter[str] = Counter()
    blanks = 0
    try:
        if not path.is_file():
            raise ValueError("expected a regular CSV file")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = csv.reader(stream, strict=True)
            header = next(rows, [])
            if not header or any(not h.strip() or "\0" in h for h in header):
                raise ValueError("expected nonblank column names without NUL")
            if len(header) != len(set(header)):
                raise ValueError("duplicate column names")
            if name not in header:
                raise ValueError(f"missing column {name!r}")
            index = header.index(name)
            for row in rows:
                if len(row) != len(header):
                    raise ValueError(
                        f"line {rows.line_num}: expected {len(header)} columns"
                    )
                if any("\0" in cell for cell in row):
                    raise ValueError(f"line {rows.line_num}: unexpected NUL")
                key = row[index]
                if key.strip():
                    counts[key] += 1
                else:
                    blanks += 1
    except (OSError, ValueError, csv.Error) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    return Column(name, counts, blanks)


def compare(child: Column, parent: Column) -> dict[str, object]:
    """Count each child row once, even if a join would multiply it."""
    unique = ambiguous = orphan_rows = orphan_keys = 0
    for key, rows in child.counts.items():
        matches = parent.counts[key]
        if matches == 0:
            orphan_keys += 1
            orphan_rows += rows
        elif matches == 1:
            unique += rows
        else:
            ambiguous += rows

    parent_summary = parent.summary()
    if not child.counts or not parent.counts:
        verdict = "inconclusive"
    elif parent_summary["repeated_keys"] or orphan_rows:
        verdict = "contradicted"
    elif child.blanks or parent.blanks:
        verdict = "inconclusive"
    else:
        verdict = "consistent"
    return {
        "child": child.summary(),
        "parent": parent_summary,
        "unique_match_rows": unique,
        "ambiguous_rows": ambiguous,
        "orphan_rows": orphan_rows,
        "orphan_keys": orphan_keys,
        "unreferenced_parent_keys": sum(
            key not in child.counts for key in parent.counts
        ),
        "verdict": verdict,
    }


def main() -> None:
    """Print aggregate evidence or fail before printing any part of the report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("child", type=Path)
    parser.add_argument("child_column", help="column holding the proposed reference")
    parser.add_argument("parent", type=Path)
    parser.add_argument("parent_column", help="proposed unique identifier")
    args = parser.parse_args()
    try:
        child = load(args.child, args.child_column)
        parent = load(args.parent, args.parent_column)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(compare(child, parent), indent=2))


if __name__ == "__main__":
    main()
