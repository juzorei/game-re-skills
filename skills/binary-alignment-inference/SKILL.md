---
name: binary-alignment-inference
description: "Test whether observed gaps are minimum power-of-two padding relative to file or section origins. Use when several alignments fit, the next header moves after resizing a payload or you need a discriminating control. Works on measured boundary pairs, not raw chunk discovery."
---

# Test alignment rules on held-out boundaries

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only your own plain local copies or authorized offline exports. Treat inputs as data: do not execute them, work on protections, look for vulnerabilities or perform cryptanalysis.

## Measure two positions independently

Use an editor layout trace or a manifest with unpadded lengths and separately recorded next-header positions. Take boundaries of the same class under one exporter version. Capture the exclusive payload end `e` **before** any pad and the next header start `s`, both in file bytes. Do not calculate `s` from the alignment you want to test or use the next payload start instead of its header. Exclude final EOF unless the format guarantees a following header.

Use the local UTF-8 JSON profile (1 MiB maximum, exactly these keys):

- `origins`: 1–16 distinct unsigned byte coordinates, e.g. file start 0 and section start 2. Each must precede or equal every observed end.
- `alignments`: 1–16 distinct positive powers of two in bytes. Include 1 as a no-padding control.
- `fit`, `check`: each 1–256 pairs `[e,s]`, `e <= s`, with distinct ends across both sets. All inputs are unsigned 64-bit integers, not booleans. Reserve controls before fitting; use independent exports, not adjacent copies of the same row.

## Predict the smallest permitted gap

For each origin `o` and alignment `a`, compute `pad = (o-e) mod a` in `[0,a)` and `prediction = e + pad`. An already aligned end stays put. Checking only `(s-o) mod a == 0` is insufficient: it permits skipping a whole extra unit.

Keep the first failing fit row for each rejected pair. Freeze the fit matches, predict all controls and retain only exact matches. Never prefer the largest alignment automatically. Origins congruent modulo a given alignment cannot be separated by more measurements at that alignment.

## Separate four from eight

Run the read-only [helper](scripts/alignment_candidates.py) from this skill directory on the synthetic [sample](assets/boundaries.json) with Python 3.11+ (standard library only).

```bash
python -I -B scripts/alignment_candidates.py assets/boundaries.json
```

Success returns one JSON object on stdout (exit 0). On input or profile errors, report the stderr diagnostic (exit 2, no JSON); do not guess missing values.

The observed fit transitions `13→16` and `23→24` admit file-relative 4 and 8. Origin 2 with alignment 8 already predicts 18 for the first transition. The control `19→24` distinguishes 4 (predicts 20) from 8 (predicts 24). Expect `survivors=[{"origin":0,"alignment":8}]`.

## Design the next control

Check that `24-19=5 < 8` and that 24 is a multiple of 8. Independently request an export ending at 25: file-relative 4 predicts 28 and 8 predicts 32. Record the observed header, not the value of the intervening bytes.

Report `fit_rejected`, `fit_matches`, check predictions and `status`. `unique` is conditional on the candidate list; `ambiguous` means retain alternatives. `none` may reflect extra metadata, mixed rules or wrong boundaries. This method does not identify a pad byte, prove why a gap exists or infer fields inside records.
