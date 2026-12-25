"""Check timing and output grouping in one decoded glTF 2.0 animation channel."""

import argparse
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


def main() -> None:
    """Read only the supplied JSON document; never follow asset references."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "channel", type=Path, help="one decoded channel JSON, not a glTF file"
    )
    args = parser.parse_args()
    try:
        if not args.channel.is_file():
            raise ValueError("expected a regular local file")
        with args.channel.open(encoding="utf-8-sig") as stream:
            channel = json.load(stream, object_pairs_hook=distinct_object, parse_float=Decimal)
        report = validate(channel)
    except (OSError, TypeError, ValueError, RecursionError, InvalidOperation) as exc:
        parser.error(f"{args.channel}: {exc}")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
