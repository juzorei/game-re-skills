---
name: logic-analyzer-traces
description: Measure pulse durations and rising-edge periods from a saved single-channel logic analyzer export for the user's own teaching circuit. Use for "how long is this high pulse?", "what frequency do these edge times support?" or "is one sample enough to measure this pulse?". Requires an identified time base, not decoded bus frames, analog waveform fitting or a live analyzer.
---

# Measure transitions in an offline digital trace

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only saved, non-sensitive timing exports from the user's own educational signal source or the supplied synthetic trace. Do not contact instruments, collect third-party traffic, infer secrets or investigate protections. This is a timing worksheet, not a device controller or protocol decoder.

## 1. Establish the time base

- Ask for the channel, initial state, actual uniform sample rate `Fs` in samples per second, trigger position, export time units and any filtering, resampling, clock changes or missing regions. A sample rate is not a signal frequency. Do not estimate `Fs` from the edges themselves.
- Prefer integer sample indices. If the source contains timestamps in seconds, subtract the known window origin and multiply by the documented `Fs`. Require a unique mapping to the original sample grid at the export's stated precision. If rounding hides the index or the time base varies, do not force timestamps through this helper. Report elapsed times only where the source supports them.
- A transition records the **new** level. The first row describes the state at the start of the window, not an observed edge. See Saleae's [measurement documentation](https://docs.saleae.com/llms-extensions.txt), section “Process Digital Measurements”, for this distinction. Compare the actual export convention before adapting the template.

## 2. Check the edge list

Use the normalized [edges.csv](assets/edges.csv) template: UTF-8 CSV with header `sample,level`. Require `0,0` or `0,1` as the baseline. Every following sample is a strictly increasing unsigned decimal index, and the new level must alternate between `0` and `1`. Use a positive integer rate; indices and rate are limited to 19 digits. The file is a list of changes, not one row per sampled instant. Never silently sort duplicate indices, fill holes or delete narrow pulses.

Run [logic_analyzer_traces.py](scripts/logic_analyzer_traces.py) with Python 3.11+ (standard library only) from this skill directory. Use full paths from another trusted directory. Use manageable exports: each complete interval appears in the result.

```bash
python -I scripts/logic_analyzer_traces.py assets/edges.csv --sample-hz 1000000
```

Exit `0` returns one JSON report on stdout. Exit `2` returns a stderr diagnostic without a partial measurement. The script reads the supplied CSV only. It does not read native analyzer files, infer missing edges or decode data values.

## 3. Interpret resolution before reporting a rate

1. Read `sample_period_s` as `1 / Fs`. A complete interval `[start, end)` occupies `end - start` samples at the level immediately after the start edge. Divide by `Fs` for seconds. Exclude both the initial partial level and the open-ended final level. The absence of a transition is not a zero-width pulse.
2. Use successive **rising** edges for periods, not adjacent edges of opposite polarity. `mean_cycle_hz` is complete cycles divided by elapsed time between the first and last observed rise. With fewer than two rises it is `null`, not zero. Inspect `rising_periods_samples` before describing a signal as periodic; an average can hide jitter or missed transitions.
3. Flag `one_sample_intervals`. In the ideal uniform sampling model each edge is localized to a sample bin, so a measured width can differ from the true width by up to roughly one sample period. This is not a calibrated uncertainty budget. Shorter transitions can disappear entirely, and filtering, threshold choice or clock errors can dominate. Even several samples per cycle cannot prove the absence of narrow unobserved pulses.

## Example and verification

For “Is this a 100 kHz signal or a 1 MHz signal?”, use the command above. Expect five edges, a 1 microsecond sample period and four complete intervals. The high intervals last 3 and 4 microseconds; the lows last 7 and 6 microseconds. No complete interval lasts just one sample.

Verify that rises at 3, 13 and 23 give `[10, 10]` samples per cycle. Two cycles over 20 microseconds give `mean_cycle_hz: 100000`. High duty fractions differ (30% and 40%). The initial three low samples are not a complete low pulse. A window ending after the first fall would give a high width but no rising-to-rising frequency.

## Deliverable

Return the command, channel and time-base provenance, complete widths by polarity, period list, mean rate or insufficient evidence, and the resolution limit. Verify at least one interval by subtracting the original timestamps. For an ambiguous one-sample feature, ask for an already available higher-resolution export of the same controlled signal; do not claim a glitch, a lost bit or a physical cause from one interval.
