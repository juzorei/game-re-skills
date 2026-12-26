---
name: fixed-point-calibration
description: "Test signed two\u2019s-complement versus unsigned fixed-point fields and candidate fractional bit counts against known raw words and editor readings. Use for Q-format ambiguity, high-bit values or exact tolerance checks, not arbitrary sensor gain or coordinate fitting."
---

# Calibrate the binary point without fitting a free gain

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only your own plain local copies or authorized offline exports. Treat inputs as data: do not execute them, work on protections, look for vulnerabilities or perform cryptanalysis.

## Pin the units and observations

Start with an exporter field definition, a fixed word width and independently recorded values in one physical unit. Resolve byte order and bit extraction first. Supply raw **unsigned bit patterns**, even for negative readings. Record display precision before selecting a tolerance. Do not estimate a free offset or gain: the only allowed scales are exact powers of two through zero.

Use a UTF-8 JSON object (up to 1 MiB) with exactly these fields:

- `width`: word bits from 1 through 64; `fractions`: a nonempty list of distinct candidate bit counts `f` in `0..width`.
- `tolerance`: nonnegative absolute tolerance in the displayed unit. Write it and all readings as decimal strings with optional leading minus, 1–24 whole digits, optionally a point and 1–32 fractional digits. Avoid floating inputs, exponents and thousands separators.
- `fit` and `check`: 1–256 pairs `[word,"reading"]` each. Words are distinct integers across the whole file, in `0..2^width-1`. Hold out at least one high-bit word when checking signedness.

## Compare discrete interpretations

1. For unsigned, keep `u`. For signed two's complement, use `u - 2^width` when `u >= 2^(width-1)` and otherwise keep `u`.
2. Divide the interpreted integer by `2^f` to predict the reading. Record `width`, `signed` and `fraction_bits` explicitly: conventions for counting the sign bit in a Q label differ.
3. Require every absolute fit error to be at most the stated tolerance. Freeze these candidates. For each control compute `residual = observed - predicted` using exact finite decimal arithmetic. Reject a candidate if any residual exceeds tolerance in magnitude. Never relax tolerance after seeing the control.

## Check the sign independently

Run the read-only [helper](scripts/fixed_word_scale.py) from this skill directory on the synthetic [sample](assets/observations.json) with Python 3.11+ (standard library only).

```bash
python -I -B scripts/fixed_word_scale.py assets/observations.json
```

Success returns one JSON object on stdout (exit 0). On input or profile errors, report the stderr diagnostic (exit 2, no JSON); do not guess missing values.

For 16-bit words 384 and 128, the readings 1.5 and 0.5 admit both signs with eight fractional bits. The reserved `65472` (`0xffc0`) predicts unsigned 255.75 or signed `-64/256 = -0.25`. Expect residuals `-256` and `0`, so only signed with `fraction_bits=8` survives. Reverse-check the control: `-0.25 × 256 + 65536 = 65472` exactly. Ask for an unused one-step editor change; the predicted step is `1/256`.

## Report ambiguity

Return the tested widths, units, tolerance, `fit_matches`, decimal-string predictions and signed residuals, `survivors` and `status`. Low-half words alone cannot establish sign. `none` is evidence against this candidate set, not a license to add a bias. Neither a unique match nor an exact reverse calculation establishes rounding, saturation, overflow behavior or byte order.
