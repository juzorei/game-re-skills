---
name: tiled-gid-mapping
description: "Decode unsigned Tiled JSON map GIDs into flip or hex rotation flags, tileset firstgid and local tile IDs. Use for giant cell numbers, off-by-one tiles or holes in image collections. Handles finite numeric TMJ tile layers, not rendering or object IDs."
---

# Resolve Tiled global tile IDs without losing flags

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only permitted offline Tiled exports from the user's own project. Do not open the map in an editor, fetch tileset sources or read image files. Filenames are evidence labels only.

## Establish the map profile

Use Tiled's [Global Tile IDs](https://doc.mapeditor.org/en/stable/reference/global-tile-ids/) and [JSON Map Format](https://doc.mapeditor.org/en/stable/reference/json-map-format/) as primary references. Pin the producer and format separately: [shore.tmj](assets/shore.tmj) is an invented example using the **real Tiled 1.10.2 / JSON 1.10 field layout**, not a universal tile schema. Its example image paths do not need corresponding files.

1. Require a finite map (`type: map`, `infinite: false`) with orientation `orthogonal`, `isometric`, `staggered` or `hexagonal`. Preserve each tile layer's positive unique `id`, `width`, `height` and numeric `data` array. Expect exactly `width × height` unsigned 32-bit integers in row-major order. Output `(x,y)` is zero-based **within that layer**, not a pixel or global coordinate.
2. Use ordered embedded `tilesets` with `name`, `firstgid` and positive `tilecount`. The first starts at 1; ranges may have gaps but cannot overlap. For an atlas (`image`) allow local IDs in `[0,tilecount)`. For an image collection use explicit unique `tiles[].id` with `image` per tile. Count the entries, not the largest ID plus one.
3. Reject external TSJ sources, group or object layers, infinite chunks and encoded data. Obtain an owner-provided compatible export preserving firstgids and IDs rather than inferring them from image dimensions. Keep map-level `firstgid` separate from a reusable tileset's own local IDs.

## Decode a cell

From this skill folder, use Python 3.11+ (standard library only).

```sh
python -I -B scripts/resolve_tile_gids.py assets/shore.tmj
```

The helper only reads the named UTF-8 inputs. Success writes one JSON report to stdout (exit 0); malformed or unsupported input writes a diagnostic to stderr only (exit 2).

Read the four high bits **before** looking up the tileset. Always clear all four, including bit 29 on a non-hex map. A signed display of a high-bit GID is not valid input here; confirm the original unsigned value first.

| Mask | Non-hex map | Hexagonal map |
|---|---|---|
| `0x80000000` | horizontal | horizontal |
| `0x40000000` | vertical | vertical |
| `0x20000000` | diagonal | clockwise 60 degrees |
| `0x10000000` | unused bit 29, still clear | clockwise 120 degrees |

Compute `gid = raw & 0x0fffffff`. Zero means empty (`flagged_empty` if flags remain). Otherwise choose the **largest** `firstgid <= gid`, then `local_id = gid - firstgid`. Check actual membership. `missing_local_id` returns a candidate and offset for diagnosis, not a valid tile or permission to try another tileset.

- `(1,0)` contains `2147483650 = 0x80000002`. Strip horizontal flip, select Grass at 1, and obtain local **1**. At `(2,0)` GID 8 is Signs local **0**, not empty.
- `(0,1)` maps GID 12 to Signs local **4**, valid despite `tilecount = 2`. `(1,1)` gives GID 9, local 1, absent from `{0,4}`. `(2,1)` reports unused bit 29 and maps to Grass local 2.

## Independent check and limits

Verify the sparse tile by reading its entry directly: `dock.png` has local ID 4. Add the map's 8 to recover 12 and check it at linear index `1 × 3 + 0`. Cross-check against an independently exported tile-selection list if available. As a boundary control, raw 0 must stay empty while raw 1 is the first Grass tile.

Return layer ID, cell, raw value, decoded flags, masked GID, candidate firstgid, local ID and status. These IDs are map-relative; they do not prove texture availability, graphical transform order in a renderer, collision behavior or correspondence to an object ID or another map.
