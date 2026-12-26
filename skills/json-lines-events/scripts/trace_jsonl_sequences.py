"""Read one offline JSON Lines export and audit each counter in file order."""

import json
import math
import sys
from pathlib import Path

MAX_FILE = 8 * 1024 * 1024
MAX_LINE = 256 * 1024


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON member")
    return obj


def check_values(value):
    if isinstance(value, dict):
        for key, item in value.items():
            key.encode("utf-8")
            check_values(item)
    elif isinstance(value, list):
        for item in value:
            check_values(item)
    elif isinstance(value, str):
        value.encode("utf-8")
    elif isinstance(value, float) and not math.isfinite(value):
        raise ValueError("nonfinite number")


def event_record(raw):
    if len(raw) > MAX_LINE:
        raise ValueError("line exceeds 256 KiB")
    if raw.endswith(b"\r\n"):
        raw = raw[:-2]
    if b"\r" in raw:
        raise ValueError("bare CR")
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    check_values(obj)
    if not isinstance(obj, dict):
        raise ValueError("expected one object")
    for field in ("stream", "event"):
        text = obj.get(field)
        if not isinstance(text, str) or not text.strip() or not text.isprintable() or len(text) > 128:
            raise ValueError(f"invalid {field} label")
    seq = obj.get("seq")
    if type(seq) is not int or not 0 <= seq < 2**63:
        raise ValueError("seq must be an integer in [0, 2^63)")
    return obj["stream"], seq, obj["event"]


def analyze(path):
    if not path.is_file():
        raise ValueError("expected a local file")
    streams, previous, first, order = {}, {}, {}, []
    offset = 0
    with path.open("rb") as source:
        while raw := source.readline(MAX_LINE + 1):
            line = len(order) + 1
            if line > 50_000 or offset + len(raw) > MAX_FILE:
                raise ValueError("input exceeds 50000 records or 8 MiB")
            try:
                name, seq, event = event_record(raw)
            except (ValueError, RecursionError) as exc:
                raise ValueError(f"line {line}, byte {offset}: {exc}") from None
            if name not in streams:
                streams[name] = dict(stream=name, counts={}, jumps=[], backsteps=[], repeats=[])
                first[name] = {}
            summary = streams[name]
            counts = summary["counts"]
            counts[event] = counts.get(event, 0) + 1
            if name in previous:
                after = previous[name]
                if seq > after + 1 or seq < after:
                    kind = "jumps" if seq > after else "backsteps"
                    summary[kind].append(dict(line=line, after=after, seq=seq))
            previous[name] = seq
            if seq in first[name]:
                summary["repeats"].append(dict(line=line, first_line=first[name][seq], seq=seq))
            else:
                first[name][seq] = line
            order.append(dict(line=line, byte=offset, stream=name, seq=seq, event=event))
            offset += len(raw)
            final_lf = raw.endswith(b"\n")
    if not order:
        raise ValueError("empty event stream")
    for name, summary in streams.items():
        seen = sorted(first[name])
        summary["missing"] = [[a + 1, b - 1] for a, b in zip(seen, seen[1:]) if b > a + 1]
    return dict(records=len(order), final_lf=final_lf, streams=list(streams.values()), order=order)


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError("usage: trace_jsonl_sequences.py FILE")
        output = json.dumps(analyze(Path(sys.argv[1])), allow_nan=False)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
    print(output)
