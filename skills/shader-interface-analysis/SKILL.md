---
name: shader-interface-analysis
description: Compare the vertex outputs and fragment inputs of the user's own Vulkan shader pair using a published reflection table. Use for "why does this stage interface fail to link?", "does location 1 carry a vec3 or vec4?" or "are my varying names the problem?". Diagnose missing producers, component overlaps and type mismatches, not vertex-buffer packing, resource bindings or pixel history.
---

# Check a reflected vertex-to-fragment interface

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Work from the author's published reflection table for their **own** shaders, or the synthetic fixture. Do not extract binaries, decompile a program, attach to a renderer, invoke supplied tools or recover protected material. Ask for the compiler's decoded interface listing if it is missing.

## 1. Establish which interfaces meet

1. Record the API, shader build, entry points, defines, variants and relevant enabled device features. Require a direct vertex-to-fragment edge with no intervening tessellation or geometry stage. Compare actual compiled interfaces, not guessed source declarations or two unrelated variants.
2. Use the narrow Vulkan subset below: standalone, non-built-in, 32-bit scalar/vector user variables, ordinary monolithic pipeline, exact type matching. Exclude matrices, arrays, blocks, structures, 16/64-bit types and feature-specific matching. Do not flatten an aggregate to make a row fit. A vertex **input** is a different interface; descriptor set/binding numbers and fragment color outputs are not varying locations.
3. Confirm the table covers both stages, including any variables removed or renamed by compilation. Require at least one entry per side for this check. If a stage legitimately declares no user variables or a listing is partial, inspect the declared interface separately; do not invent a row. Use the [Vulkan interface matching rules](https://docs.vulkan.org/spec/latest/chapters/interfaces.html#interfaces-iointerfaces-matching) for the actual target environment. Do not apply this comparison to HLSL semantic names or OpenGL linking by name.

## 2. Normalize the reflection, not the shader

Copy the published rows into the [reflection.csv](assets/reflection.csv) template. This is a **decoded** UTF-8 CSV with an exact header, not compiler bytecode, a SPIR-V reader or a universal reflection format.

| Column | Convention |
| --- | --- |
| `stage` | `vert_out` for producer declarations; `frag_in` for consumer declarations. |
| `location` | Nonnegative decimal `Location` decoration. Device limits still apply. |
| `component` | First component at this location, 0 through 3. Use 0 if `Component` is absent. |
| `scalar` | `f32`, `i32` or `u32`. Preserve signedness, even if both sides use the same number of bits. |
| `lanes` | 1 for a scalar, 2 through 4 for a vector. Require `component + lanes <= 4`. |
| `name` | Optional debug label; leave the cell empty if stripped. Not a matching key. |

Use the [location assignment and component rules](https://docs.vulkan.org/spec/latest/chapters/interfaces.html#interfaces-iointerfaces-locations) to check the transcription. Within a stage each declaration occupies `[component, component + lanes)` at one location. Adjacent ranges can be disjoint; an overlap is ambiguous even if the starting components differ. Do not combine two separate declarations to mimic a larger vector.

## 3. Run and interpret the comparison

Run [shader_interface_analysis.py](scripts/shader_interface_analysis.py) from this skill directory with Python 3.11+ (standard library only). Use absolute paths from another trusted directory.

```bash
python -I scripts/shader_interface_analysis.py assets/reflection.csv
```

Exit `0` returns JSON on stdout even if `compatible` is false. Exit `2` reports an unusable or unsupported table on stderr without partial output. Check `slots` in numeric `(location, component)` order:

- `match`: same starting slot, scalar kind and width. Matching names are unnecessary.
- `missing_output`: no declaration starts at the consumer's slot. Check the variant and the producer's actual location.
- `type_mismatch`: the slot exists on both sides but the scalar kind or width differs. With Vulkan `maintenance4` enabled, a wider **output vector** can match a narrower **input vector** of the same component type. This strict helper does not apply the exception; it does not justify a narrower output feeding a wider input.
- `unused_output`: there is no consumer at that starting slot. This alone does not make the interface incompatible.

`compatible` covers only these slot and type checks. Verify decorations, interpolation requirements (including flat integer inputs), feature rules, resource compatibility and any library-specific constraints separately. Matching declarations do not prove a producer wrote a defined value on every path or that a pipeline will render correctly.

## Example and verification

For “The two `objectID` names match; why does my pair fail?”, run the command. Expect `compatible: false`. Location `0.0` matches despite `texCoord` versus `uv`. At `1.0`, the vertex `f32x3` cannot supply the fragment `f32x4`. At `2.0` the vertex `u32x1` is unused; the fragment requests it at `3.0`, where no output starts.

Verify the four slot keys independently against the original reflection. For a control, ask the author for a build with matching `f32x4` declarations at `1.0` and both IDs at `2.0`. Predict three matches and no unused output for that interface. A name-only change cannot fix either discrepancy. If only one stage or a different variant is available, state that a link diagnosis is not established.

## Deliverable

Return the command, build and feature assumptions, then a table of slot, producer type, consumer type, status and source row. Distinguish broken requirements from unused outputs and unsupported rules. Include the smallest discriminating compiler or pipeline validation result needed next.
