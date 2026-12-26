---
name: dds-mip-layout
description: Map byte ranges of tightly packed BC-compressed 2D DDS mip chains and DX10 array slices. Use for a short mip tail, a surprising dwPitchOrLinearSize or an uncertain first block offset in a local DDS copy. Not a pixel decoder or KTX reader.
---

# Locate DDS blocks by array slice and mip

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Inspect only an authorized regular file on local storage. Work on a copy; never execute it, follow references, or connect to a game, graphics API or engine. Record the exporter, revision and file size before reasoning about missing bytes.

## Establish the layout hypothesis

Use Microsoft's [DDS programming guide](https://learn.microsoft.com/en-us/windows/win32/direct3ddds/dx-graphics-dds-pguide), [DDS_HEADER](https://learn.microsoft.com/en-us/windows/win32/direct3ddds/dds-header) and [Direct3D 10 extension](https://learn.microsoft.com/en-us/windows/win32/direct3ddds/dds-header-dxt10). The helper reads native little-endian DDS bytes. Its **tight 2D profile** is narrower than DDS:

- Require `DDS `, header size 124, basic size/texture/pixel-format flags, `DDSCAPS_TEXTURE`, pixel format size 32 and `DDPF_FOURCC`. Reject pitch-based, cube and volume layouts. Without `DDSD_MIPMAPCOUNT`, only zero or one in the count field is accepted and means one level here.
- Accept DXT1, DXT3, DXT5, ATI1 and ATI2; for `DX10` accept Texture2D, 1–2048 slices, concrete BC1–BC7 DXGI variants listed in the [helper](scripts/dds_mip_layout.py). Do not reinterpret an unknown numeric FourCC as a DXGI enum.
- Assume no inter-row, inter-mip or inter-slice padding. With platform tiling or a separately stored mip tail, request a matching exporter layout instead. This is not an inventory of every valid DDS variant.

## Reproduce a non-power-of-two chain

From this skill directory, run the standard-library CLI with Python 3.11+. Replace the sample path only with an authorized local copy.

```bash
python -I -B scripts/dds_mip_layout.py assets/planks.dds
```

Exit 0 prints one JSON object. Bad input, unsupported layout or a range beyond EOF gives a stderr diagnostic and exit 2 without partial stdout. Offsets are decimal file bytes; use half-open ranges.

1. In [planks.dds](assets/planks.dds), check offsets 12, 16, 20 and 28: height 8, width 12, linear size 48 and four mips. `DXT1` at 84 selects 8 bytes per 4×4 block and data begins at `4 + 124 = 128`. BC4 also takes 8 bytes per block; the other supported BC families take 16.
2. At each mip `i`, use `max(1, dimension >> i)` **before** rounding each axis up to whole blocks. Multiply block columns by block bytes for `row_bytes`, then multiply by block rows. Never divide the previous byte count by four.
3. Expect `12×8 → [128,176)`, `6×4 → [176,192)`, `3×2 → [192,200)`, `1×1 → [200,208)`. The last two each need one block. Check `levels[2].offset = 192`, `linear_size_matches = true` and `trailing_bytes = 0`.

Compare `dwPitchOrLinearSize` only when `DDSD_LINEARSIZE` is present. `null` means no declared comparison, `false` means disagreement with the first slice's top level. Do not move subsequent offsets to force agreement. Unassigned bytes are evidence to investigate, not necessarily padding or another mip.

## Independent control and handoff

Check a hex view of the synthetic payload, independent of header arithmetic: repeated bytes change from `01` to `02`, `03`, `04` at 176, 192 and 200. For [badges.dds](assets/badges.dds), substitute that file in the command. The extra 20-byte header gives DXGI 77, dimension 3 and array size 2. Two 16-byte levels per slice predict slice 1 at 180 and EOF at 212; confirm the third marker at 180. Slices contain whole chains, not alternating levels.

For a real copy, compare a held-out offset with a separate packer's subresource table or a known boundary marker. Return the file identity, accepted header branch, block geometry, per-slice ranges and first disagreement. If the only control is EOF, say so: fitting the byte count neither proves correct block contents nor establishes color intent, GPU memory pitch or a complete artist-authored chain.
