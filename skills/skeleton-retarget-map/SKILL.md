---
name: skeleton-retarget-map
description: Review a proposed one-to-one bone map between two exported rig hierarchies. Use when a hand maps to the wrong branch, a twist bone changes parent depth, or duplicate names obscure unmapped joints. Checks mapped ancestry, not weights, pose solving or animation playback.
---

# Check retarget pairs against mapped ancestry

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only authorized local hierarchy exports and a proposed correspondence list. Do not execute assets, connect to a DCC tool or engine, or modify either rig. Keep rig revisions, skeleton roots and namespaces with the report. Require an existing candidate mapping; never infer laterality from a suffix alone.

## Build the two forests

Use [glTF 2.0 node hierarchy](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#nodes-and-hierarchy) and [skin joints](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#skins) as the reference when the source is glTF. Its `nodes[].children` point downwards; `skin.joints` order is not a parent chain. **glTF does not define this retarget map.** [hands.json](assets/hands.json) is a local review profile under 2 MiB, in UTF-8 JSON.

1. Invert the exported child lists once per rig, preserving intermediate helpers even if not skin joints. Stop on multiple parents rather than picking one. Include all ancestors to the declared roots; reserve `null` for an actual root, not an omitted parent.
2. Give `source` and `target` 1–2048 nodes apiece. Each record has unique unsigned 32-bit `id`, printable `name` (1–128 characters) and `parent` ID or null. Node IDs need not be dense or shared between rigs. Repeated names are reported but do not override IDs.
3. Supply nonempty `pairs` as `[sourceId,targetId]` in the direction under review. Both endpoints must exist and each may appear only once on its side. Do not force a chain-distribution or many-to-one retargeter into this one-to-one test.
4. For each pair, walk **strict** parents on each side to the nearest mapped ancestor, skipping unmapped nodes. Compare the mapped source ancestor with the actual target ancestor. Two absent anchors agree only at this structural level. Log skipped IDs from child toward root, even on a mismatch. A bridge is evidence, not a failure by itself.

## Reproduce a branch mismatch

Run the [helper](scripts/skeleton_retarget_map.py) from this directory with Python 3.11+ (standard library).

```bash
python -I -B scripts/skeleton_retarget_map.py assets/hands.json
```

Exit 0 prints a single JSON report, including structural mismatches. Malformed graphs, cycles anywhere in the forest or ambiguous pairs give exit 2 and stderr only. Substitute another local profile path to repeat.

- Trace source `2 → 1 → 0` and target `15 → 14 → 10`. Pair `1 → 11` predicts target anchor 11 for source 2, but the proposed pair `2 → 15` reaches 14 first. Expect one mismatch with `source_anchor = 1`, `expected_target_anchor = 11`, `actual_target_anchor = 14`.
- The source socket 4 is unmapped and targets 12 and 13 are unused. List these separately: unmapped helpers can be intentional. Do not silently replace 15 with a similarly named target.

## Challenge the map

Independently scan the target's original child lists: 14 owns 15, while 11 owns 12 and 12 owns 13. Check a separately supplied candidate [twist.json](assets/twist.json) by replacing the argument. It pairs `2 → 13`; the nearest mapped ancestor is now 11, `mismatches` is empty and `bridges[0].target_skipped = [12]`. This isolates the effect of the extra twist node.

Return the rig IDs, pair direction, first divergent paths, skipped nodes, coverage gaps and an independent control. A symmetric left/right swap of complete branches can preserve every anchor. Require independent anatomical labels or rest-pose landmarks to resolve that case. A clean topology check cannot establish handedness, joint axes, bind pose, scale, motion quality or suitability for a particular retargeter.
