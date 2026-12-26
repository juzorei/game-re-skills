"""Separate declared dependencies, ready delays and concurrency for one load milestone."""
import json
import re
import sys
from collections import Counter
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


def task_table(data, origin):
    tasks = {}
    for i, row in enumerate(rows(data["tasks"], "tasks")):
        fields(row, "id queued_us start_us end_us depends_on", f"task {i}")
        key = label(row["id"], "task id")
        require(key not in tasks, f"duplicate task id at row {i}")
        queued, start, end = (integer(row[k], k) for k in ("queued_us", "start_us", "end_us"))
        require(origin <= queued <= start < end, f"invalid task times at row {i}")
        deps = row["depends_on"]
        require(isinstance(deps, list), "depends_on must be an array")
        require(len({label(d, "dependency") for d in deps}) == len(deps), f"duplicate edge at row {i}")
        tasks[key] = row
    # Positive durations and finish-to-start ordering also rule out every cycle.
    for row in tasks.values():
        for dep in row["depends_on"]:
            require(dep in tasks, "unknown prerequisite")
            require(tasks[dep]["end_us"] <= row["start_us"], "cycle or prerequisite finishes after start")
    return tasks


def ancestors(tasks, target):
    included = set()
    todo = [target]
    while todo:
        key = todo.pop()
        if key not in included:
            included.add(key)
            todo.extend(tasks[key]["depends_on"])
    return included


def path(previous, key):
    chain = []
    while key is not None:
        chain.append(key)
        key = previous[key]
    return chain[::-1]


def coverage(changes, origin):
    active = peak = covered = 0
    last = origin
    for at, delta in sorted(changes.items()):
        if active:
            covered += at - last
        active += delta
        peak = max(peak, active)
        last = at
    return covered, peak


def analyze(data):
    fields(data, "profile origin_us target tasks", "document")
    require(data["profile"] == "load-ready/v1", "expected load-ready/v1")
    origin = integer(data["origin_us"], "origin_us")
    target = label(data["target"], "target")
    tasks = task_table(data, origin)
    require(target in tasks, "missing target task")
    included = ancestors(tasks, target)
    work = {}
    longest, latest = {}, {}
    changes = Counter()
    details = []
    for key in sorted(included, key=lambda k: (tasks[k]["start_us"], k)):
        row = tasks[key]
        start, end, queued = row["start_us"], row["end_us"], row["queued_us"]
        deps = row["depends_on"]
        longest[key] = min(deps, key=lambda d: (-work[d], d), default=None)
        latest[key] = min(deps, key=lambda d: (-tasks[d]["end_us"], d), default=None)
        work[key] = end - start + work.get(longest[key], 0)
        release = tasks[latest[key]]["end_us"] if deps else origin
        ready = max(queued, release)
        details.append(dict(row, duration_us=end - start, ready_us=ready, blocked_us=ready - queued,
                            ready_wait_us=start - ready, submission_gap_us=ready - release))
        changes[start] += 1
        changes[end] -= 1
    covered, peak = coverage(changes, origin)
    elapsed = tasks[target]["end_us"] - origin
    return {"target": target, "elapsed_us": elapsed, "covered_us": covered, "idle_us": elapsed - covered,
            "work_us": sum(t["duration_us"] for t in details), "peak_parallel": peak,
            "work_path": path(longest, target), "work_path_us": work[target],
            "finish_path": path(latest, target), "excluded": sorted(tasks.keys() - included),
            "tasks": details}


def main():
    try:
        require(len(sys.argv) == 2, "usage: load_ready_path.py FILE.json")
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
