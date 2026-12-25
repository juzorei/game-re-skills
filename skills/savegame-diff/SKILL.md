---
name: savegame-diff
description: Compare offline JSON saves before and after one action, optionally using an idle save to separate background changes or stable IDs to distinguish changes from array reordering. Use for "diff these JSON saves", "what changed after I picked up a coin?", "match my inventory by item ID" or "filter out autosave noise with this no-action save". Not for editing saves, decoding proprietary files or comparing replay ticks.
---

# Compare JSON saves

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Work only on user-supplied, authorized, plain JSON exports or the synthetic examples below. Do not access a live process, modify saves, decode closed formats, or work around protections, DRM or licensing. If the files are not plain JSON, ask for a documented export instead.

## 1. Identify the inputs

- Get `before` (baseline), `after` (one described action from that baseline) and, if available, `--control` (the same baseline saved again **without** the action, after a similar wait). A save taken after the action is not a control.
- Confirm the build, save schema, profile, mods and export settings match. Record what the user expected to change. If the files describe different profiles or schema versions, request a comparable pair before attributing any changes.
- Use UTF-8 JSON, one document per file. A BOM is fine. Reject duplicate keys, non-finite numbers and malformed or unreadable files. Use manageable copies: the helper loads the documents in memory and may print entire changed subtrees. Keep personal values out of shared reports.
- For decimal or exponent tokens, the original decimal value must survive conversion to a float and back to text. `0.1` and `0.100` are fine. `9007199254740992.0` → `9007199254740993.0` would collapse to one float, so the second value triggers exit `2`. Ask for a fresh export using exact integers (e.g. `9007199254740993`) or strings for exact decimals. Digits already rounded by the exporter cannot be recovered.

## 2. Run the read-only comparison

Use [savegame_diff.py](scripts/savegame_diff.py) with Python 3.11+ (standard library only). The commands below use paths relative to this skill's directory. From elsewhere, pass full paths to the script and files. Do not run anything from the export directory.

```bash
python -I scripts/savegame_diff.py assets/before.json assets/after.json --control assets/idle.json
```

Replace the sample paths with the supplied files. Omit `--control` and its path for a pair. Exit `0` returns one JSON report on stdout, including when nothing changed. On exit `2`, use the stderr diagnostic to request a corrected export; do not infer results from a failed run.

### Optional: match one array by stable ID

Use `--match-by-id POINTER KEY` once, only if the exporter guarantees stable IDs. For example, compare [the original bag](assets/bag-before.json), [the pickup](assets/bag-after.json) and [the idle save](assets/bag-idle.json):

```bash
python -I scripts/savegame_diff.py assets/bag-before.json assets/bag-after.json --control assets/bag-idle.json --match-by-id /bag id
```

In Git Bash on Windows, use this form instead to prevent `/bag` from becoming a filesystem path:

```bash
MSYS2_ARG_CONV_EXCL=/ py -3.12 -I scripts/savegame_diff.py assets/bag-before.json assets/bag-after.json --control assets/bag-idle.json --match-by-id /bag id
```

- Supply a JSON Pointer to an array present in **every** input. Use `""` for a root array, `/` for a member named `""`, and canonical zero-based indices like `/players/0/bag` for any parent arrays. Keep parent positions comparable; the same token cannot be an array index in one save and an object key in another.
- Use a nonblank, literal top-level field name for `KEY`, not another pointer. Each element must be an object with a unique nonblank string or integer ID within its array. `1` and `"1"` are distinct; booleans, floats, nulls, missing and duplicate IDs are errors. Invalid input fails with exit `2`, never a positional fallback. The CLI cannot verify that IDs are stable or never reused. A changed ID looks like removal plus addition.
- Expect only `/bag/s:potion/count` (2 to 3) in `candidates`. Both `order_changes.after` and `order_changes.control` show `["potion", "rope"]` becoming `["rope", "potion"]`. No item changed in the control, so `ambiguous` and `control_changes` are empty.

## 3. Read the evidence

1. Inspect `control_used` and `control_changes` first. The latter compares **before to control**; its `after` values come from the idle save. Changes exclusive to the idle run stay here.
2. Read `ambiguous` as **before to after** differences that overlap the control at the same path, an ancestor or a descendant. Even different final values can share background activity. Do not subtract the idle delta or discard a possible action effect.
3. Read `candidates` as remaining **before to after** differences. Without a control, every observed difference is a provisional candidate, including clocks and autosave counters. An empty result only describes these exports.
4. Resolve each key as a JSON Pointer: `""` is the root, `/` separates tokens, `~1` means `/` and `~0` means `~`. An omitted `before` means added; an omitted `after` means removed. A present `null` is a value. Booleans differ from numbers; `1` and `1.0` compare equal. Fractional values use Python float precision, not exact decimal arithmetic.
5. By default, compare objects by key and arrays by zero-based position. A newly added, removed or replaced subtree appears at its own path. An insertion can shift many later indices. If identity is unclear, report positional differences only.
6. When `match_by_id` is present, read its `pointer` and `key`. Diff paths are JSON Pointers into a **projected view**, not directly into the original array. Only the selected array becomes a map keyed by `s:` plus the string ID or `i:` plus the integer ID. Apply the usual pointer escaping to each token: `/bag/s:a~1b~0/count` means the `count` of ID `"a/b~"`; `/bag/i:1` and `/bag/s:1` are different items. Look up the original item by its typed ID, not by position. Other arrays remain positional.
7. Read `order_changes` separately. Each entry (`after` or `control`) compares the baseline with that input, using `before` and `after` lists of **shared IDs only**, in their original types. Only changed relative orders appear. Additions and removals alone are not reorders. A reorder alone never makes a field ambiguous.

## Example and verification

For “I picked up one coin; which field changed?”, run the example above on [before](assets/before.json), [after](assets/after.json) and [idle](assets/idle.json). Expect this answer:

> Candidate: `/player/coins` went from 7 to 8 and stayed at 7 in the control. `/elapsed` went from 30 to 35, but reached 36 without the pickup, so it is ambiguous. This is consistent with a coin counter, not proof of its purpose.

Verify the grouping by rerunning without the control: both paths should now be candidates. Compare the baseline to itself and expect empty `candidates` and `ambiguous`. For real files, check reported values against the source paths and ask for a second independent action/control pair, ideally with a different known pickup count. Report whether the candidate follows that count. If unavailable, label the inference unverified.

## Deliverable

Return the reproducible command and a concise before/after path table grouped into candidates and ambiguous changes. State the action, comparability assumptions, use or absence of a control, relevant control-only changes and verification results. Include unresolved array identity, other confounders and the next discriminating observation. Do not claim causality, a complete save schema or a safe edit from a diff.
