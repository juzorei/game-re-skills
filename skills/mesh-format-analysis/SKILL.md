---
name: mesh-format-analysis
description: Check a proposed position stride and offset, index range and local-space bounds in exported vertex and index buffers. Use for "are the vertices really 16 bytes apart?", "why does my indexed triangle list extend past the mesh?" or "which index points outside my vertex buffer?". Requires a known export layout, not a proprietary container, shader-stage interface or decoded animation.
---

# Check an exported mesh layout

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Work only with authorized local geometry exports or the synthetic buffers below. Do not acquire geometry from another program, access process memory, open proprietary containers or work around asset protections. Ask for a documented export from the user's own toolchain.

## 1. Write down the layout hypothesis

Ask for the draw topology, selected index span, vertex binding, byte order, position format and units, stride, in-record position offset, index width and any base vertex. Record the expected vertex count and a known point or local bounding box independently of the bytes. Do not choose a stride solely because it divides the file size.

The helper reads **raw exported bytes** or an ASCII hex transcription of those same bytes, not a list of decoded positions. Require:

- A headerless vertex stream starting at the first record with a fixed positive stride, including all trailing record padding. Positions are exactly three consecutive little-endian float32 values. Other attributes and padding remain opaque. The offset is relative to each record, not a file header, GPU address or binding offset.
- A separate tightly packed little-endian `u16` or `u32` index stream for one nonempty **triangle list**, already sliced to the intended draw, zero-based relative to this vertex stream. No primitive restart, base vertex, strips, fans, instancing or mixed submeshes. Obtain a correctly sliced or rebased export if necessary; never silently subtract the smallest index.
- For `--hex`, supply both files as ASCII byte pairs, with optional whitespace between bytes, no addresses or comments. Otherwise use raw files. Each file is limited to 32 MiB before conversion. Do not feed a `.gltf`, `.glb`, OBJ, CSV or packed/quantized stream to this script.

Compare these assumptions with the Vulkan specification's [vertex input address calculation](https://docs.vulkan.org/spec/latest/chapters/fxvertex.html#fxvertex-input-address-calculation) and [indexed draw parameters](https://docs.vulkan.org/refpages/latest/refpages/source/vkCmdDrawIndexed.html). They distinguish the bound offset, `firstIndex` and `vertexOffset` from the per-attribute byte offset. The simplified export above is deliberately narrower than the API.

## 2. Check byte ranges before trusting coordinates

Run [mesh_format_analysis.py](scripts/mesh_format_analysis.py) with Python 3.11+ (standard library only) from this skill directory. Use absolute paths from another trusted directory.

```bash
python -I scripts/mesh_format_analysis.py assets/vertices.hex assets/indices.hex --hex --stride 16 --offset 4 --index-type u16
```

Exit `0` returns one JSON report on stdout. Exit `2` gives a diagnostic on stderr with no partial bounds. Vertex and index ordinals in errors are zero-based. For a bad index, distinguish its position in the index stream from the vertex ID stored there.

1. Require `0 <= offset` and `offset + 12 <= stride` so each attribute fits a single record. If `V` is the decoded vertex byte length, require `V % stride == 0` and `N = V / stride > 0`. The position for vertex `i` occupies `[i * stride + offset, i * stride + offset + 12)`. Check `last_position_end <= V`; a smaller end can simply mean padding.
2. Divide the index byte length by the declared width without rounding. Check every index against `[0, N)`, including the last one. Require a positive multiple of three elements. `triangle_count` counts triples, not necessarily visible, distinct or nondegenerate triangles; repeated indices are allowed.
3. Check that **all** positions are finite, even unreferenced ones. Read each bounds pair as `[minimum_xyz, maximum_xyz]` in local coordinates. Compare `bounds_all` with `bounds_indexed`, which uses only distinct referenced vertices. Neither includes skinning, morphs, transforms, clipping or culling. An outlier outside the indexed box need not affect this draw.

## Example and verification

For “Why is the full mesh wider than my triangle?”, run the command on [vertices](assets/vertices.hex) and [indices](assets/indices.hex). Expect four vertices, three indices, one triangle, three referenced vertices, `index_min: 0`, `index_max: 2` and `last_position_end: 64`.

```text
bounds_all      [[-1, -2, 0], [10, 3, 5]]
bounds_indexed  [[-1,  0, 0], [ 2, 3, 1]]
```

Verify manually: position starts are 4, 20, 36 and 52. The first four bytes of each record are not XYZ. The indices `2, 0, 1` omit vertex 3 at `(10, -2, 5)`. The last float ends exactly at byte 64, exclusive. A last index of 4 would be invalid, not a fifth vertex.

## Deliverable

Return the command, layout and draw assumptions, byte-range calculation, counts, index range, both boxes and an independent check against the editor or exporter. For a failure, identify the first rejected condition and request the smallest missing metadata. Plausible coordinates alone cannot establish the layout: if two interpretations fit, ask for a known held-out vertex, not a guess about axes, units or semantics.
