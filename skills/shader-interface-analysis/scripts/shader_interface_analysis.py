"""Compare reflected vertex outputs and fragment inputs in a strict Vulkan subset."""

import argparse
import csv
import json
from pathlib import Path

HEADER = ["stage", "location", "component", "scalar", "lanes", "name"]
Slot = tuple[int, int]
Interface = dict[Slot, str]


def load(path: Path) -> tuple[Interface, Interface]:
    """Collect typed declarations and reject overlapping component footprints."""
    interfaces: dict[str, Interface] = {"vert_out": {}, "frag_in": {}}
    occupied: set[tuple[str, int, int]] = set()
    if not path.is_file():
        raise ValueError("expected a regular reflection CSV file")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        if next(rows, []) != HEADER:
            raise ValueError(f"expected header {','.join(HEADER)}")
        for row in rows:
            line = rows.line_num
            if len(row) != len(HEADER) or any("\0" in value for value in row):
                raise ValueError(f"line {line}: malformed reflection record")
            stage, loc, comp, scalar, width, _name = row
            if stage not in interfaces or scalar not in {"i32", "u32", "f32"}:
                raise ValueError(f"line {line}: unsupported stage or scalar type")
            if not all(v.isascii() and v.isdecimal() for v in (loc, comp, width)):
                raise ValueError(f"line {line}: expected nonnegative decimal integers")
            location, component, lanes = int(loc), int(comp), int(width)
            if location >= 2**32 or lanes < 1 or component + lanes > 4:
                raise ValueError(f"line {line}: invalid location or component range")
            for lane in range(component, component + lanes):
                cell = (stage, location, lane)
                if cell in occupied:
                    raise ValueError(
                        f"line {line}: overlapping {stage} at {location}.{lane}"
                    )
                occupied.add(cell)
            interfaces[stage][location, component] = f"{scalar}x{lanes}"
    if not all(interfaces.values()):
        raise ValueError("both vert_out and frag_in declarations are required")
    return interfaces["vert_out"], interfaces["frag_in"]


def compare(vertex: Interface, fragment: Interface) -> dict[str, object]:
    """Match by starting location and component, not names or declaration order."""
    slots = []
    compatible = True
    for key in sorted(vertex.keys() | fragment.keys()):
        output, input_type = vertex.get(key), fragment.get(key)
        if input_type is None:
            status = "unused_output"
        elif output is None:
            status = "missing_output"
            compatible = False
        elif output != input_type:
            status = "type_mismatch"
            compatible = False
        else:
            status = "match"
        slots.append(
            {
                "location": key[0],
                "component": key[1],
                "vertex": output,
                "fragment": input_type,
                "status": status,
            }
        )
    return {"compatible": compatible, "slots": slots}


def main() -> None:
    """Return JSON even for mismatches; reserve exit 2 for unusable input."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "reflection", type=Path, help="normalized reflection CSV for two stages"
    )
    args = parser.parse_args()
    try:
        vertex, fragment = load(args.reflection)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(f"{args.reflection}: {exc}")
    print(json.dumps(compare(vertex, fragment), indent=2))


if __name__ == "__main__":
    main()
