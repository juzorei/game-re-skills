"""Fit reference = gain * raw + offset and evaluate separate control readings."""

import argparse
import csv
import json
import math
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path

HEADER = ["id", "split", "raw", "raw_unit", "reference", "reference_unit"]


@dataclass(frozen=True)
class Reading:
    """One observed input and its independently supplied reference."""

    identifier: str
    raw: Fraction
    reference: Fraction


def decimal(token: str) -> Fraction:
    """Bound decimal expansion before constructing an exact ratio."""
    if len(token) > 128:
        raise ValueError("numeric input exceeds 128 characters")
    # Decimal silently strips underscores even in malformed inputs such as 5.__25.
    if "_" in token:
        raise ValueError("expected a decimal number without separators")
    try:
        value = Decimal(token)
    except InvalidOperation as exc:
        raise ValueError("expected a decimal number") from exc
    if value.is_zero():
        return Fraction(0)
    if not value.is_finite() or abs(value.adjusted()) > 308 or not math.isfinite(float(value)):
        raise ValueError("expected a finite decimal within the supported scale")
    return Fraction(value)


def display(value: Fraction) -> float:
    """Round only for JSON display, never for the pass/fail comparison."""
    number = float(value)
    if not math.isfinite(number) or (value and number == 0):
        raise ValueError("result outside the supported display range")
    return number


def analyze(path: Path, tolerance: Fraction) -> dict[str, object]:
    """Compute the affine fit using training rows only; never refit on checks."""
    if tolerance < 0:
        raise ValueError("tolerance must be nonnegative in reference units")
    if not path.is_file():
        raise ValueError("expected a regular local CSV file")
    groups: dict[str, list[Reading]] = {"fit": [], "check": []}
    identifiers: set[str] = set()
    units = None
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        if next(rows, []) != HEADER:
            raise ValueError(f"expected header {','.join(HEADER)}")
        for row in rows:
            if len(row) != len(HEADER) or any(not v.strip() or "\0" in v for v in row):
                raise ValueError(f"line {rows.line_num}: expected six nonblank cells")
            identifier, split, raw, raw_unit, reference, ref_unit = row
            if identifier in identifiers or split not in groups:
                raise ValueError(
                    f"line {rows.line_num}: expected a unique ID and fit or check"
                )
            identifiers.add(identifier)
            if units is None:
                units = (raw_unit, ref_unit)
            if units != (raw_unit, ref_unit):
                raise ValueError(
                    f"line {rows.line_num}: mixed units; supply one consistent scale"
                )
            groups[split].append(Reading(identifier, decimal(raw), decimal(reference)))

    fit, control = groups["fit"], groups["check"]
    if units is None or not control or len(fit) < 2:
        raise ValueError("require at least two fit rows and one independent check row")
    inputs = [p.raw for p in fit]
    low, high = min(inputs), max(inputs)
    if low == high:
        raise ValueError("expected distinct raw values in the fit group")
    mean_x = sum(inputs) / len(fit)
    mean_y = sum(p.reference for p in fit) / len(fit)
    covariance = sum((p.raw - mean_x) * (p.reference - mean_y) for p in fit)
    gain = covariance / sum((x - mean_x) ** 2 for x in inputs)
    offset = mean_y - gain * mean_x
    checks = []
    worst = Fraction(0)
    for point in control:
        estimate = gain * point.raw + offset
        error = estimate - point.reference
        worst = max(worst, abs(error))
        checks.append(
            {
                "id": point.identifier,
                "estimate": display(estimate),
                "error": display(error),
                "extrapolated": not low <= point.raw <= high,
            }
        )
    return {
        "raw_unit": units[0],
        "reference_unit": units[1],
        "fit_rows": len(fit),
        "fit_range": [display(low), display(high)],
        "gain": display(gain),
        "offset": display(offset),
        "checks": checks,
        "max_abs_error": display(worst),
        "tolerance": display(tolerance),
        "within_tolerance": worst <= tolerance,
    }


def main() -> None:
    """Return a complete report or a diagnostic without modifying source data."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("measurements", type=Path, help="labeled fit and check CSV")
    parser.add_argument(
        "--tolerance",
        required=True,
        type=decimal,
        help="maximum absolute control error in reference units",
    )
    args = parser.parse_args()
    try:
        report = analyze(args.measurements, args.tolerance)
    except (OSError, ValueError, ArithmeticError, csv.Error) as exc:
        parser.error(f"{args.measurements}: {exc}")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
