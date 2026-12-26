"""Inspect a restricted GNU PO catalog as text; never execute plural rules."""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

MAX_INPUT = 4 * 1024 * 1024
DIRECTIVE = re.compile(r'(msgctxt|msgid_plural|msgid|msgstr(?:\[(?:0|[1-9][0-9]{0,3})\])?)[ \t]+(.*)')
ESCAPES = {'"': '"', '\\': '\\', 'n': '\n', 'r': '\r', 't': '\t', 'b': '\b',
           'a': '\a', 'f': '\f', 'v': '\v'}


def unquote(text, line):
    if len(text) < 2 or text[0] != '"' or text[-1] != '"':
        raise ValueError(f"line {line}: expected one quoted fragment")
    body = iter(text[1:-1])
    result = []
    for char in body:
        if char == '\\':
            escape = next(body, None)
            if escape not in ESCAPES:
                raise ValueError(f"line {line}: unsupported escape")
            char = ESCAPES[escape]
        elif char == '"':
            raise ValueError(f"line {line}: unescaped quote")
        result.append(char)
    return ''.join(result)


def blocks(text):
    block = []
    for number, line in enumerate(text.split("\n"), 1):
        line = line.strip(" \t")
        if line:
            block.append((number, line))
        elif block:
            yield block
            block = []
    if block:
        yield block


def parse(block):
    fields, lines, flags = {}, {}, set()
    key = None
    for number, line in block:
        if line.startswith("#") and not fields:
            if line.startswith("#,"):
                flags.update(flag.strip() for flag in line[2:].split(","))
            continue
        if line.startswith('"') and key is not None:
            fields[key].append(unquote(line, number))
            continue
        directive = DIRECTIVE.fullmatch(line)
        if not directive or directive[1] in fields:
            raise ValueError(f"line {number}: invalid or repeated directive")
        key = directive[1]
        fields[key] = [unquote(directive[2], number)]
        lines[key] = number
    values = {field: ''.join(parts) for field, parts in fields.items()}
    prefix = (["msgctxt"] if "msgctxt" in fields else []) + ["msgid"]
    plural = "msgid_plural" in fields
    if plural:
        prefix.append("msgid_plural")
    translations = list(fields)[len(prefix):]
    if (list(fields)[:len(prefix)] != prefix or not translations
            or (plural and (not values["msgid_plural"] or not all(t.startswith("msgstr[") for t in translations)))
            or (not plural and translations != ["msgstr"])):
        raise ValueError(f"block at line {block[0][0]}: invalid field order or translation form")
    forms = {int(t[7:-1]) if plural else 0: values[t] for t in translations}
    return dict(line=lines["msgid"], context=values.get("msgctxt"), id=values["msgid"],
                plural=plural, fuzzy="fuzzy" in flags, forms=forms)


def plural_count(entry):
    if entry["id"] or entry["context"] is not None or entry["plural"] or entry["fuzzy"]:
        raise ValueError("expected a non-fuzzy, context-free header with empty msgid")
    metadata = {}
    for line in entry["forms"][0].split("\n"):
        if not line:
            continue
        key, sep, value = line.partition(":")
        key = key.strip().lower()
        if not key or not sep or key in metadata:
            raise ValueError("invalid or repeated header field")
        metadata[key] = value.strip()
    if not re.fullmatch(r"text/plain\s*;\s*charset\s*=\s*utf-8", metadata.get("content-type", ""), re.I):
        raise ValueError("expected Content-Type: text/plain; charset=UTF-8")
    match = re.fullmatch(r"nplurals\s*=\s*([1-9][0-9]?)\s*;\s*plural\s*=\s*+([^;]+);",
                         metadata.get("plural-forms", ""))
    if not match or not match[2].strip() or int(match[1]) > 16:
        raise ValueError("expected Plural-Forms with nplurals 1..16 and an opaque rule")
    return int(match[1])


def review(path):
    if not path.is_file():
        raise ValueError("expected a local file")
    with path.open("rb") as source:
        raw = source.read(MAX_INPUT + 1)
    if len(raw) > MAX_INPUT:
        raise ValueError("catalog exceeds 4 MiB")
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if "\x00" in text or "\r" in text:
        raise ValueError("NUL or bare CR")
    entries, identities = [], defaultdict(list)
    nplurals, obsolete = None, 0
    for block in blocks(text):
        if any(line.startswith("#~") for _, line in block):
            if not all(line.startswith("#") for _, line in block):
                raise ValueError(f"line {block[0][0]}: mixed obsolete and active block")
            obsolete += 1
            continue
        if all(line.startswith("#") for _, line in block):
            continue
        entry = parse(block)
        if nplurals is None:
            nplurals = plural_count(entry)
            continue
        if not entry["id"]:
            raise ValueError(f"line {entry['line']}: unexpected empty msgid")
        forms = entry.pop("forms")
        expected = set(range(nplurals if entry["plural"] else 1))
        entry["missing"] = sorted(expected - forms.keys())
        entry["extra"] = sorted(forms.keys() - expected)
        entry["empty"] = sorted(k for k, v in forms.items() if v == "")
        identities[entry["context"], entry["id"]].append(entry["line"])
        entries.append(entry)
    if nplurals is None:
        raise ValueError("missing PO header")
    duplicates = [dict(context=ctx, id=key, lines=lines) for (ctx, key), lines in identities.items()
                  if len(lines) > 1]
    for row in entries:
        repeated = len(identities[row["context"], row["id"]]) > 1
        row["ready"] = not (repeated or row["fuzzy"] or row["missing"] or row["extra"] or row["empty"])
    return dict(nplurals=nplurals, obsolete=obsolete, entries=entries, duplicates=duplicates,
                ready=sum(row["ready"] for row in entries))


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError("usage: inspect_po_entries.py FILE")
        output = json.dumps(review(Path(sys.argv[1])))
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
    print(output)
