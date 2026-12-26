"""Reconcile two normalized Unity BuildReport file lists with summary sizes."""

from collections import Counter
import json
import sys
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def reject_number(token):
    raise ValueError(f"expected an integer, not {token}")


def load(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object,
                      parse_constant=reject_number, parse_float=reject_number)
    require(isinstance(data, dict), f"{path.name}: expected an object")
    return data


def text(value, label):
    require(isinstance(value, str) and value.strip() and value == value.strip(),
            f"expected nonblank, unpadded text for {label}")
    value.encode("utf-8")
    return value


def fields(obj, keys, label):
    require(isinstance(obj, dict) and set(obj) == set(keys.split()),
            f"{label}: expected exactly {keys}")


def array(value, label):
    require(isinstance(value, list), f"expected an array for {label}")
    return value


def integer(value, label, low=0, high=2**64 - 1):
    require(type(value) is int and low <= value <= high, f"invalid integer for {label}")
    return value


def snapshot(path):
    report = load(path)
    fields(report, "unity platform profile build totalSize files", path.name)
    for field in ("unity", "platform", "profile", "build"):
        text(report[field], field)
    integer(report["totalSize"], "totalSize")
    files = {}
    roles = Counter()
    for i, row in enumerate(array(report["files"], "files")):
        fields(row, "path role size", f"files[{i}]")
        name = text(row["path"], "path")
        require(not any(c in name for c in "\\:") and not {"", ".", ".."}.intersection(name.split("/")),
                f"expected a build-relative slash path: {name}")
        require(name not in files, f"duplicate file: {name}")
        roles[text(row["role"], "role")] += integer(row["size"], "size")
        files[name] = row
    return report, files, roles


def analyze(before, after):
    old, a, old_roles = snapshot(before)
    new, b, new_roles = snapshot(after)
    for field in ("unity", "platform", "profile"):
        require(old[field] == new[field], f"incompatible {field}")
    changes = []
    for name in a.keys() | b.keys():
        left, right = a.get(name), b.get(name)
        if left == right:
            continue
        kind = "added" if left is None else "removed" if right is None else "changed"
        changes.append({"path": name, "kind": kind, "before": left, "after": right,
                        "delta": (right or {}).get("size", 0) - (left or {}).get("size", 0)})
    changes.sort(key=lambda row: (-abs(row["delta"]), row["path"]))
    old_sum, new_sum = sum(old_roles.values()), sum(new_roles.values())
    return {
        "builds": [old["build"], new["build"]], "platform": old["platform"],
        "summary_delta": new["totalSize"] - old["totalSize"],
        "listed_bytes": [old_sum, new_sum], "file_delta": new_sum - old_sum,
        "gaps": {"before": old["totalSize"] - old_sum, "after": new["totalSize"] - new_sum},
        "role_deltas": {k: new_roles[k] - old_roles[k] for k in sorted(old_roles.keys() | new_roles.keys())},
        "changes": changes, "unchanged": len(a.keys() | b.keys()) - len(changes),
    }


def main():
    try:
        paths = [Path(arg) for arg in sys.argv[1:]]
        require(len(paths) == 2, "usage: compare_player_files.py BEFORE.json AFTER.json")
        report = analyze(*paths)
        output = json.dumps(report, indent=2, allow_nan=False)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
