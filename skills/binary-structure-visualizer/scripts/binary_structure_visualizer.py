"""Draw a passive ASCII map of supplied half-open ranges, gaps and overlaps."""

import argparse
import json
import re
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from string import ascii_uppercase

MAX_MANIFEST = 65536
BYTE_VIEW = 128


@dataclass(frozen=True)
class Region:
    """A named byte span with a generated, display-safe identifier."""

    key: str
    name: str
    start: int
    end: int


def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject ambiguous JSON fields rather than trusting the last value."""
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate JSON key")
    return data


def read_map(path: Path) -> tuple[int, list[Region]]:
    """Validate the map only; do not open a referenced data file or parse markup."""
    if not path.is_file():
        raise ValueError(f"{path}: expected a regular file")
    with path.open("rb") as stream:
        raw = stream.read(MAX_MANIFEST + 1)
    if len(raw) > MAX_MANIFEST:
        raise ValueError(f"manifest exceeds {MAX_MANIFEST} bytes")
    doc = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(doc, dict) or set(doc) != {"size", "ranges"}:
        raise ValueError("expected size and ranges")
    size, rows = doc["size"], doc["ranges"]
    if type(size) is not int or not 0 <= size <= 2**63 - 1:
        raise ValueError("size must be an integer from 0 to 2^63-1")
    if not isinstance(rows, list) or len(rows) > len(ascii_uppercase):
        raise ValueError("ranges must be a list of at most 26 items")
    names: set[str] = set()
    regions: list[Region] = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) != {"name", "start", "end"}:
            raise ValueError(f"ranges[{i}] requires name, start and end")
        name, start, end = row["name"], row["start"], row["end"]
        if not isinstance(name, str) or not re.fullmatch(
            r"[A-Za-z][A-Za-z0-9_-]{0,47}", name
        ):
            raise ValueError(f"ranges[{i}] needs a plain ASCII identifier")
        if name in names:
            raise ValueError(f"duplicate name at ranges[{i}]")
        if (
            type(start) is not int
            or type(end) is not int
            or not 0 <= start < end <= size
        ):
            raise ValueError(
                f"ranges[{i}] must satisfy 0 <= start < end <= size in integer bytes"
            )
        names.add(name)
        regions.append(Region(ascii_uppercase[i], name, start, end))
    return size, regions


def draw(size: int, regions: list[Region]) -> dict[str, object]:
    """Split only at endpoints, preserving owner changes inside overlap runs."""
    boundaries = {0, size}
    for region in regions:
        boundaries.update((region.start, region.end))
    spans: list[dict[str, object]] = []
    parts: list[str] = []
    gaps = overlaps = 0
    compact = size > BYTE_VIEW
    for start, end in pairwise(sorted(boundaries)):
        owners = [r.key for r in regions if r.start <= start < r.end]
        spans.append({"range": [start, end], "owners": owners})
        length = end - start
        if not owners:
            mark = "."
            gaps += length
        elif len(owners) > 1:
            mark = "!"
            overlaps += length
        else:
            mark = owners[0]
        parts.append(f"{mark}*{length}" if compact else mark * length)
    return {
        "size": size,
        "legend": {r.key: r.name for r in regions},
        "mode": "runs" if compact else "bytes",
        "diagram": (" " if compact else "").join(parts),
        "gap_bytes": gaps,
        "overlap_bytes": overlaps,
        "spans": spans,
    }


def main() -> None:
    """Emit one JSON map, or a diagnostic without a partial drawing."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("map", type=Path)
    args = parser.parse_args()
    try:
        size, regions = read_map(args.map)
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(draw(size, regions), indent=2))


if __name__ == "__main__":
    main()
