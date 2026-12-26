---
name: png-chunk-layout
description: "Trace a known static PNG from IHDR to IEND. Use for split IDAT ranges, PLTE requirements, interrupted image data, chunk CRC mismatches or unexplained trailing bytes. Check the core layout without inflating pixels; not just a signature check."
---

# Build a PNG chunk ledger without rendering

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only your own plain local copies or authorized offline exports. Treat inputs as data: do not execute them, work on protections, look for vulnerabilities or perform cryptanalysis.

## Read the serialized stream

Use the W3C *Portable Network Graphics (PNG) Specification*, sections on datastream structure, critical chunks and CRC calculation. Record the copy length, source export and expected dimensions. Work in zero-based file bytes; an embedded image needs its own complete bounded stream.

1. Verify `89 50 4e 47 0d 0a 1a 0a`. From offset 8, read a big-endian u32 length `n`, then four ASCII letters. The first lowercase letter in position one denotes ancillary status; require uppercase in position three for this profile.
2. For a header at `h`, mark payload `[h+8,h+8+n)` and a four-byte big-endian CRC immediately after it. Compute PNG CRC-32 over **type plus payload** only. Advance by `12+n`, with no alignment. Stop on a bad bound or CRC and quote the chunk and offset; do not resynchronize by searching compressed bytes.
3. Require one leading 13-byte `IHDR`. Check positive dimensions below 2³¹, methods 0/0, interlace 0 or 1 and the color/depth pair: grayscale 1/2/4/8/16, indexed 1/2/4/8, truecolor and alpha-bearing types 8/16.
4. Allow at most one `PLTE`, before `IDAT`: 1–256 RGB triples. Forbid it for grayscale (0,4); require it for indexed color (3), bounded by `2^depth` entries. It is optional for types 2 and 6.
5. Require a single uninterrupted run of one or more `IDAT` chunks followed eventually by a zero-length, final `IEND`. Sum only the IDAT payload sizes. Ancillary chunks can separate the run from IEND but cannot split the run.

## Reconcile two image-data ranges

Run the read-only [helper](scripts/png_chunk_ledger.py) from this skill directory on the synthetic [sample](assets/palette.png) with Python 3.11+ (standard library only).

```bash
python -I -B scripts/png_chunk_ledger.py assets/palette.png
```

Success returns one JSON object on stdout (exit 0). On input or profile errors, report the stderr diagnostic (exit 2, no JSON); do not guess missing values.

The synthetic 2 × 1 indexed image has depth 1 and `palette_entries=2`. IDAT headers at 51 and 67 cover payloads `[59,63)` and `[75,81)`: `idat_bytes=10` in one logical stream, not two images. IEND starts at 85.

## Control and stopping point

Independently add the eight-byte signature, five 12-byte envelopes and `13+6+4+6+0` payload bytes: 97 bytes. Compare the IHDR size and palette count to an editor manifest. If an exporter resegments the same stream, compare concatenated IDAT bytes rather than forcing equal chunk boundaries.

Report the type ledger, lengths, CRC locations, palette and IDAT totals or the first failed constraint. The helper caps input at 64 MiB and 16,384 chunks; it rejects APNG and unknown critical types. Other ancillary contents and their individual ordering rules are unchecked. Passing does not establish valid deflate data, scanlines, pixel values or authenticity.
