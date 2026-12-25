"""Check a proposed interleaved float32 position layout and an indexed triangle list."""

import argparse
import json
import math
from collections.abc import Iterable
from pathlib import Path
from struct import Struct

POSITION = Struct("<fff")
INDICES = {"u16": Struct("<H"), "u32": Struct("<I")}
MAX_BYTES = 32 * 1024 * 1024


def load(path: Path, as_hex: bool) -> bytes:
    """Bound each exported stream before converting optional ASCII hex pairs."""
    if not path.is_file():
        raise ValueError(f"{path}: expected a regular file")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"{path}: input exceeds 32 MiB")
    if not as_hex:
        return data
    try:
        return bytes.fromhex(data.decode("ascii"))
    except ValueError as exc:
        raise ValueError(f"{path}: invalid ASCII hex pairs") from exc


def bounds(
    vertices: bytes, ids: Iterable[int], stride: int, offset: int
) -> list[list[float]]:
    """Read finite position triples for a nonempty set of checked vertex IDs."""
    lower = [math.inf] * 3
    upper = [-math.inf] * 3
    for index in ids:
        position = POSITION.unpack_from(vertices, index * stride + offset)
        for axis, value in enumerate(position):
            if not math.isfinite(value):
                raise ValueError(f"vertex {index}: non-finite position")
            lower[axis] = min(lower[axis], value)
            upper[axis] = max(upper[axis], value)
    return [lower, upper]


def inspect(
    vertices: bytes, indices: bytes, stride: int, offset: int, index: Struct
) -> dict[str, object]:
    """Check both buffers before calculating full and referenced local extents."""
    if offset < 0 or offset + POSITION.size > stride:
        raise ValueError("require offset >= 0 and offset + 12 <= stride")
    if not vertices or len(vertices) % stride:
        raise ValueError("vertex buffer must contain complete, nonempty stride records")
    vertex_count = len(vertices) // stride
    if not indices or len(indices) % index.size:
        raise ValueError("index buffer must contain complete, nonempty elements")
    index_count = len(indices) // index.size
    if index_count % 3:
        raise ValueError("expected a triangle list with a multiple of three indices")

    # One byte per vertex instead of materializing a potentially much larger join.
    referenced = bytearray(vertex_count)
    for number, (vertex,) in enumerate(index.iter_unpack(indices)):
        if vertex >= vertex_count:
            raise ValueError(
                f"index {number} references vertex {vertex}, outside [0, {vertex_count})"
            )
        referenced[vertex] = 1
    drawn = (i for i, used in enumerate(referenced) if used)
    return {
        "vertex_count": vertex_count,
        "index_count": index_count,
        "triangle_count": index_count // 3,
        "index_min": referenced.index(1),
        "index_max": referenced.rindex(1),
        "referenced_vertices": referenced.count(1),
        "last_position_end": (vertex_count - 1) * stride + offset + POSITION.size,
        "bounds_all": bounds(vertices, range(vertex_count), stride, offset),
        "bounds_indexed": bounds(vertices, drawn, stride, offset),
    }


def main() -> None:
    """Print one validated layout report, or a diagnostic and exit status 2."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vertices", type=Path)
    parser.add_argument("indices", type=Path)
    parser.add_argument(
        "--stride", required=True, type=int, help="bytes per complete vertex record"
    )
    parser.add_argument(
        "--offset", required=True, type=int, help="position byte offset within a record"
    )
    parser.add_argument("--index-type", required=True, choices=INDICES)
    parser.add_argument(
        "--hex", action="store_true", help="both files are ASCII hex pairs"
    )
    args = parser.parse_args()
    try:
        report = inspect(
            load(args.vertices, args.hex),
            load(args.indices, args.hex),
            args.stride,
            args.offset,
            INDICES[args.index_type],
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
