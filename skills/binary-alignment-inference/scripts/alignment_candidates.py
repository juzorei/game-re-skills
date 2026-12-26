"""Test minimum power-of-two padding relative to specific origins on separate observations."""

import json
import sys
from pathlib import Path

LIMIT = 1 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "duplicate JSON field")
    return result


def read_profile(data, keys):
    doc = json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    require(type(doc) is dict and doc.keys() == keys, "expected fields: " + ", ".join(sorted(keys)))
    for key in ("fit", "check"):
        rows = doc[key]
        require(type(rows) is list and 1 <= len(rows) <= 256, f"need 1..256 {key} pairs")
        require(all(type(row) is list and len(row) == 2 for row in rows), f"bad {key} pair")
    return doc


def offset(value):
    return type(value) is int and 0 <= value < 2**64


def predict(end, origin, alignment):
    return end + (origin - end) % alignment


def analyze(data):
    doc = read_profile(data, {"origins", "alignments", "fit", "check"})
    for key in ("origins", "alignments"):
        values = doc[key]
        require(type(values) is list and 1 <= len(values) <= 16 and all(map(offset, values)),
                f"need 1..16 unsigned 64-bit {key}")
        require(len(set(values)) == len(values), f"duplicate {key}")
    require(all(a and a & (a - 1) == 0 for a in doc["alignments"]), "expected powers of two")
    rows = doc["fit"] + doc["check"]
    for end, start in rows:
        require(offset(end) and offset(start) and max(doc["origins"]) <= end <= start,
                "need origins <= payload end <= next header")
    require(len({end for end, _ in rows}) == len(rows), "use distinct end coordinates for fit and check")
    matches, survivors, rejected = [], [], []
    for origin in doc["origins"]:
        for alignment in doc["alignments"]:
            candidate = {"origin": origin, "alignment": alignment}
            for index, (end, start) in enumerate(doc["fit"]):
                guess = predict(end, origin, alignment)
                if guess != start:
                    rejected.append({**candidate, "fit_row": index, "predicted": guess})
                    break
            else:
                predicted = [predict(end, origin, alignment) for end, _ in doc["check"]]
                passed = predicted == [start for _, start in doc["check"]]
                matches.append({**candidate, "predicted": predicted, "passed": passed})
                if passed:
                    survivors.append(candidate)
    status = "none" if not survivors else "unique" if len(survivors) == 1 else "ambiguous"
    return {"status": status, "fit_rejected": rejected, "fit_matches": matches, "survivors": survivors}


def main():
    try:
        require(len(sys.argv) == 2, "usage: alignment_candidates.py FILE")
        path = Path(sys.argv[1])
        require(path.is_file(), "expected a local regular file")
        with path.open("rb") as stream:
            data = stream.read(LIMIT + 1)
        require(len(data) <= LIMIT, f"input exceeds {LIMIT} bytes")
        report = analyze(data)
        print(json.dumps(report, allow_nan=False))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
