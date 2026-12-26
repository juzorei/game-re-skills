"""Calibrate a binary point and two’s-complement interpretation with exact decimal residuals."""

import json
import sys
import re
from decimal import Decimal, localcontext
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


def number(text):
    require(type(text) is str and re.fullmatch(r"-?[0-9]{1,24}(?:\.[0-9]{1,32})?", text),
            "use decimal strings with up to 24 whole and 32 fractional digits")
    return Decimal(text)


def display(x):
    return format(x.normalize(), "f") if x else "0"


def decode(word, width, signed, bits):
    if signed and word >= 1 << (width - 1):
        word -= 1 << width
    return Decimal(word) / (1 << bits)


def analyze(data):
    doc = read_profile(data, {"width", "fractions", "tolerance", "fit", "check"})
    width, fractions = doc["width"], doc["fractions"]
    require(type(width) is int and 1 <= width <= 64, "expected 1..64 word bits")
    require(type(fractions) is list and fractions and all(type(f) is int and 0 <= f <= width for f in fractions)
            and len(set(fractions)) == len(fractions), "need distinct fractional widths in 0..width")
    tol = number(doc["tolerance"])
    require(tol >= 0, "negative tolerance")
    words = set()
    for word, observed in doc["fit"] + doc["check"]:
        require(type(word) is int and 0 <= word < (1 << width), "expected unsigned bit pattern within width")
        require(word not in words, "use different words in each observation")
        words.add(word)
        number(observed)
    matches, survivors = [], []
    # At most 25 integer places plus 64 fractional places after subtraction.
    with localcontext() as ctx:
        ctx.prec = 96
        for bits in fractions:
            for signed in (False, True):
                candidate = {"signed": signed, "fraction_bits": bits}
                fit_errors = [abs(number(y) - decode(x, width, signed, bits)) for x, y in doc["fit"]]
                if max(fit_errors) > tol:
                    continue
                predicted = [decode(x, width, signed, bits) for x, _ in doc["check"]]
                residuals = [number(y) - p for (_, y), p in zip(doc["check"], predicted)]
                passed = all(abs(r) <= tol for r in residuals)
                matches.append({**candidate, "fit_max_abs": display(max(fit_errors)), "passed": passed,
                                "predicted": list(map(display, predicted)), "residuals": list(map(display, residuals))})
                if passed:
                    survivors.append(candidate)
    status = "none" if not survivors else "unique" if len(survivors) == 1 else "ambiguous"
    return {"status": status, "fit_matches": matches, "survivors": survivors}


def main():
    try:
        require(len(sys.argv) == 2, "usage: fixed_word_scale.py FILE")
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
