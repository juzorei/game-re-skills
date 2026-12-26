"""Check persisted signal endpoints in a narrow Godot 4 text scene profile."""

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


def integer(value, label, low=0, high=2**64 - 1):
    require(type(value) is int and low <= value <= high, f"invalid integer for {label}")
    return value


IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
ATTRIBUTE = re.compile(r'\s+([a-z_]+)=(?:"([^"\\]*)"|([0-9]+))')
PROPERTY = re.compile(r'[A-Za-z_][A-Za-z0-9_]*\s*=\s*(?:"[^"\\]*"|true|false|-?[0-9]+(?:\.[0-9]+)?)')


def symbol(name):
    require(IDENTIFIER.fullmatch(text(name, "identifier")), f"unsupported identifier: {name}")
    return name


def node_path(value):
    value = text(value, "node path")
    if value != ".":
        for part in value.split("/"):
            symbol(part)
    return value


def api(path):
    data = load(path)
    for node, info in data.items():
        node_path(node)
        fields(info, "signals methods", node)
        for key in ("signals", "methods"):
            values = [symbol(name) for name in array(info[key], key)]
            require(len(values) == len(set(values)), f"duplicate {key} for {node}")
            info[key] = set(values)
    return data


def section(line, number):
    match = re.fullmatch(r"\[(gd_scene|node|connection)(.*)\]", line)
    require(match, f"line {number}: unsupported section or value")
    kind, raw = match.groups()
    attrs = {}
    offset = 0
    while offset < len(raw):
        part = ATTRIBUTE.match(raw, offset)
        require(part, f"line {number}: unsupported attribute syntax")
        key, string, digits = part.groups()
        require(key not in attrs, f"line {number}: duplicate {key}")
        attrs[key] = string if digits is None else int(digits)
        offset = part.end()
    return kind, attrs


def parse(path):
    nodes, edges = set(), []
    state = None
    for number, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(";"):
            continue
        if state == "node" and PROPERTY.fullmatch(line):
            continue
        kind, attrs = section(line, number)
        label = f"line {number}"
        if state is None:
            require(kind == "gd_scene" and attrs.get("format") == 3 and set(attrs) <= {"format", "uid", "load_steps"},
                    f"{label}: expected Godot scene format 3")
            if "uid" in attrs:
                text(attrs["uid"], "uid")
            if "load_steps" in attrs:
                integer(attrs["load_steps"], "load_steps", 1)
        elif kind == "node" and state != "connection":
            fields(attrs, "name type parent" if nodes else "name type", label)
            name = symbol(attrs["name"])
            symbol(attrs["type"])
            current = "."
            if nodes:
                parent = node_path(attrs["parent"])
                require(parent in nodes, f"{label}: missing or forward parent")
                current = name if parent == "." else f"{parent}/{name}"
            require(current not in nodes, f"{label}: duplicate node {current}")
            nodes.add(current)
        elif kind == "connection" and nodes:
            if "flags" in attrs:
                integer(attrs["flags"], "flags", 0, 2**32 - 1)
            else:
                attrs["flags"] = None
            fields(attrs, "signal from to method flags", label)
            for key in ("signal", "method"):
                symbol(attrs[key])
            for key in ("from", "to"):
                node_path(attrs[key])
            edges.append({**attrs, "line": number})
        else:
            raise ValueError(f"{label}: unexpected section order")
        state = kind
    require(nodes, "missing root node")
    return nodes, edges


def analyze(index_path, scene_path):
    index = api(index_path)
    nodes, edges = parse(scene_path)
    seen = {}
    for edge in edges:
        issues = []
        for endpoint, role, member in (("from", "sender", "signal"), ("to", "receiver", "method")):
            node = edge[endpoint]
            if node not in nodes:
                issues.append(role + "_missing")
            elif node not in index:
                issues.append(role + "_api_unknown")
            elif edge[member] not in index[node][member + "s"]:
                issues.append(member + "_not_listed")
        key = tuple(edge[k] for k in ("from", "signal", "to", "method"))
        edge["duplicate_of"] = seen.get(key)
        seen.setdefault(key, edge["line"])
        edge["issues"] = issues
    return {"node_count": len(nodes), "connections": edges, "api_without_node": sorted(index.keys() - nodes)}


def main():
    try:
        paths = [Path(arg) for arg in sys.argv[1:]]
        require(len(paths) == 2, "usage: inspect_scene_signals.py API.json SCENE.tscn")
        report = analyze(*paths)
        output = json.dumps(report, indent=2, allow_nan=False)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
