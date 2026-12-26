"""Summarize positive GCMemoryInfo pause slots from a normalized per-runtime export."""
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


def analyze(data):
    fields(data, "profile runtime budget_ticks collections", "document")
    require(data["profile"] == "gc-pause-slots/v1", "expected gc-pause-slots/v1")
    runtime = label(data["runtime"], "runtime version")
    budget = integer(data["budget_ticks"], "budget_ticks", 1)
    seen = set()
    groups = {}
    records = []
    peak = None
    for i, row in enumerate(rows(data["collections"], "collections")):
        fields(row, "index generation concurrent pause_ticks", f"collection row {i}")
        index = integer(row["index"], "index", 1)
        require(index not in seen, f"repeated collection index at row {i}")
        seen.add(index)
        gen = integer(row["generation"], "generation")
        require(gen <= 2, f"invalid generation at row {i}")
        require(type(row["concurrent"]) is bool, "concurrent must be boolean")
        ticks = rows(row["pause_ticks"], "pause_ticks")
        require(len(ticks) == 2, f"expected both pause slots at row {i}")
        for slot, value in enumerate(ticks, 1):
            integer(value, "pause ticks")
            if value and (peak is None or (-value, index, slot) < (-peak["ticks"], peak["index"], peak["slot"])):
                peak = {"index": index, "slot": slot, "ticks": value, "ms": value / 10000}
        record = dict(row, total_ticks=sum(ticks), positive_slots=sum(t > 0 for t in ticks),
                      over_budget=sum(t > budget for t in ticks))
        records.append(record)
        group = groups.setdefault(gen, {"generation": gen, "collections": 0, "total_ticks": 0,
                                        "positive_slots": 0, "over_budget": 0})
        group["collections"] += 1
        for field in ("total_ticks", "positive_slots", "over_budget"):
            group[field] += record[field]
    positive = sum(r["positive_slots"] for r in records)
    total = sum(r["total_ticks"] for r in records)
    return {"runtime": runtime, "budget_ticks": budget, "total_ticks": total, "total_ms": total / 10000,
            "positive_slots": positive, "zero_slots": 2 * len(records) - positive, "peak": peak,
            "over_budget": sum(r["over_budget"] for r in records),
            "by_generation": [groups[k] for k in sorted(groups)],
            "collections": sorted(records, key=lambda r: r["index"])}


def main():
    try:
        require(len(sys.argv) == 2, "usage: gc_pause_slots.py FILE.json")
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
