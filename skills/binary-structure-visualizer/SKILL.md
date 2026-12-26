---
name: binary-structure-visualizer
description: Draw a passive ASCII coverage map from named byte intervals or an existing JSON report from binary-change-map, variable-length-records or protobuf-wire-analysis. Use for "show where these sections overlap", "which bytes are not covered by my layout?", "plot the candidate changes and tail" or "visualize my offset table without HTML". Preserve exact gap and overlap boundaries. Not for discovering unknown chunks, comparing two files or inferring a schema from raw bytes.
---

# Draw an exact coverage map from declared ranges

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only an authorized, simple local JSON description. No underlying binary is needed. Never open paths named inside the data, execute inputs, generate active content, analyze cryptography or work around protections, DRM or licensing. Return plain text or JSON, not HTML, SVG, terminal controls or a viewer that needs scripts.

## Normalize the coordinates

Confirm all offsets refer to the same copy and the same origin. Do not mix file offsets with positions relative to an embedded section. Get the actual file size separately. Express every range as zero-based half-open bytes `[start, end)`. For a supplied length use `end = start + length`; for a confirmed inclusive final offset add one. Do not silently clip or merge declarations.

Use [layout.json](assets/layout.json) for the default `layout` format. The UTF-8 object contains exactly `size` (integer 0 through `2^63 - 1`) and `ranges` (up to 26 rows). Each row has exactly these fields:

- `name`: a unique case-sensitive identifier, 1–48 ASCII characters starting with a letter, followed only by letters, digits, `_` or `-`. Use short neutral aliases instead of paths, markup or private names.
- `start` and `end`: integers satisfying `0 <= start < end <= size`. An empty list is valid. Distinct names may share identical bounds. Preserve declaration order to keep legend letters stable.

For a shared manifest or more than 26 declarations, use `--format re-ranges/v1`. Add exactly one top-level field, `"schema":"re-ranges/v1"`. The other fields, name checks and coordinate rules stay the same. For example:

```json
{"schema":"re-ranges/v1","size":6,"ranges":[{"name":"Body","start":1,"end":4}]}
```

Expect `.AAA..` and three uncovered bytes. The schema identifies the **input**, not the drawing returned on stdout.

## Generate a passive view

Run [binary_structure_visualizer.py](scripts/binary_structure_visualizer.py) with Python 3.11+ (standard library only) from the installed skill folder, or pass full paths from a trusted directory.

```bash
python -I -B scripts/binary_structure_visualizer.py assets/layout.json
```

Exit `0` returns one JSON object on stdout, even for overlapping layouts. The helper writes no files. Use `--format` explicitly for anything other than `layout`; there is no format guessing. For a producer report, pass the complete JSON object saved from that tool's successful stdout, not a table excerpt or a raw file. The bundled examples work without any other installed skills.

```bash
python -I -B scripts/binary_structure_visualizer.py assets/ranges.json --format re-ranges/v1
python -I -B scripts/binary_structure_visualizer.py assets/changes.json --format binary-change-map --group changed --include-tail
python -I -B scripts/binary_structure_visualizer.py assets/changes.json --format binary-change-map --group candidates
python -I -B scripts/binary_structure_visualizer.py assets/records.json --format variable-length-records
python -I -B scripts/binary_structure_visualizer.py assets/fields.json --format protobuf-wire-analysis
```

- [Shared ranges](assets/ranges.json): expect the same output as `layout.json`, including the legend, spans and byte counts.
- [Change report](assets/changes.json): choose exactly one group with `--group`. `changed` (default), `candidates`, `ambiguous` and `uncontrolled` use `max(before_size, after_size)`. `control_changes` uses `max(before_size, control_size)` and requires a supplied control; zero bytes is not the same as no control. The groups are alternatives, not layers: plotting `changed` and its subdivisions together would count the same bytes twice.
- Only `binary-change-map` accepts `--group` and `--include-tail`. By default, unmatched bytes are uncovered. Add `--include-tail` to draw `tail` for the action comparison or `control_tail` for the control comparison as a **separate** owner. It covers `[shorter_size, longer_size)` and names the longer copy; equal sizes add nothing. Expect `.AAA...BCC` for `changed` with the after-only `[8,10)` marked `C` (`tail_after`), `.A.B...C..` for candidates alone, and `..A..B..` for `control_changes`. A suffix is not evidence of a replacement or insertion. A dot means only “outside this selection,” not necessarily “unchanged.”
- [Record report](assets/records.json): map each complete `[start,end)` in `input_bytes`, including its prefix. The table occupies `[2,15)` of 16 bytes. Expect `..AAAAABBCCCCCC.` with three uncovered bytes. The empty second body still has a two-byte prefix. Do not treat a declared character count as a byte length or shift the table to zero.
- [Wire report](assets/fields.json): use `message_bytes` and each `[offset,offset + size_bytes)` including the tag and any length prefix. Expect `AAABBBBCCCCC`. `field_2_2` means field number 2 at the second top-level occurrence. Keep repeated numbers distinct by occurrence position; do not interpret the payload.

### Limits and diagnostics

- Default `layout`: at most 65,536 input bytes and 26 ranges, as before.
- Explicit report and `re-ranges/v1` formats: at most 2,097,152 input bytes, 10,000 entries per list and 10,000 mapped ranges including any selected tail. This is smaller than the producer's 100,000-run limit for change lists. Record and wire reports describe at most 1,048,576 decoded bytes each, matching their producers.
- All formats: at most 100,000 total owner references summed across `spans`. A deeply nested layout can exceed this even when its JSON is small. The helper visits endpoints rather than allocating space for the declared file size.
- Invalid input, duplicate keys or names, unexpected fields, contradictory report bounds or counts, and limit violations produce exit `2`, a stderr diagnostic and **no partial JSON**. Do not clip or drop ranges to make a drawing fit. Request a smaller independently bounded section and record its original offset.

### Read the drawing

Use `legend` to map `A` through `Z`, then `AA`, `AB`, and so on, to declarations in input order. A dot means no owner; `!` means at least two. With at most 128 bytes and at most 26 ranges, `mode` is `bytes` and each character represents exactly one byte. Otherwise `mode` is `runs`: read `AA*40 .*9 !*2` as lengths 40, 9 and 2, **not** a proportional drawing.

Treat `spans` as authoritative. Each JSON `range` pair is half-open; its `owners` list gives all covering keys in declaration order. Split at every boundary, including a change in owners under two consecutive `!` segments. `gap_bytes` and `overlap_bytes` count distinct byte positions, so a triple overlap counts once.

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
