"""Check timing and output grouping in one decoded glTF 2.0 animation channel."""

import argparse
import base64
import json
import math
from decimal import Decimal, InvalidOperation
from pathlib import Path
from struct import Struct

F32 = Struct("<f")
WIDTHS = {"translation": 3, "scale": 3, "rotation": 4, "weights": 1}


def distinct_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject duplicate JSON keys instead of changing the channel silently."""
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def finite(value: object, label: str) -> float:
    """Read a finite numeric component, not a boolean or numeric string."""
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise TypeError(f"{label}: expected a number")
    try:
        number = float(value)
        if math.isfinite(number) and math.isfinite(F32.unpack(F32.pack(number))[0]):
            return number
    except OverflowError:
        pass
    raise ValueError(f"{label}: expected a finite float32 value")


def timeline(values: object) -> list[float]:
    """Check ordering at accessor precision, not just JSON decimal precision."""
    if not isinstance(values, list) or not values:
        raise ValueError("expected a nonempty array of decoded key times")
    times: list[float] = []
    for i, value in enumerate(values):
        number = finite(value, f"time {i}")
        time = F32.unpack(F32.pack(number))[0]
        # Check the source sign: conversion can round tiny negative times to -0.0.
        if value < 0 or (times and time <= times[-1]):
            raise ValueError(
                f"time {i}: require nonnegative, strictly increasing float32 seconds"
            )
        times.append(time)
    return times


def validate(channel: object) -> dict[str, object]:
    """Validate element count, widths and value ranges within the decoded stream."""
    if not isinstance(channel, dict):
        raise TypeError("expected one decoded channel object")
    path = channel.get("path")
    mode = channel.get("interpolation", "LINEAR")
    if not isinstance(path, str) or path not in WIDTHS:
        raise ValueError("expected translation, rotation, scale or weights path")
    if mode not in ("LINEAR", "STEP", "CUBICSPLINE"):
        raise ValueError("expected LINEAR, STEP or CUBICSPLINE interpolation")
    allowed = {"path", "interpolation", "times", "outputs"}
    group_size = 1
    if path == "weights":
        allowed.add("morph_target_count")
        targets = channel.get("morph_target_count")
        if type(targets) is not int or targets <= 0:
            raise ValueError("weights require a positive integer morph_target_count")
        group_size = targets
    if channel.keys() - allowed:
        raise ValueError("unexpected field for this decoded channel")

    times = timeline(channel.get("times"))
    cubic = mode == "CUBICSPLINE"
    if cubic and len(times) < 2:
        raise ValueError("CUBICSPLINE requires at least two keys")
    per_key = group_size * (3 if cubic else 1)
    expected = len(times) * per_key
    outputs = channel.get("outputs")
    if not isinstance(outputs, list):
        raise TypeError("expected an outputs array")
    if len(outputs) != expected:
        raise ValueError(f"expected {expected} output elements, got {len(outputs)}")
    width = WIDTHS[path]
    for i, element in enumerate(outputs):
        if width == 1:
            finite(element, f"output {i}")
        else:
            if not isinstance(element, list) or len(element) != width:
                raise ValueError(f"output {i}: expected VEC{width}")
            for component in element:
                finite(component, f"output {i}")

    first = group_size if cubic else 0
    last = first + (len(times) - 1) * per_key
    return {
        "path": path,
        "interpolation": mode,
        "keys": len(times),
        "time_range": [times[0], times[-1]],
        "output_type": "SCALAR" if width == 1 else f"VEC{width}",
        "output_count": len(outputs),
        "elements_per_key": per_key,
        "first_value_range": [first, first + group_size],
        "last_value_range": [last, last + group_size],
    }


def core_object(value: object, label: str) -> dict:
    if not isinstance(value, dict) or "extensions" in value:
        raise ValueError(f"expected a core glTF object for {label}")
    return value


def array(owner: dict, key: str) -> list:
    values = owner.get(key)
    if not isinstance(values, list) or not values:
        raise ValueError(f"expected nonempty {key} array")
    return values


def at(owner: dict, key: str, index: object) -> dict:
    values = array(owner, key)
    if type(index) is not int or not 0 <= index < len(values):
        raise ValueError(f"invalid index into {key}")
    return core_object(values[index], f"{key}[{index}]")


def integer(value: object, label: str, minimum: int = 0) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(f"expected integer {label} >= {minimum}")
    return value


def invalid_number(token: str) -> None:
    raise ValueError(f"non-JSON number: {token}")


def glb_chunks(raw: bytes) -> tuple[bytes, memoryview]:
    """Accept exactly one JSON chunk followed by one BIN chunk, both aligned."""
    header = Struct("<4sII")
    chunk = Struct("<I4s")
    if len(raw) < header.size or header.unpack_from(raw) != (b"glTF", 2, len(raw)):
        raise ValueError("invalid GLB header, version or total length")
    offset = header.size
    chunks = []
    for kind in (b"JSON", b"BIN\0"):
        if offset + chunk.size > len(raw):
            raise ValueError("missing GLB chunk header")
        length, tag = chunk.unpack_from(raw, offset)
        offset += chunk.size
        if tag != kind or not length or length % 4 or offset + length > len(raw):
            raise ValueError("invalid GLB chunk type, alignment or length")
        chunks.append(memoryview(raw)[offset:offset + length])
        offset += length
    if offset != len(raw):
        raise ValueError("unexpected extra GLB data")
    return bytes(chunks[0]), chunks[1]


def read_asset(raw: bytes) -> tuple[dict, list[memoryview]]:
    """No path or URI resolver: the selected file must supply every buffer."""
    binary = None
    if raw.startswith(b"glTF"):
        raw, binary = glb_chunks(raw)
    metadata = raw.decode("utf-8" if binary is not None else "utf-8-sig")
    doc = core_object(json.loads(metadata, object_pairs_hook=distinct_object,
                                 parse_float=Decimal, parse_constant=invalid_number), "root")
    asset = core_object(doc.get("asset"), "asset")
    if asset.get("version") != "2.0" or asset.get("minVersion", "2.0") != "2.0":
        raise ValueError("expected glTF 2.0")
    if "extensionsUsed" in doc or "extensionsRequired" in doc:
        raise ValueError("glTF extensions are not supported")
    buffers = array(doc, "buffers")
    if binary is not None:
        buffer = at(doc, "buffers", 0)
        size = integer(buffer.get("byteLength"), "buffer.byteLength", 1)
        if (len(buffers) != 1 or "uri" in buffer or len(binary) != size + (-size % 4)
                or any(binary[size:])):
            raise ValueError("GLB needs one URI-less buffer and 0..3 zero padding bytes")
        return doc, [binary[:size]]
    return doc, [embedded_buffer(core_object(item, "buffer")) for item in buffers]


def embedded_buffer(buffer: dict) -> memoryview:
    size = integer(buffer.get("byteLength"), "buffer.byteLength", 1)
    uri = buffer.get("uri")
    if not isinstance(uri, str):
        raise ValueError("expected an embedded buffer data URI")
    prefix, separator, encoded = uri.partition(",")
    if not separator or prefix not in ("data:application/octet-stream;base64",
                                       "data:application/gltf-buffer;base64"):
        raise ValueError("only embedded base64 glTF buffers are supported")
    data = base64.b64decode(encoded, validate=True)
    if len(data) != size:
        raise ValueError("data URI length disagrees with buffer.byteLength")
    return memoryview(data)


def accessor_values(doc: dict, buffers: list[memoryview], index: object, width: int, *, times: bool) -> list:
    """Decode tightly packed, non-sparse FLOAT elements within both declared bounds."""
    accessor = at(doc, "accessors", index)
    expected = "SCALAR" if width == 1 else f"VEC{width}"
    if (integer(accessor.get("componentType"), "componentType") != 5126
            or accessor.get("type") != expected or accessor.get("normalized", False) is not False
            or "sparse" in accessor):
        raise ValueError(f"expected dense, unnormalized FLOAT {expected} accessor")
    view = at(doc, "bufferViews", accessor.get("bufferView"))
    buffer_index = integer(view.get("buffer"), "bufferView.buffer")
    if buffer_index >= len(buffers):
        raise ValueError("bufferView references a missing buffer")
    data = buffers[buffer_index]
    if "byteStride" in view or "target" in view:
        raise ValueError("animation bufferViews must omit byteStride and target")
    start = integer(view.get("byteOffset", 0), "bufferView.byteOffset")
    length = integer(view.get("byteLength"), "bufferView.byteLength", 1)
    offset = integer(accessor.get("byteOffset", 0), "accessor.byteOffset")
    count = integer(accessor.get("count"), "accessor.count", 1)
    element = Struct(f"<{width}f")
    end = offset + count * element.size
    if start % 4 or offset % 4 or start + length > len(data) or end > length:
        raise ValueError("unaligned or out-of-bounds animation accessor or bufferView")
    elements = element.iter_unpack(data[start + offset:start + end])
    values = [v[0] if width == 1 else list(v) for v in elements]
    for key, bound in (("min", min), ("max", max)):
        if not times and key not in accessor:
            continue
        declared = array(accessor, key)
        if len(declared) != width:
            raise ValueError(f"invalid {key} width on {expected}")
        for component, value in enumerate(declared):
            rounded = F32.unpack(F32.pack(finite(value, key)))[0]
            actual = bound(values) if width == 1 else bound(v[component] for v in values)
            if rounded != actual:
                raise ValueError(f"accessor {key} disagrees with buffer")
    return values


def morph_count(doc: dict, node: dict) -> int:
    """Derive group width from the mesh independently of sampler output length."""
    mesh = at(doc, "meshes", node.get("mesh"))
    count = 0
    for primitive in array(mesh, "primitives"):
        targets = array(core_object(primitive, "primitive"), "targets")
        if count and count != len(targets):
            raise ValueError("mesh primitives disagree on morph target count")
        count = len(targets)
        for target in targets:
            attributes = core_object(target, "morph target")
            if not attributes or attributes.keys() - {"POSITION", "NORMAL", "TANGENT"}:
                raise ValueError("expected core morph target attributes")
            for index in attributes.values():
                at(doc, "accessors", index)
    for owner in (mesh, node):
        if "weights" in owner:
            weights = array(owner, "weights")
            if len(weights) != count:
                raise ValueError("initial weights disagree with morph target count")
            for weight in weights:
                finite(weight, "initial weight")
    return count


def decode_channel(raw: bytes, animation_index: int, channel_index: int) -> dict:
    doc, data = read_asset(raw)
    animation = at(doc, "animations", animation_index)
    channel = at(animation, "channels", channel_index)
    sampler = at(animation, "samplers", channel.get("sampler"))
    target = core_object(channel.get("target"), "target")
    node = at(doc, "nodes", target.get("node"))
    path = target.get("path")
    if not isinstance(path, str) or path not in WIDTHS or "matrix" in node:
        raise ValueError("expected a core animation target on a node without matrix")
    decoded = {"path": path, "interpolation": sampler.get("interpolation", "LINEAR")}
    if path == "weights":
        decoded["morph_target_count"] = morph_count(doc, node)
    decoded["times"] = accessor_values(doc, data, sampler.get("input"), 1, times=True)
    decoded["outputs"] = accessor_values(doc, data, sampler.get("output"), WIDTHS[path], times=False)
    return decoded


def main() -> None:
    """Read only the supplied document; never follow asset references."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("channel", type=Path, help="decoded channel JSON, or self-contained glTF with --gltf")
    parser.add_argument("--gltf", action="store_true", help="read embedded glTF 2.0 JSON or GLB")
    parser.add_argument("--animation", type=int, help="zero-based animation with --gltf (default 0)")
    parser.add_argument("--channel", dest="channel_index", type=int, metavar="INDEX",
                        help="zero-based channel with --gltf (default 0)")
    args = parser.parse_args()
    if not args.gltf and (args.animation is not None or args.channel_index is not None):
        parser.error("--animation and --channel require --gltf")
    try:
        if args.gltf and str(args.channel).startswith(("//", "\\\\")):
            raise ValueError("network paths are not supported")
        if not args.channel.is_file():
            raise ValueError("expected a regular local file")
        if args.gltf:
            channel = decode_channel(args.channel.read_bytes(), args.animation or 0, args.channel_index or 0)
        else:
            with args.channel.open(encoding="utf-8-sig") as stream:
                channel = json.load(stream, object_pairs_hook=distinct_object, parse_float=Decimal)
        report = validate(channel)
    except (OSError, TypeError, ValueError, RecursionError, InvalidOperation) as exc:
        parser.error(f"{args.channel}: {exc}")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
