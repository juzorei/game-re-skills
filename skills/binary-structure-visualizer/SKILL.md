---
name: binary-structure-visualizer
description: Draw a passive ASCII coverage map from a supplied file size and named byte intervals. Use for "show where these sections overlap", "which bytes are not covered by my layout?" or "visualize my offset table without HTML". Preserve exact gap and overlap boundaries. Not for discovering unknown chunks, comparing two files or inferring a schema from raw bytes.
---

# Draw an exact coverage map from declared ranges

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only an authorized, simple local JSON description. No underlying binary is needed. Never open paths named inside the data, execute inputs, generate active content, analyze cryptography or work around protections, DRM or licensing. Return plain text or JSON, not HTML, SVG, terminal controls or a viewer that needs scripts.

## Normalize the coordinates

Confirm all offsets refer to the same copy and the same origin. Do not mix file offsets with positions relative to an embedded section. Get the actual file size separately. Express every range as zero-based half-open bytes `[start, end)`. For a supplied length use `end = start + length`; for a confirmed inclusive final offset add one. Do not silently clip or merge declarations.

Use [layout.json](assets/layout.json) as the input template. A UTF-8 object contains exactly `size` (integer 0 through `2^63 - 1`) and `ranges` (up to 26 rows). Each row has:

- `name`: a unique case-sensitive identifier, 1–48 ASCII characters starting with a letter, followed only by letters, digits, `_` or `-`. Use short neutral aliases instead of paths, markup or private names.
- `start` and `end`: integers satisfying `0 <= start < end <= size`. An empty list is valid. Distinct names may share identical bounds. Preserve declaration order to keep legend letters stable.

## Generate a passive view

Run [binary_structure_visualizer.py](scripts/binary_structure_visualizer.py) with Python 3.11+ (standard library only) from the installed skill folder, or pass full paths from a trusted directory.

```bash
python -I -B scripts/binary_structure_visualizer.py assets/layout.json
```

Exit `0` returns a single JSON object on stdout, even for overlapping layouts. Invalid ranges, duplicate keys or names, unsupported labels and manifests larger than 65,536 bytes produce exit `2` with a stderr diagnostic. The helper writes no files.

Use `legend` to map `A` through `Z` to declarations in input order. A dot means no owner; `!` means at least two. At up to 128 bytes, `mode` is `bytes` and each character represents exactly one byte. For larger sizes, `mode` is `runs`: read `A*40 .*9 !*2` as lengths 40, 9 and 2, **not** a proportional drawing. Large sizes do not allocate a character per byte.

Treat `spans` as authoritative. Each JSON `range` pair is half-open; its `owners` list gives all covering letters. Split at every boundary, including a change in owners under two consecutive `!` segments. `gap_bytes` and `overlap_bytes` count distinct byte positions, so a triple overlap counts once.

## Example and cross-check

The example declares Header `[0,4)`, Tiles `[6,12)` and Notes `[10,14)` in a 16-byte file. Expect these fields:

```json
{"mode":"bytes","diagram":"AAAA..BBBB!!CC..","gap_bytes":4,"overlap_bytes":2}
```

```text
byte    0123456789abcdef
owner   AAAA..BBBB!!CC..
```

Manually sort the boundaries `0,4,6,10,12,14,16`. Gaps are `[4,6)` and `[14,16)`. Tiles and Notes overlap on `[10,12)` only. Verify `10 singly covered + 2 multiply covered + 4 uncovered = 16`. As a control, move Notes' start to 12 in a separate description. The ranges now touch without sharing a byte: expect `AAAA..BBBBBBCC..` and zero overlap.

**When you cannot tell:** a hole is not necessarily padding, and an overlap is not necessarily corruption. A parent and its child can intentionally cover the same bytes. Request the missing declarations or parent/alias rules before assigning a cause. This map cannot verify the actual file contents.

## Deliverable and conventions

Return the size and origin, command, passive diagram, legend, precise gap and overlap intervals with owners, and the byte-count check. Distinguish declared coverage from observed content. See [Python's half-open slice convention](https://docs.python.org/3/library/stdtypes.html#common-sequence-operations) and [RFC 8259 on JSON names and numbers](https://www.rfc-editor.org/rfc/rfc8259). Keep large offsets as exact integers in downstream tools.
