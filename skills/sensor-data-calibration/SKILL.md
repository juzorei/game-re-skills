---
name: sensor-data-calibration
description: Fit a gain and offset to saved raw and reference measurements from the user's own sensor and test them on independent control rows. Use for "convert counts to degrees", "check the calibration against a held-out reference" or "is the worst error within half a degree?". Not for on-device calibration, interpreting register bits or guessing units.
---

# Validate a sensor conversion on independent observations

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only saved, non-sensitive measurements from the user's own teaching sensor and reference, or the synthetic CSV. Never interact with equipment, send calibration commands, modify a device or handle secrets. This offline estimate is not a certificate or a safety decision.

## 1. Choose the question and the controls

1. Ask which quantity and units the raw column represents and which reference unit is wanted. Verify pairing, timestamps, range setting, sensor revision, reference uncertainty, stabilization and environmental conditions. A raw count is not a voltage unless conversion is documented. Do not combine Celsius and kelvin or volts and millivolts under one label.
2. Fix the prediction direction: `reference = gain * raw + offset`. Gain has units `reference_unit / raw_unit`; offset, signed errors and absolute tolerance are in reference units. This is a direct, unweighted least-squares prediction, not an inverse fit or an errors-in-variables model. Confirm it is appropriate. See the [NIST calibration overview](https://www.itl.nist.gov/div898/handbook/mpc/section3/mpc36.htm) and Python's [linear regression definition](https://docs.python.org/3/library/statistics.html#statistics.linear_regression).
3. Choose the tolerance and the fit/check split **before** examining control errors. Use separate observations, preferably from another run, covering the intended range. Do not divide repeated copies of the same reading between groups. Distinct IDs alone do not prove independence. A missing control set means validation is unavailable.

## 2. Check the input and fit the model

Use the [measurements.csv](assets/measurements.csv) template. Supply a UTF-8 CSV with exactly `id,split,raw,raw_unit,reference,reference_unit`. Require unique nonblank observation IDs, literal `fit` or `check`, finite numeric readings, and one consistent pair of unit labels. The helper checks equal labels, not dimensional correctness. Supply already decoded measurements; it never reads raw sensor bytes.

Require at least two distinct raw values among fit rows and one check row. Two fit points determine a line but cannot test curvature. Prefer several points across the range; examine residuals for drift, clipping or hysteresis. Do not discard a disagreeing control or silently refit after seeing it.

Run [sensor_data_calibration.py](scripts/sensor_data_calibration.py) from this skill directory with Python 3.11+ (standard library only). Use absolute paths from another trusted directory. Provide a finite nonnegative tolerance in the reference unit.

```bash
python -I scripts/sensor_data_calibration.py assets/measurements.csv --tolerance 0.5
```

Exit `0` returns one JSON report on stdout even when the tolerance is exceeded. Exit `2` reports an unusable input or fit on stderr with no partial result. Keep the dataset small: the helper fits and compares exact rational values in memory. Use decimal input tokens of at most 128 characters, with the first significant digit at a power of ten from −308 to 308. Coefficients, errors and tolerances in JSON are rounded for display as finite floating-point numbers. The verdict uses the original values, so two displayed values may look identical at a tight boundary.

## 3. Separate fit quality from control evidence

- Check the sign, units and scale of `gain` and `offset`. A negative slope can be appropriate. Compare `fit_range` with the intended domain; do not extrapolate silently.
- For each control, `error = estimate - reference`. A positive value means the prediction is high. `extrapolated` means the raw value lies outside the inclusive fit range, even when its numeric error is small.
- `within_tolerance` compares `max_abs_error` over **all** controls against the stated threshold, inclusively and without rounding. This is only a numerical comparison. A narrow pass near the limit is not decisive if reference uncertainty, resolution or rounding is comparable. Do not generalize to an untested range or claim traceability.

## Example and verification

For “Is the largest independent error at most 0.5 degC?”, the fit rows give `gain = 0.1 degC/count` and `offset = -10 degC`. Verify independently with `(20 - 0) / (300 - 100)` and the middle point at 200 counts. Do not use the two checks to determine the line.

| Check | Raw | Estimate (degC) | Reference (degC) | Signed error (degC) |
| --- | ---: | ---: | ---: | ---: |
| C1 | 150 | 5 | 5.25 | -0.25 |
| C2 | 250 | 15 | 14.5 | +0.50 |

Expect `fit_range: [100, 300]`, `max_abs_error: 0.5`, no extrapolated controls and `within_tolerance: true`. Rerun with `--tolerance 0.4`: the verdict must change to false, but the coefficients and errors must not change. If the tolerance was chosen after inspecting these results, label the exercise exploratory.

## Deliverable

Return the command, quantities and units, fit direction and range, coefficients, control provenance, signed control errors, threshold and worst absolute error. State any extrapolation, unverified independence or uncertainty. If residuals suggest curvature or drift, ask for an independent saved series across the affected range rather than tuning the model on the controls.
