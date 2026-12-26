"""Measure local cadence reversals and cumulative phase relative to a fixed display schedule."""
import json
import sys
from pathlib import Path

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


def fields(obj, keys, where):
    require(isinstance(obj, dict) and obj.keys() == set(keys.split()),
            f"{where}: expected exactly {keys}")


def analyze(data):
    fields(data, "profile period_ns tolerance_ns frames", "document")
    require(data["profile"] == "display-cadence/v1", "expected display-cadence/v1")
    period = integer(data["period_ns"], "period_ns", 1)
    tolerance = integer(data["tolerance_ns"], "tolerance_ns")
    require(tolerance < period, "tolerance must be smaller than period")
    frames = rows(data["frames"], "frames")
    require(len(frames) >= 2, "need at least two displayed frames")
    counts = {"on": 0, "short": 0, "long": 0}
    intervals = []
    previous = "on"
    run = reversals = 0
    best = None
    for i, frame in enumerate(frames):
        fields(frame, "sequence display_ns", f"frame {i}")
        seq = integer(frame["sequence"], "sequence")
        at = integer(frame["display_ns"], "display_ns")
        if not i:
            first_seq, origin, last = seq, at, at
            continue
        require(seq == first_seq + i, f"missing or reordered frame at position {i}")
        require(at > last, f"display time must increase at position {i}")
        duration = at - last
        error = duration - period
        kind = "short" if error < -tolerance else "long" if error > tolerance else "on"
        counts[kind] += 1
        phase = at - origin - i * period
        intervals.append({"end_sequence": seq, "duration_ns": duration, "error_ns": error,
                          "phase_ns": phase, "class": kind})
        if kind == "on":
            run = 0
        elif previous in ("on", kind):
            run = 1
        else:
            reversals += 1
            run += 1
            if not best or run > best["intervals"]:
                best = {"first_end": seq - run + 1, "last_end": seq, "intervals": run}
        previous, last = kind, at
    return {"period_ns": period, "tolerance_ns": tolerance, "counts": counts, "reversals": reversals,
            "longest_alternation": best, "final_phase_ns": intervals[-1]["phase_ns"],
            "intervals": intervals}


def main():
    try:
        require(len(sys.argv) == 2, "usage: display_cadence.py FILE.json")
        path = Path(sys.argv[1])
        require(not path.as_posix().startswith("//") and path.is_file(), "expected a local regular file")
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "file exceeds 16 MiB")
        document = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique,
                              parse_constant=invalid_number, parse_float=invalid_number)
        result = json.dumps(analyze(document), allow_nan=False)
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
