---
name: gltf-animation-analysis
description: Validate key times, decoded output shapes and counts for one glTF 2.0 animation channel. Use for "why are there three output elements per key?", "is my STEP timeline ordered?", "does CUBICSPLINE need both tangents?" or "my morph weight accessor has more scalars than timestamps". Requires decoded sampler data and the target path, not a raw GLB, mesh buffer or animation renderer.
---

# Check one decoded glTF animation channel

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use local, authorized exports of the user's own content or the invented channels below. Do not extract third-party assets, follow external resource links, load application code or work around format protections. Request the decoded channel from the author's exporter if necessary.

## 1. Resolve the channel before counting

1. Record the animation, channel, target node, target path and sampler. Follow the channel's `sampler` index **within that animation**; its `input` and `output` refer to accessors. Verify the declared accessor counts and types against the decoded arrays. A shared sampler must be checked against each target, not assumed compatible everywhere.
2. Require a decoded `SCALAR` float32 time stream in seconds and its matching decoded output elements, after sparse replacements and any required normalization. The [glTF 2.0 sampler specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#animations-samplers) also requires input `min` and `max`. Verify those against the first and last times in the original metadata. Do not confuse the last timestamp with the duration of a whole animation.
3. For `weights`, determine `M` from the target node's **mesh morph targets**, not the number of vertices, joints, keyframes or nonzero weights. Check the mesh primitives agree on their target count and order. Defaults can be omitted; absence of a node's `weights` array does not mean zero targets. If `M` is unknown, do not derive it from the output length and claim that same length has been validated. See [Morph Targets](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#morph-targets).

## 2. Prepare one decoded JSON object

Use [translation.json](assets/translation.json) or [weights.json](assets/weights.json) as the exact UTF-8 template. This is **not a glTF document**. The helper never decodes buffers, reads `.glb`, opens URIs or evaluates an animation. Use manageable in-memory exports with unique keys and finite numbers, not strings, booleans or nulls.

- `path`: `translation`, `scale`, `rotation` or `weights`. Extension-defined properties are outside this check.
- `times`: nonempty array of nonnegative seconds, strictly increasing at float32 precision. A first time above zero is valid. Do not sort, merge duplicates or shift keys. Two distinct decimal timestamps can map to the same float32.
- `interpolation`: `STEP`, `LINEAR` (default if omitted) or `CUBICSPLINE`. A single key is allowed for the first two modes. Cubic requires at least two keys.
- `outputs`: one array entry per **accessor element**, including tangents. Use arrays of three numbers for translation/scale, arrays of four for rotation (`x,y,z,w`), and a flat array of numbers for weights. Supply a positive integer `morph_target_count` only for weights.

## 3. Predict the count and value ranges

Let `K` be the number of key times. Apply the following rules from [Output Accessor](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#animations-samplers-output) and [Animation Channels](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#animations-channels).

| Target | One element | LINEAR or STEP | CUBICSPLINE |
| --- | --- | ---: | ---: |
| Translation or scale | VEC3 | `K` | `3K` |
| Rotation | VEC4 | `K` | `3K` |
| Weights, `M` targets | SCALAR | `K * M` | `3 * K * M` |

For vectors, count whole vectors, **not** components. Let the group size `G` be `M` for weights, 1 otherwise. A linear or step key occupies one value group of `G` elements. A cubic key stores all `G` incoming tangents, then all `G` values, then all `G` outgoing tangents. Do not interleave a triplet per morph target. The first incoming and last outgoing groups are unused but still occupy space and should be zero.

Run [gltf_animation_analysis.py](scripts/gltf_animation_analysis.py) from this skill directory using Python 3.11+ (standard library only). From another trusted directory use full paths.

```bash
python -I scripts/gltf_animation_analysis.py assets/weights.json
python -I scripts/gltf_animation_analysis.py assets/translation.json
```

Exit `0` prints a JSON report on stdout. Exit `2` gives a diagnostic on stderr with no partial result. `time_range` contains the first and last times in seconds. `first_value_range` and `last_value_range` are zero-based, half-open **element indices**, not byte offsets or time spans.

## Example and verification

For “Why are there 12 outputs for two times?”, the weights fixture has `K = 2`, `M = 2` and cubic interpolation. Expect `output_count: 12`, `elements_per_key: 6`, `time_range: [0, 1.5]`, and value ranges `[2, 4)` and `[8, 10)`. Verify the slices by hand: the weights change from `[1, 0]` to `[0, 1]`. A count of six would be short for this mesh even though it is three times the key count.

The translation control defaults to `LINEAR`. Expect three VEC3 elements, not nine, and a time range of `[0.25, 1.25]`. The last value at `[2, 3)` is `[1, 1, 0]`. Check a held-out key against the author's editor, not an interpolated frame between keys.

## Deliverable

Return the command, channel and target identity, mode, key count and timespan, grouping formula, expected versus observed elements, and a verified value slice or the first rejected condition. State what remains unknown. Correct counts cannot prove order, quaternion normalization, interpolation quality or buffer metadata. Rotation **values** should be unit quaternions; cubic derivatives are not rotations. Request original accessor metadata or a known pose before diagnosing motion.
