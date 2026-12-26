"""Reconstruct synchronous Chrome JSON durations and union their time coverage."""
import json
import sys
from collections import Counter, defaultdict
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


def coverage(intervals):
    total = right = 0
    for start, end in sorted(intervals):
        total += max(0, end - max(start, right))
        right = max(right, end)
    return total


def analyze(data):
    events = rows(data.get("traceEvents") if isinstance(data, dict) else data, "traceEvents")
    stacks = defaultdict(list)
    last = {}
    spans = defaultdict(list)
    ignored = Counter()
    for i, event in enumerate(events):
        require(isinstance(event, dict), f"event {i} must be an object")
        ph = event.get("ph")
        if ph in ("M", "i", "I", "C"):
            ignored[ph] += 1
            continue
        require(ph in ("X", "B", "E"), f"unsupported phase at event {i}")
        lane = (integer(event.get("pid"), "pid"), integer(event.get("tid"), "tid"))
        ts = quantity(event.get("ts"), f"ts at event {i}")
        if ph == "X":
            label = name(event.get("name"), "X name")
            start = ts
            end = start + quantity(event.get("dur"), f"dur at event {i}")
            source = i
        else:
            require(last.get(lane, 0) <= ts, f"B/E time reversed at event {i}")
            last[lane] = ts
            if ph == "B":
                stacks[lane].append((name(event.get("name"), "B name"), ts, i))
                continue
            require(stacks[lane], f"unmatched E at event {i}")
            label, start, source = stacks[lane].pop()
            require("name" not in event or event["name"] == label, f"E name mismatch at event {i}")
            end = ts
        spans[lane].append({"name": label, "first_event": source, "last_event": i,
                            "start_us": start, "end_us": end, "duration_us": end - start})
    require(not any(stacks.values()), "unclosed B event")
    require(spans, "no synchronous spans")
    lanes = []
    all_intervals = []
    for (pid, tid), items in sorted(spans.items()):
        items.sort(key=lambda s: (s["start_us"], s["first_event"]))
        intervals = [(s["start_us"], s["end_us"]) for s in items]
        all_intervals.extend(intervals)
        covered = coverage(intervals)
        total = sum(s["duration_us"] for s in items)
        lanes.append({"pid": pid, "tid": tid, "sum_us": total, "covered_us": covered,
                      "repeated_us": total - covered, "spans": items})
    return {"wall_covered_us": coverage(all_intervals), "lanes": lanes, "ignored": ignored}


def main():
    try:
        require(len(sys.argv) == 2, "usage: trace_lane_spans.py FILE.json")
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
