---
name: replay-desync
description: Locate the earliest observed state difference at a shared simulation tick in two offline replay CSV exports. Trace mismatch intervals and the first subsequent match of the selected field. Use for "where did my replays desync?", "compare these tick and state_hash logs", "find the first divergent tick", "did the states match again?" or "is this a dropped sample or a state mismatch?" when per-tick CSV data is available. Not for network debugging, live capture or decoding proprietary replay formats.
---

# Locate an observed replay difference

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only authorized plain CSV exports supplied by the user or the synthetic examples below. Do not access live processes, capture traffic, open closed formats or work around protections, DRM or licensing. Request a documented offline export if necessary.

## 1. Establish comparability

- Get two UTF-8 comma-separated files, `left` and `right`, each with a header, a `tick` column and the same stable state column (`state` by default). Ask which field is authoritative; use `--field state_hash` if that is the actual column. Do not use a clock, render frame, random ID or `tick` itself as state.
- Check the starting snapshot, seed, replay inputs, build, mods, rules and simulation settings. Confirm that tick origin, rate, reset behavior and sampling phase (before or after each step) agree. For exported digests, confirm identical fields, ordering, normalization and digest version. The script cannot establish these facts from column names.
- If one run restarted or the tick axes or state encodings differ, request aligned exports of the same segment. Do not shift rows until they match. For intentional build comparisons, record the controlled difference; unknown setup details limit conclusions to the literal CSV values.

## 2. Compare the exports

Run [replay_desync.py](scripts/replay_desync.py) using Python 3.11+ (standard library only). Use paths relative to this skill as shown, or full paths from another trusted directory. Do not run code from a replay directory.

```bash
python -I scripts/replay_desync.py assets/left.csv assets/right.csv
```

Replace the files with the user exports and append `--field COLUMN` if needed. The helper reads both files in memory, validates them completely and compares the selected strings exactly, including case, whitespace and leading zeros. Other columns need not have the same order and are not compared.

Require unique nonblank header names, at least one data row, consistent widths and a nonblank state on every row. Ticks must be nonnegative ASCII decimal integers, strictly increasing per file: `01` and `1` name the same tick. Do not sort, deduplicate or fill holes. On exit `2`, use the stderr diagnostic to request a corrected file. Exit `0` means a JSON report on stdout, not a promise of agreement.

## 3. Interpret the report

1. Read `window` as the inclusive span from the earliest to the latest tick present in either file. Inspect `missing_ranges.left` and `.right` within it. Each pair is inclusive. Gaps include unmatched starts and tails, ticks missing from both files and intentional sampling intervals. Missing data is not a state difference.
2. Check `common_ticks`. Zero means **no comparable observations**. Otherwise, a null `first_observed_difference` means “no difference observed at the shared ticks,” not identical runs.
3. For a difference, quote the tick and both values. `last_match_before` is the latest matching shared tick before it, or null if none. With no difference it is the last shared match. Later agreement does not erase an earlier observation.
4. If `earlier_gap` is true, explicitly state that a difference could have occurred sooner. If false, the prefix is complete **only within the reported window**. It says nothing about earlier unrecorded history. The flag is null without a mismatch. Never call the observed tick the cause of a desync or a proven first divergence of the entire simulation.

### Check whether the selected field matched again

Add `--details` to inspect the full comparison, keeping `--field COLUMN` if needed:

```bash
python -I scripts/replay_desync.py assets/left.csv assets/right.csv --details
```

This adds only a top-level `details` object. Without the flag, the original JSON is unchanged.

- `mismatched_common_ticks` counts shared ticks where the selected strings differ. Compare it with `common_ticks`, not the window length.
- `mismatch_ranges` lists inclusive `[first, last]` pairs of consecutive mismatching tick numbers. A match or a tick missing from either or both exports breaks the run. Sparse gaps stay compressed: mismatches at 2 and 9 with nothing between them yield `[[2, 2], [9, 9]]`.
- `first_match_after` is the first shared tick **after the earliest mismatch** where the selected field matches. It is null if there was no mismatch or no later observed match. A gap is not evidence of agreement. If a match follows a gap, quote only the observed tick; do not infer when the field started matching or that the entire simulation recovered.

## Example and verification

For “Did the missing sample cause a desync?”, run the command above on [left](assets/left.csv) and [right](assets/right.csv). Expect this answer:

> The two shared ticks are 40 and 42. State matches at 40 (`A0`). The earliest observed mismatch is at 42 (`A2` vs `B2`). The right export lacks tick 41, so we cannot tell whether the states already differed then. The gap itself is not a mismatch or evidence of a cause.

With `--details`, expect one mismatch, `[[42, 42]]` and no later observed match. Verify by locating both shared ticks in the source rows, not by comparing line numbers. Compare the left example with itself: expect three shared ticks, no gaps and a null difference. For a real gap, request a denser export covering the missing interval and the preceding match. If available, compare a second stable field separately to narrow the affected state. A matching digest alone does not establish full simulation equality.

### Same first difference, different outcomes

Read each letter as the selected field at ticks 0 through 3. Both comparisons first differ at tick 1 (`B` vs `X`). The [CLI test](tests/test_replay_details.py) reproduces the distinction:

| Left vs right | `mismatched_common_ticks` | `mismatch_ranges` | `first_match_after` |
|---|---:|---|---:|
| `ABCD` vs `AXCD` | 1 | `[[1, 1]]` | `2` |
| `ABCD` vs `AXYZ` | 3 | `[[1, 3]]` | `null` |

In the first pair the field matches again at tick 2 (`C`). In the second, it differs through the last sample; nothing is known about tick 4.

## Deliverable

Return the command, state field, setup assumptions, tick window, shared count and missing ranges by side. Give the last preceding match and earliest observed difference with both values, or explicitly report no overlap or no observed mismatch. With `--details`, include the mismatch count, intervals and first later field match, if any. State what was verified, whether earlier gaps limit the result, and the smallest additional export needed to test the remaining uncertainty.
