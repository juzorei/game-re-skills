---
name: skin-weight-validation
description: Audit exported glTF JOINTS_n and WEIGHTS_n lanes across all sets per vertex. Use for out-of-palette indices, repeated influences, zero totals or UNORM weights that fail to sum to 255 or 65535. Not for morph animation or bone retargeting.
---

# Check a primitive's joint palette and influence totals

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only authorized local decoded exports. Do not load a GLB, follow buffer URIs, execute inputs or connect to an engine. Record mesh, primitive, instantiating node and skin indices: the same mesh under another skin may address another palette.

## Prepare one primitive and skin

Refer to [glTF 2.0 Skins](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#skins) and [Meshes](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#meshes). Native primitive attributes are **accessor indices**. [sleeve.json](assets/sleeve.json) is instead a local UTF-8 JSON projection of their decoded lanes, at most 2 MiB. It does not contain buffer offsets or accessor definitions.

1. Verify all paired VEC4 accessor counts agree with `POSITION.count`. Require unsigned byte/short **unnormalized** joint indices. Use the already exported values after sparse replacement, in original vertex order. Do not infer missing rows or pad missing sets.
2. Copy `skins[skin].joints` to `joints` unchanged: 1–65536 unique nonnegative node IDs. Each JOINTS lane indexes this list, not the scene node array. Use 0-based row and lane numbers. Keep every lane including those with zero weight.
3. Supply 1–10000 `vertices` with identical, consecutive `JOINTS_0`, `WEIGHTS_0` … pairs (1–8 sets here). Choose one `weightEncoding` for the export: `UNORM8` and `UNORM16` require **raw integers before normalization** for normalized accessors; `FLOAT` takes decoded finite values. Do not reconstruct integers by rounding display percentages. Mixed encodings require a different transcription.
4. For integer weights, require exactly 255 or 65535 across all sets together. For float exports this helper uses an absolute sum tolerance of `1e-5` around one, a review policy rather than a glTF constant. Check each weight separately for `[0,1]` in float mode. Range failures can cancel in the sum.

## Reproduce the second-set finding

Run the [helper](scripts/skin_weight_validation.py) from this directory with Python 3.11+ (standard library).

```bash
python -I -B scripts/skin_weight_validation.py assets/sleeve.json
```

Exit 0 prints a single JSON report even when vertices need attention. Bad structure, unsupported encodings and values outside the raw component representation produce exit 2 with stderr only. Use another profile path to repeat.

- Vertex 0 has five positive lanes. `80 + 70 + 60 + 40 = 250`; the second set adds 5 for 255. `JOINTS_1[0] = 4` resolves to node 31. Zero padding does not create repeated positive influences.
- Vertex 1 has `120 + 60 + 40 + 20 + 10 + 4 = 254`. Palette index 1 (node 18) occurs twice with positive weight. `JOINTS_1[1] = 9` exceeds the five-entry palette. Expect `affected_vertices = [1]`, `duplicate_joints = [1]`, and issues `joint_range`, `duplicate_joint`, `sum`. `active` counts positive lanes, not distinct or usable joints.
- A zero-weight out-of-range index is still reported for review. An all-zero row yields `zero_total` as well as `sum`. Findings do not rewrite, clamp or renormalize the asset.

## Independent control and decision

Cross-check the flagged row by regrouping an independently exported influence list by node: vertex 1 contributes 120 to node 10, 70 to node 18, 40 to node 22 and 20 to node 29; 4 remains unresolved. Compare this separate total of 250 assigned units to the raw 254. Never redistribute the unresolved lane silently.

Substitute [cuff.json](assets/cuff.json). Vertex 0 is within float tolerance, vertex 1 is all zero and vertex 2 sums to one but contains `-0.2` and `1.2`. Expect `[1,2]` affected. Return the primitive/skin identity, row, lane, encoding, total, node lookup and checks. Without matching bind matrices, pose and deformation observations, do not claim that these findings explain a visible seam or that the rig is correct.
