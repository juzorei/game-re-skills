"""Check single-hop Godot export sidecars against a supplied preset inventory."""

import re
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


def resource(value):
    path = text(value, "resource path")
    require(path.startswith("res://") and not {"", ".", ".."}.intersection(path[6:].split("/"))
            and not any(c in path[6:] for c in '\\:"\r\n\t\0'), f"unsupported resource path: {path}")
    return path


def paths(data, key):
    values = [resource(value) for value in array(data[key], key)]
    require(len(values) == len(set(values)), f"duplicate entries in {key}")
    return values


def read_target(sidecar):
    lines = [s.strip() for s in sidecar.read_text(encoding="utf-8-sig").splitlines() if s.strip()]
    require(len(lines) == 2 and lines[0] == "[remap]", f"{sidecar.name}: expected one [remap] path")
    match = re.fullmatch(r'path\s*=\s*"([^"\\]+)"', lines[1])
    require(match, f"{sidecar.name}: unsupported path syntax")
    return resource(match[1])


def analyze(inventory, *sidecars):
    data = load(inventory)
    fields(data, "preset sources files", "inventory")
    preset = text(data["preset"], "preset")
    sources = paths(data, "sources")
    files = set(paths(data, "files"))
    require(len(sources) == len(sidecars), "supply exactly one sidecar per source in inventory order")
    require(len({s.rsplit('/', 1)[1] for s in sources}) == len(sources), "split same-basename sources into separate runs")
    folded = {}
    for item in sorted(files):
        folded.setdefault(item.casefold(), []).append(item)
    routes = []
    for source, file in zip(sources, sidecars):
        sidecar = source + ".remap"
        require(file.name == sidecar.rsplit("/", 1)[1], f"expected sidecar for {source}")
        target = read_target(file)
        candidates = []
        if sidecar not in files:
            candidates = folded.get(sidecar.casefold(), [])
            status = "sidecar_case_only" if candidates else "sidecar_absent"
        elif target not in files:
            candidates = folded.get(target.casefold(), [])
            status = "target_case_only" if candidates else "target_absent"
        else:
            status = "present"
        routes.append({"source": source, "sidecar": sidecar, "target": target,
                       "original_listed": source in files, "target_listed": target in files,
                       "status": status, "candidates": candidates})
    return {"preset": preset, "routes": routes}


def main():
    try:
        paths = [Path(arg) for arg in sys.argv[1:]]
        require(len(paths) >= 2, "usage: check_export_sidecars.py INVENTORY.json FILE.remap [FILE.remap ...]")
        report = analyze(*paths)
        output = json.dumps(report, indent=2, allow_nan=False)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
