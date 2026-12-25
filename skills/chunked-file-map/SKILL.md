---
name: chunked-file-map
description: Map the sections of an unprotected game data file from a chunk directory or a tag-length stream. Use for “where does the next block start?”, “is this offset absolute or relative?”, “are sizes padded?” or an importer that loses sync at a section boundary. Produces a checked byte-range map, not a record decoder.
---

# Map a chunked game file

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Only inspect read-only copies of permitted offline data. Do not unpack protected containers, execute embedded code, or write files named by the input. Treat unsupported payloads as opaque ranges.

## Build a map, not an extractor

1. Get the file size, export version, and, if possible, another export where a single section grew. Mark every byte position in **file coordinates**, using half-open intervals `[start, end)`. Keep the raw header bytes beside each interpretation.
2. Distinguish a directory (`tag, offset, size` repeated in one place) from a stream (`tag, length, payload` repeated throughout). A printable four-byte string inside a payload isn't a boundary. Require several consecutive predictions to land correctly.
3. For a directory, bound the entry count by the available directory bytes divided by entry width. Test each plausible offset origin consistently: file start, data start, or a documented parent start. For a stream test whether the length includes the header. Reject candidates that require a different rule for every chunk.
4. Check `0 <= start <= parent_end` and `0 <= size <= parent_end - start`, and keep children within their parent. For streams, advance by at least the header width even for an empty payload. Consider alignment only when the measured gaps support it. Align relative to the documented origin, not necessarily the file start.
5. Sort a copy by physical range while preserving original entry numbers. Report gaps, same-range aliases, partial overlaps, out-of-bounds entries and bytes left at EOF. Don't silently repair lengths or assume all overlaps are invalid; some formats share data. A truncated directory is not an empty one.

## Worked example: two chunks and a misleading tag

This synthetic stream uses four ASCII tag bytes, a little-endian `u16` payload size and four-byte alignment from file start. Offsets on the left are hex.

```text
00  4d 45 54 41 03 00 61 62 63 00 00 00
0c  44 41 54 41 04 00 4d 45 54 41 00 00
```

| Chunk | Header | Payload | Unclaimed/alignment | Next |
|---|---|---|---|---|
| META | `[0x00,0x06)` | `[0x06,0x09)` | `[0x09,0x0c)` | `0x0c` |
| DATA | `[0x0c,0x12)` | `[0x12,0x16)` | `[0x16,0x18)` | `0x18` (EOF) |

`META` at `0x12` is data, not a third header. Counted once, the two headers, payloads and gaps occupy `12 + 7 + 5 = 24` bytes. For an alternate export with the first payload enlarged to seven bytes, predict the next header at `0x10`, not `0x0d`.

## Verify and deliver

Test that prediction on the second export. On a copy truncated to 21 bytes the DATA payload itself no longer fits: identify the first impossible end (`0x16 > 0x15`) rather than searching for another tag. Distinguish missing final alignment from a cut payload.

Return one row per entry with tag, raw size, chosen origin, header, payload, padding, and confidence; include the first failed constraint for competing rules. If no single rule holds, stop at the last proven boundary. Pass a bounded row region to `binary-record-layout` or a text pool to `string-table-analysis`.
