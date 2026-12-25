"""Test integer byte orders against known samples and disjoint controls."""

import argparse
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

ORDERS = ("little", "big")


@dataclass(frozen=True)
class Probe:
    """A known integer at a fixed absolute byte offset."""

    offset: int
    kind: str
    expected: int

    @property
    def width(self) -> int:
        """Return the declared integer width in bytes."""
        return int(self.kind[1:]) // 8

    @property
    def signed(self) -> bool:
        """Interpret signed values using two's complement."""
        return self.kind.startswith("i")


def parse_probe(spec: str) -> Probe:
    """Validate the field contract independently of the bytes being read."""
    try:
        offset, kind, value = spec.split(":")
        probe = Probe(int(offset, 0), kind, int(value, 0))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected OFFSET:TYPE:VALUE") from exc
    if probe.offset < 0 or not re.fullmatch(r"[iu](8|16|32|64)", kind):
        raise argparse.ArgumentTypeError(
            "use a nonnegative offset and an i/u8, 16, 32 or 64 type"
        )
    try:
        probe.expected.to_bytes(probe.width, "big", signed=probe.signed)
    except OverflowError as exc:
        raise argparse.ArgumentTypeError(f"known value outside {kind} range") from exc
    return probe


def analyze(
    path: Path, samples: list[Probe], controls: list[Probe]
) -> dict[str, object]:
    """Intersect the supported orders without treating a tie as a positive vote."""
    if not path.is_file():
        raise ValueError(f"{path}: expected a regular file")
    evidence: list[dict[str, object]] = []
    supported = {"sample": list(ORDERS), "control": list(ORDERS)}
    occupied: set[int] = set()
    with path.open("rb") as stream:
        size = os.fstat(stream.fileno()).st_size
        for role, probes in (("sample", samples), ("control", controls)):
            for probe in probes:
                end = probe.offset + probe.width
                if end > size:
                    raise ValueError(f"{role} at {probe.offset} extends past EOF")
                span = range(probe.offset, end)
                if not occupied.isdisjoint(span):
                    raise ValueError(f"overlapping probes at offset {probe.offset}")
                occupied.update(span)
                stream.seek(probe.offset)
                data = stream.read(probe.width)
                if len(data) != probe.width:
                    raise ValueError(f"short read at {probe.offset}")
                values = {
                    "little": int.from_bytes(data, "little", signed=probe.signed),
                    "big": int.from_bytes(data, "big", signed=probe.signed),
                }
                matches = [k for k in ORDERS if values[k] == probe.expected]
                supported[role] = [k for k in supported[role] if k in matches]
                evidence.append(
                    {
                        "role": role,
                        "offset": probe.offset,
                        "type": probe.kind,
                        "expected": probe.expected,
                        "bytes_hex": data.hex(),
                        **values,
                        "matches": matches,
                    }
                )
    common = [k for k in supported["sample"] if k in supported["control"]]
    if not common:
        result = "inconsistent"
    elif len(common) == 1:
        result = common[0]
    else:
        result = "ambiguous"
    return {
        "sample_orders": supported["sample"],
        "control_orders": supported["control"] if controls else None,
        "result": result,
        "probes": evidence,
    }


def main() -> None:
    """Print all observed comparisons or reject invalid probes with exit 2."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("file", type=Path)
    parser.add_argument(
        "--sample",
        type=parse_probe,
        action="append",
        required=True,
        metavar="OFFSET:TYPE:VALUE",
    )
    parser.add_argument(
        "--control",
        type=parse_probe,
        action="append",
        default=[],
        metavar="OFFSET:TYPE:VALUE",
    )
    args = parser.parse_args()
    try:
        report = analyze(args.file, args.sample, args.control)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
