"""Compare complete crash event aggregates at matched session exposure."""
import json
import re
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


def label(value, field):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value),
            f"invalid {field} token")
    return value


def check_build(row, side):
    fields(row, "build cohort grouping complete sessions counts", side)
    for field in ("build", "cohort", "grouping"):
        label(row[field], field)
    require(row["complete"] is True, f"{side} must be a complete tally")
    integer(row["sessions"], "sessions", 1)
    require(isinstance(row["counts"], dict), "counts must be a bucket map")
    for key, count in row["counts"].items():
        label(key, "bucket")
        integer(count, "event count")


def contrast(a, b, n, m):
    # Cross-multiply before division; rounded rates can hide a real change.
    diff = b * n - a * m
    return {"counts": [a, b], "rates_per_10k": [10000 * a / n, 10000 * b / m],
            "delta_per_10k": 10000 * diff / (n * m),
            "direction": "up" if diff > 0 else "down" if diff < 0 else "flat"}


def analyze(data):
    fields(data, "profile baseline candidate", "document")
    require(data["profile"] == "bucket-exposure/v1", "expected bucket-exposure/v1")
    before, after = data["baseline"], data["candidate"]
    check_build(before, "baseline")
    check_build(after, "candidate")
    require(before["build"] != after["build"], "expected different build labels")
    for field in ("cohort", "grouping"):
        require(before[field] == after[field], f"unmatched {field}")
    n, m = before["sessions"], after["sessions"]
    left, right = before["counts"], after["counts"]
    buckets = []
    for key in sorted(left.keys() | right.keys()):
        a, b = left.get(key, 0), right.get(key, 0)
        if a and b:
            state = "both"
        elif a or b:
            state = "baseline_only" if a else "candidate_only"
        else:
            state = "neither"
        buckets.append(dict(contrast(a, b, n, m), bucket=key, state=state))
    return {"builds": [before["build"], after["build"]], "cohort": before["cohort"],
            "grouping": before["grouping"], "sessions": [n, m], "buckets": buckets,
            "total": contrast(sum(left.values()), sum(right.values()), n, m)}


def main():
    try:
        require(len(sys.argv) == 2, "usage: bucket_exposure.py FILE.json")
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
