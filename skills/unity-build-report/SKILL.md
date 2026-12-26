---
name: unity-build-report
description: "Compare two Unity player BuildReport exports offline. Attribute file growth, additions, removals and role transfers, then reconcile listed bytes with BuildSummary.totalSize. Use for “why did my player grow?” with file lists, not Addressables packing or runtime memory."
---

# Reconcile Unity player build size changes

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only authorized exports from the user's own project. Do not open an editor, inspect a player binary or read any path contained in a report. For duplicate implicit assets within one content build, use `unity-addressables-analysis` instead.

## Establish comparable evidence

1. Record the build IDs, Unity patch, platform, build options, backend, compression, clean/incremental mode and output-root convention. Require successful builds with the same selection and file-list coverage. A reused profile label alone is not proof.
2. Use the Unity 2022.3 [BuildReport.GetFiles](https://docs.unity3d.com/2022.3/Documentation/ScriptReference/Build.Reporting.BuildReport.GetFiles.html), [BuildFile](https://docs.unity3d.com/2022.3/Documentation/ScriptReference/Build.Reporting.BuildFile.html) and [BuildSummary.totalSize](https://docs.unity3d.com/2022.3/Documentation/ScriptReference/Build.Reporting.BuildSummary-totalSize.html) definitions. Preserve reported `role` strings, including unfamiliar ones. Do not add nested packed-asset sizes to their container files.
3. Project each report into the **synthetic interchange schema** in [p41.json](assets/p41.json) and [p42.json](assets/p42.json). These invented snapshots are not Unity's binary report or a native JSON contract. Supply `unity`, `platform`, `profile`, `build`, summary `totalSize` and `files` containing only `path`, `role`, `size`. Both size fields are unsigned integer bytes.
4. Remove only the verified build root; use unique, exact-case slash-relative paths without dot segments. Keep different directories distinct. Stop for duplicate rows, incompatible profiles, rounded display units or unknown output-root mapping; do not match by basename.

## Reproduce the file ledger

From this skill folder, use Python 3.11+ (standard library only).

```sh
python -I -B scripts/compare_player_files.py assets/p41.json assets/p42.json
```

The helper only reads the named UTF-8 inputs. Success writes one JSON report to stdout (exit 0); malformed or unsupported input writes a diagnostic to stderr only (exit 2).

Read deltas as **p42 minus p41**. Join files by path, treating only an absent row as zero for subtraction. A role transfer at constant size changes both role buckets, not the file total. Review `changes` in descending absolute byte difference, breaking ties by path. A move without stable identity remains a removal plus an addition.

- `Harbor_Data/data.unity3d` grew from 700 to 900 bytes. `intro.webm` added 150; removing `old.bin` subtracts 50. The executable did not change in the reported fields.
- `role_deltas.PackedAssets` is **200**; `StreamingAsset` contributes **100**. Listed bytes move from 1,000 to 1,300. `summary_delta` and `file_delta` both equal 300.
- Calculate each signed gap as summary minus listed bytes: `1100 - 1000 = 100` and `1400 - 1300 = 100`. Preserve negative gaps too. A gap is not a named file or an automatic error.

## Independent control and handoff

Check `sum(role deltas) + gap_after - gap_before = summary_delta` against the two original summaries, not a total reconstructed from the same rows. Cross-check the largest path against a separate, same-build output inventory if available. As a negative control, transfer only the 250-byte executable to a different role on a scratch copy: role deltas should move by opposite amounts without altering the overall delta.

Return the build pair, options held constant, signed file and role ledger, both gaps and the first unresolved discrepancy. If coverage differs, report only the observed rows. These figures cannot establish download size, installed footprint, a particular source asset's responsibility or the cause of repacking.
