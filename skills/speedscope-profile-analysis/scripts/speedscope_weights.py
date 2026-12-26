"""Attribute sampled or evented speedscope weights without folding distinct frame IDs."""
import json
import sys
from collections import Counter
from decimal import Decimal, getcontext
from pathlib import Path

# Preserve fractional ticks through summation; round only for JSON display.
getcontext().prec = 40
MAX_BYTES = 16 * 1024 * 1024


class InputError(ValueError):
    """A diagnostic that does not quote the supplied document."""


def require(ok, message):
    if not ok:
        raise InputError(message)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON key")
    return result


def invalid_number(_):
    raise InputError("unsupported JSON number")


def integer(value, field, minimum=0):
    require(type(value) is int and minimum <= value < 2**63,
            f"{field} must be an integer from {minimum} to 2^63 - 1")
    return value


def rows(value, field):
    require(isinstance(value, list) and value, f"expected a nonempty {field} array")
    return value


def name(value, field):
    require(isinstance(value, str) and value.strip() and value.isprintable() and len(value) <= 512,
            f"{field} must be a nonblank printable label up to 512 characters")
    return value


def decimal_number(text):
    value = Decimal(text)
    require(-9 <= value.as_tuple().exponent <= 18 and abs(value) < 2**63,
            "decimal exceeds magnitude or scale limit")
    return value


def quantity(value, field):
    require(type(value) in (Decimal, int) and 0 <= value < 2**63,
            f"invalid nonnegative {field}")
    return value


def display(value):
    return int(value) if value == int(value) else float(value)


SCHEMA = "https://www.speedscope.app/file-format-schema.json"
UNITS = ("none", "nanoseconds", "microseconds", "milliseconds", "seconds", "bytes")


def frame_id(value, size):
    require(integer(value, "frame index") < size, "frame index outside shared.frames")
    return value


def sampled(p, size, own, inclusive):
    samples = rows(p.get("samples"), "samples")
    weights = rows(p.get("weights"), "weights")
    require(len(samples) == len(weights), "samples and weights must have equal length")
    total = unused = 0
    for i, (stack, weight) in enumerate(zip(samples, weights)):
        require(isinstance(stack, list), f"sample {i} must be a stack array")
        weight = quantity(weight, f"weight at sample {i}")
        total += weight
        if not stack:
            unused += weight
            continue
        for key in {frame_id(v, size) for v in stack}:
            inclusive[key] += weight
        own[stack[-1]] += weight
    return total, unused


def evented(p, size, own, inclusive, start, end):
    # Start a frame's inclusive clock only on its outermost open. Avoid a
    # scan over the entire stack for each event in a deep recursive profile.
    stack = []
    opened = {}
    depth = Counter()
    last = start
    unused = 0
    for i, event in enumerate(rows(p.get("events"), "events")):
        require(isinstance(event, dict), f"event {i} must be an object")
        key = frame_id(event.get("frame"), size)
        at = quantity(event.get("at"), f"event {i} time")
        require(last <= at <= end, f"event {i} is out of order or outside the range")
        if stack:
            own[stack[-1]] += at - last
        else:
            unused += at - last
        last = at
        if event.get("type") == "O":
            if depth[key] == 0:
                opened[key] = at
            depth[key] += 1
            stack.append(key)
        else:
            require(event.get("type") == "C" and stack and stack.pop() == key,
                    f"event {i} is not a matching close")
            depth[key] -= 1
            if depth[key] == 0:
                inclusive[key] += at - opened.pop(key)
    require(not stack, "unclosed frame at end of profile")
    return end - start, unused + end - last


def summarize(p, names):
    require(isinstance(p, dict), "expected a profile object")
    title = name(p.get("name"), "profile name")
    require(p.get("unit") in UNITS, "unknown speedscope unit")
    start = quantity(p.get("startValue"), "startValue")
    end = quantity(p.get("endValue"), "endValue")
    require(start <= end, "endValue precedes startValue")
    own, inclusive = Counter(), Counter()
    if p.get("type") == "sampled":
        total, unused = sampled(p, len(names), own, inclusive)
    else:
        require(p.get("type") == "evented", "expected sampled or evented profile")
        total, unused = evented(p, len(names), own, inclusive, start, end)
    rank = sorted(inclusive, key=lambda k: (-own[k], -inclusive[k], k))
    return {"name": title, "unit": p["unit"], "type": p["type"], "total": total,
            "unattributed": unused, "range_minus_weight": end - start - total,
            "frames": [{"id": k, "name": names[k], "self": own[k], "inclusive": inclusive[k]}
                       for k in rank]}


def analyze(data):
    require(isinstance(data, dict) and data.get("$schema") == SCHEMA,
            "expected speedscope file-format-schema.json")
    shared = data.get("shared")
    require(isinstance(shared, dict), "expected shared frame table")
    names = []
    for frame in rows(shared.get("frames"), "shared.frames"):
        require(isinstance(frame, dict), "expected a frame object")
        names.append(name(frame.get("name"), "frame name"))
    profiles = rows(data.get("profiles"), "profiles")
    if "activeProfileIndex" in data:
        require(integer(data["activeProfileIndex"], "activeProfileIndex") < len(profiles),
                "activeProfileIndex outside profiles")
    return {"profiles": [summarize(p, names) for p in profiles]}


def main():
    try:
        require(len(sys.argv) == 2, "usage: speedscope_weights.py FILE.json")
        path = Path(sys.argv[1])
        require(not path.as_posix().startswith("//") and path.is_file(), "expected a local regular file")
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "file exceeds 16 MiB")
        document = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique,
                              parse_constant=invalid_number, parse_float=decimal_number)
        result = json.dumps(analyze(document), allow_nan=False, default=display)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError:
        print("error: cannot read local file", file=sys.stderr)
        return 2
    except (ValueError, RecursionError, ArithmeticError, MemoryError):
        print("error: invalid UTF-8 JSON or numeric/size limit exceeded", file=sys.stderr)
        return 2
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
