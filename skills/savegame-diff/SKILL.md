---
name: savegame-diff
description: Compare two offline JSON save exports before and after one action, optionally using an idle save to separate background changes from candidate paths. Use for "diff these JSON saves", "what changed after I picked up a coin?", "which save field tracks this quest?" or "filter out autosave noise with this no-action save". Not for editing saves, decoding proprietary files or comparing replay ticks.
---

# Compare JSON saves

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Work only on user-supplied, authorized, plain JSON exports or the synthetic examples below. Do not access a live process, modify saves, decode closed formats, or work around protections, DRM or licensing. If the files are not plain JSON, ask for a documented export instead.

## 1. Identify the inputs

- Get `before` (baseline), `after` (one described action from that baseline) and, if available, `--control` (the same baseline saved again **without** the action, after a similar wait). A save taken after the action is not a control.
- Confirm the build, save schema, profile, mods and export settings match. Record what the user expected to change. If the files describe different profiles or schema versions, request a comparable pair before attributing any changes.
- Use UTF-8 JSON, one document per file. A BOM is fine. Reject duplicate keys, non-finite numbers and malformed or unreadable files. Use manageable copies: the helper loads the documents in memory and may print entire changed subtrees. Keep personal values out of shared reports.

## 2. Run the read-only comparison

Use [savegame_diff.py](scripts/savegame_diff.py) with Python 3.11+ (standard library only). The commands below use paths relative to this skill's directory. From elsewhere, pass full paths to the script and files. Do not run anything from the export directory.

```bash
python -I scripts/savegame_diff.py assets/before.json assets/after.json --control assets/idle.json
```

Replace the sample paths with the supplied files. Omit `--control` and its path for a pair. Exit `0` returns one JSON report on stdout, including when nothing changed. On exit `2`, use the stderr diagnostic to request a corrected export; do not infer results from a failed run.

## 3. Read the evidence

1. Inspect `control_used` and `control_changes` first. The latter compares **before to control**; its `after` values come from the idle save. Changes exclusive to the idle run stay here.
2. Read `ambiguous` as **before to after** differences that overlap the control at the same path, an ancestor or a descendant. Even different final values can share background activity. Do not subtract the idle delta or discard a possible action effect.
3. Read `candidates` as remaining **before to after** differences. Without a control, every observed difference is a provisional candidate, including clocks and autosave counters. An empty result only describes these exports.
4. Resolve each key as a JSON Pointer: `""` is the root, `/` separates tokens, `~1` means `/` and `~0` means `~`. An omitted `before` means added; an omitted `after` means removed. A present `null` is a value. Booleans differ from numbers; `1` and `1.0` compare equal. Fractional values use Python float precision, not exact decimal arithmetic.
5. Compare objects by key and arrays by zero-based position. A newly added, removed or replaced subtree appears at its own path. An insertion can shift many later indices. Check stable item IDs in the originals before interpreting `/bag/2/count` as a change to one item. If identity is unclear, report positional differences only.

## Example and verification

For “I picked up one coin; which field changed?”, run the example above on [before](assets/before.json), [after](assets/after.json) and [idle](assets/idle.json). Expect this answer:

> Candidate: `/player/coins` went from 7 to 8 and stayed at 7 in the control. `/elapsed` went from 30 to 35, but reached 36 without the pickup, so it is ambiguous. This is consistent with a coin counter, not proof of its purpose.

Verify the grouping by rerunning without the control: both paths should now be candidates. Compare the baseline to itself and expect empty `candidates` and `ambiguous`. For real files, check reported values against the source paths and ask for a second independent action/control pair, ideally with a different known pickup count. Report whether the candidate follows that count. If unavailable, label the inference unverified.

## Deliverable

Return the reproducible command and a concise before/after path table grouped into candidates and ambiguous changes. State the action, comparability assumptions, use or absence of a control, relevant control-only changes and verification results. Include unresolved array identity, other confounders and the next discriminating observation. Do not claim causality, a complete save schema or a safe edit from a diff.
