---
name: tmj-layer-decoding
description: "Read Tiled TMJ tile arrays or base64 data with bounded zlib/gzip expansion. Use for wrong row widths, truncated layer payloads or negative chunk origins on infinite maps. Lay out raw unsigned words without mapping GID flags, tilesets or pixels."
---

# Lay out TMJ tile data without interpreting the tile numbers

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use a permitted local JSON map only. Never launch an editor, execute properties or open tileset, image, template or other paths inside the map. Keep each 32-bit word intact, including zero and high bits. For flags and local tile identities use `tiled-gid-mapping` separately with suitable evidence.

## Identify the storage contract

Use Tiled's [JSON Map Format: Layer and Chunk](https://doc.mapeditor.org/en/stable/reference/json-map-format/) and [TMX data encoding notes](https://doc.mapeditor.org/en/stable/reference/tmx-map-format/#data) for the binary word convention. The synthetic fixtures use **Tiled 1.10.2 / JSON format 1.10** fields. Record both `tiledversion` and `version` when available. This reader checks a storage subset, not the whole map schema or XML TMX.

1. Require a UTF-8 JSON object without BOM, at most 8 MiB, `type: "map"`, boolean `infinite` and `layers`. Reject duplicate JSON members and nonfinite numbers. Use positive, unique layer IDs. Walk groups in file order (up to 32 nested groups, zero group tile origins). Ignore object and image layers. Require at least one tile layer; count at most 4,096 layers including groups and 4,096 data blocks across the map.
2. A finite layer has one `data` payload and positive `width`, `height`. Use its tile `x,y` or zero if absent. An infinite layer instead has `chunks` and zero layer origin. Read each chunk's required signed `x,y`, positive `width,height` and `data` independently. Use signed 32-bit coordinates and positive signed 32-bit dimensions and IDs. Do **not** add `startx/starty` again. Empty chunk lists are allowed. Reject overlapping rectangles in the same layer, including overlap at zero-valued cells.
3. Encoding and compression belong to the layer. Omitted encoding or `csv` means a JSON array, **not** a comma-delimited string. Require `width × height` integers in 0..4294967295, never booleans. `base64` takes a canonical padded string without whitespace and either no compression (absent or empty), `zlib` or `gzip`. Reject other codecs including zstd even when a Tiled build supports them. Ask for an owner-exported array rather than guessing a codec.

## Decode under a fixed budget

Charge each rectangle's area **before** decoding. Stop above 262,144 cells overall, equivalent to 1 MiB of decoded words including arrays. For binary data require exactly `4 × width × height` bytes. Bound decompression to that size plus one overflow sentinel byte; reject overflow, incomplete streams, trailing bytes or concatenated members. Never decompress an unknown payload in full to discover its size. This bounds word data, not total Python memory.

Read unsigned little-endian words, row by row. For within-block index `i`, tile coordinates are `(origin_x + i % width, origin_y + i // width)`. Keep sparse rectangles separate: no allocation between distant chunks, no filling absent positions with zeros. Ignore pixel offsets, orientation and drawing order for this storage calculation.

From this folder run Python 3.11+ (standard library only) against [room.tmj](assets/room.tmj).

```sh
python -I -B scripts/decode_tmj_blocks.py assets/room.tmj
```

The command reads only the named map. On success it writes one JSON report to stdout (exit 0). Invalid or unsupported input returns a diagnostic on stderr only (exit 2), with no partial layers.

- Check two 3×2 blocks at `(0,0)`, 12 cells and 48 decoded bytes in total. Layer 3 is base64 with zlib. Expect rows `[1,0,2147483650]` and `[9,10,11]`. The third word is unsigned; do not mask it.
- As an independent representation check, read layer 4's plain array directly. Compare all six values, not just a checksum or length. Index 3 starts row 1 at column 0 and has value 9. In little-endian order, the four bytes `02 00 00 80` represent 2147483650.

## Holdout and limits

```sh
python -I -B scripts/decode_tmj_blocks.py assets/islands.tmj
```

In [islands.tmj](assets/islands.tmj), predict six cells from the two gzip chunk areas, not the layer's bounding rectangle. Group 7 contains layer 8. Its first block starts at `(-2,-1)` with rows `[0,1]`, `[2,3]`; the second at `(2,1)` has `[20,21]`. Check that `(-1,0)` contains 3 and `(3,1)` contains 21. There is no observation at `(0,0)`.

Return layer ID, encoding, compression, rectangle origins, dimensions, row words and budget usage. If available, check boundary cells against an independent uncompressed export of the same revision. Do not infer why a payload is short, how a renderer positions pixels, what a word refers to or whether a tileset exists.
