"""Trace one aligned prefab lineage without resolving external references."""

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


def guid(value):
    require(re.fullmatch(r"[0-9a-f]{32}", text(value, "guid")) and value != "0" * 32,
            "expected a lowercase, nonzero asset GUID")
    return value


def local_id(value):
    require(re.fullmatch(r"-?[1-9][0-9]*", text(value, "local ID")) and -2**63 <= int(value) < 2**63,
            "expected a nonzero signed 64-bit ID as canonical decimal text")
    return value


def records(rows, label):
    seen = set()
    for index, item in enumerate(array(rows, label)):
        context = f"{label}[{index}]"
        require(isinstance(item, dict), f"{context}: expected a property")
        channel = "value" if "value" in item else "objectReference"
        fields(item, "target propertyPath " + channel, context)
        key = local_id(item["target"]), text(item["propertyPath"], "propertyPath")
        require(key not in seen, f"duplicate property in {label}: {key}")
        seen.add(key)
        value = item[channel]
        if channel == "value":
            require(isinstance(value, str), f"{context}: value must be serialized text")
        elif value is not None:
            fields(value, "guid fileID", context)
            guid(value["guid"])
            local_id(value["fileID"])
        yield key, {channel: value}


def analyze(path):
    doc = load(path)
    fields(doc, "sourceGuid source layers", "lineage")
    source_guid = guid(doc["sourceGuid"])
    base = dict(records(doc["source"], "source"))
    history = {key: [] for key in base}
    names = set()
    for layer in array(doc["layers"], "layers"):
        fields(layer, "name modifications", "layer")
        name = text(layer["name"], "name")
        require(name not in names, f"duplicate layer: {name}")
        names.add(name)
        for key, value in records(layer["modifications"], name):
            events = history.setdefault(key, [])
            previous = events[-1]["payload"] if events else base.get(key)
            require(previous is None or previous.keys() == value.keys(), f"value channel changed: {key}")
            events.append({"layer": name, "payload": value})
    properties = []
    for key, events in sorted(history.items()):
        original = base.get(key)
        final = events[-1]["payload"] if events else original
        if original is None:
            status = "unknown_source"
        elif not events:
            status = "untouched"
        elif final != original:
            status = "changed"
        elif any(event["payload"] != original for event in events):
            status = "restored"
        else:
            status = "same_as_source"
        properties.append({"target": key[0], "propertyPath": key[1], "source": original,
                           "history": events, "final": final, "status": status})
    return {"sourceGuid": source_guid, "properties": properties}


def main():
    try:
        paths = [Path(arg) for arg in sys.argv[1:]]
        require(len(paths) == 1, "usage: trace_prefab_layers.py LINEAGE.json")
        report = analyze(*paths)
        output = json.dumps(report, indent=2, allow_nan=False)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
