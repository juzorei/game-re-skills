"""Compare substitution consumers without calling any formatter."""

import json
import re
import sys
from collections import Counter
from pathlib import Path

MAX_INPUT = 1024 * 1024
NAME = re.compile(r"\{([A-Za-z_][A-Za-z_0-9]*)\}")
SPEC = re.compile(
    r"%(?:(?P<value>[1-9][0-9]{0,3})\$)?[-+ #0]*+"
    r"(?:[1-9][0-9]*|(?P<width>\*(?:[1-9][0-9]{0,3}\$)?))?"
    r"(?:\.(?:[0-9]*|(?P<precision>\*(?:[1-9][0-9]{0,3}\$)?)))?"
    r"(?P<conversion>(?:hh|ll|[hljzt])?[diouxX]|[lL]?[aAeEfFgG]|l?[cs]|p)"
)


def named(text):
    slots = []
    index = 0
    while index < len(text):
        if text.startswith(("{{", "}}"), index):
            index += 2
        elif match := NAME.match(text, index):
            slots.append(match[1])
            index = match.end()
        elif text[index] in "{}":
            raise ValueError(f"unsupported brace at character {index}")
        else:
            index += 1
    return slots


def printf(text):
    slots, used = [], set()
    numbered = None
    index = 0
    while (index := text.find("%", index)) >= 0:
        if text.startswith("%%", index):
            index += 2
            continue
        match = SPEC.match(text, index)
        if not match:
            raise ValueError(f"unsupported conversion at character {index}")
        consumers = []
        for role in ("width", "precision"):
            star = match[role]
            if star:
                consumers.append((star[1:-1], role, "int"))
        consumers.append((match["value"], "value", match["conversion"]))
        for position, role, conversion in consumers:
            if numbered is None:
                numbered = bool(position)
            if bool(position) != numbered:
                raise ValueError("mixed numbered and sequential arguments")
            slot = int(position) if position else len(slots) + 1
            used.add(slot)
            slots.append(f"{slot}:{role}:{conversion}")
        index = match.end()
    if used and len(used) != max(used):
        raise ValueError("numbered arguments must be contiguous from 1")
    return slots


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON member")
    return obj


def compare(path):
    if not path.is_file():
        raise ValueError("expected a local file")
    with path.open("rb") as source:
        raw = source.read(MAX_INPUT + 1)
    if len(raw) > MAX_INPUT:
        raise ValueError("file exceeds 1 MiB")
    pairs = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if not isinstance(pairs, list) or not pairs:
        raise ValueError("expected a nonempty array of pairs")
    report, ids = [], set()
    different = 0
    for number, pair in enumerate(pairs, 1):
        if (not isinstance(pair, dict) or set(pair) != {"id", "style", "source", "target"}
                or not all(isinstance(v, str) for v in pair.values())):
            raise ValueError(f"pair {number}: expected id, style, source and target strings")
        for value in pair.values():
            value.encode("utf-8")
            if "\0" in value or len(value) > 16384:
                raise ValueError(f"pair {number}: NUL or string over 16384 characters")
        key = pair["id"]
        if not key.strip() or key in ids:
            raise ValueError(f"pair {number}: blank or repeated id")
        ids.add(key)
        parse = {"named": named, "printf": printf}.get(pair["style"])
        if parse is None:
            raise ValueError(f"pair {number}: unknown style")
        row = dict(id=key, style=pair["style"])
        for side in ("source", "target"):
            try:
                row[side] = parse(pair[side])
            except ValueError as exc:
                raise ValueError(f"pair {number} {side}: {exc}") from None
        src, dst = Counter(row["source"]), Counter(row["target"])
        row["removed"] = list((src - dst).elements())
        row["added"] = list((dst - src).elements())
        different += src != dst
        report.append(row)
    return dict(different=different, pairs=report)


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError("usage: compare_format_slots.py FILE")
        output = json.dumps(compare(Path(sys.argv[1])))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
    print(output)
