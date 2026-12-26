---
name: ktx2-level-index
description: Audit 64-bit level offsets and stored versus uncompressed lengths in a local 2D RGBA8 KTX 2 file. Use when mip 0 appears last, metadata touches the payload, or a Zstd or ZLIB level looks truncated. Does not transcode Basis or decode pixels.
---

# Reconcile the KTX 2 level index with the file

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use an authorized local regular-file copy only. Do not execute inputs, fetch companion resources, launch viewers or connect to an engine. Record file length, exporter version and whether the copy is known to be complete.

## Identify the supported branch

Consult the Khronos [KTX File Format Specification 2.0](https://registry.khronos.org/KTX/specs/2.0/ktxspec.v2.html), especially Header, Level Index, Mip Level Array and Supercompression Schemes. This [reader](scripts/ktx2_level_index.py) parses **native KTX 2 bytes**, not KTX 1 or a JSON reconstruction. Apply its narrower profile explicitly:

- Require `vkFormat` 37 or 43 (RGBA8 UNORM or SRGB), `typeSize = 1`, positive width and height, zero depth and layer count, and one face. Permit schemes 0 (none), 2 (Zstandard) or 3 (ZLIB), no global supercompression data. Exclude BasisLZ, undefined formats, arrays and cubes.
- Require a contiguous descriptor immediately following the index, a matching descriptor total size and optional contiguous key/value section in four-byte units. The descriptor's color semantics and key/value contents are not validated.
- For this subset, RGBA8 raw levels are multiples of four and compressed levels require only byte alignment. Expect tightly consecutive payloads ending at EOF. Do not generalize this rule to block formats with other alignment or to an embedded subfile.

## Reproduce the reversed order

Run from this directory with Python 3.11+ and the standard library.

```bash
python -I -B scripts/ktx2_level_index.py assets/tiles.ktx2
```

Exit 0 returns a single JSON report; an unsupported branch, malformed extent or short read returns exit 2, stderr only. The helper reads the header, index and descriptor size; it never inflates data. Substitute another approved path for the sample to repeat.

1. Confirm the 12-byte KTX 2 identifier in [tiles.ktx2](assets/tiles.ktx2). Read little-endian `vkFormat` at 12, width/height at 20/24 and `levelCount`/scheme at 40/44: `37`, `4×2`, `3`, `0`.
2. Start at file byte 80. Each entry is three **unsigned 64-bit** values: `byteOffset`, `byteLength`, `uncompressedByteLength`. There are `max(1, levelCount)` entries; a zero field still describes a stored base level and requests mip generation rather than an empty array.
3. Read entries in logical order: `(256,32,32)`, `(248,8,8)`, `(244,4,4)`. The descriptor occupies `[152,244)` since `80 + 3×24 = 152` and its length is 92. Verify `physical_order = [2,1,0]`, not a monotone increase of offsets by index.
4. Recalculate raw lengths from clamped, halved dimensions times four bytes per texel. For scheme 0 the two lengths must match. For schemes 2 and 3, advance the file cursor using the **stored** length only.

## Challenge the result

In a separate hex view, check the fixture's `99` bytes at 244, `88` at 248 and ascending `00 01 02` pattern at 256. These markers were not read by the helper. Substitute [packed.ktx2](assets/packed.ktx2): one 2×2 level starts at 196, takes 12 stored bytes through EOF 208, and declares 16 raw bytes. A compressed size different from the raw size is not itself damage.

Report the header branch, logical tuples, physical ranges and first violated constraint. Compare a held-out range against an independent exporter listing when available. A matching index cannot prove decompressibility, valid descriptor samples, correct transfer function or complete pixel content. If another format branch is present, identify it and stop rather than guessing an alignment or expanding untrusted data.
