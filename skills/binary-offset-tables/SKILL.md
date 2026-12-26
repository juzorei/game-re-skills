---
name: binary-offset-tables
description: "Resolve a known binary table of relative start offsets plus an exclusive terminal word. Use when slots point out of order, repeated offsets alias one span or the last record lacks a size. Preserve logical order while deriving physical bounds; not pointer discovery."
---

# Resolve logical slots against a terminal offset

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only your own plain local copies or authorized offline exports. Treat inputs as data: do not execute them, work on protections, look for vulnerabilities or perform cryptanalysis.

## Require a contract before deriving sizes

Obtain the table offset, word width and order, logical slot count, payload base and independently known exclusive payload end from the editor's schema or section manifest. Use this specific profile: **N unsigned byte offsets, then one terminal offset**, all relative to the same payload base. The table precedes the payload. Slot order need not be physical order. A duplicate means an alias, not a zero-length record. Do not impose this interpretation on cumulative end lists or on tables that allow empty rows.

## Resolve without rearranging IDs

1. Use zero-based byte coordinates. Bound `[table, table+(N+1)×width)` before the payload. Count excludes the terminal word. Read each field using the specified endianness; `0` means the first payload byte, not null.
2. Check `base + terminal_raw == end` against the independent bound. Require every other `base + raw[i]` in `[base,end)`. An offset equal to the terminal is not a valid start under this contract.
3. Group logical slot numbers by absolute start. Sort **distinct starts**, append the terminal and pair neighbors into half-open spans. Preserve the inverse index `slot_to_span`. A subtraction between adjacent raw slots would give a negative size for a backward reference.
4. Return the table range, raw starts, resolved terminal, grouped spans, inverse index and unclaimed prefix. An inferred span is the maximum room before the next target, not a decoded content length. It may contain alignment bytes.

## Walk the tile export

Run the read-only [helper](scripts/indexed_offset_spans.py) from this skill directory on the synthetic [sample](assets/tiles.dat) with Python 3.11+ (standard library only).

```bash
python -I -B scripts/indexed_offset_spans.py assets/tiles.dat --table 2 --count 5 --width 2 --order little --base 16 --end 28
```

Success returns one JSON object on stdout (exit 0). On input or profile errors, report the stderr diagnostic (exit 2, no JSON); do not guess missing values.

All numeric options accept decimal or `0x` notation. `--width` is bytes (1, 2, 4 or 8); `--order` is `little` or `big`. Use 1–65,536 slots and a copy up to 64 MiB.

The sample's six little-endian words at `[2,14)` are `8,0,4,0,10,12`. The final 12 resolves to 28. Slots 1 and 3 share `[16,20)`. Slots 2, 0 and 4 cover `[20,24)`, `[24,26)` and `[26,28)`. Expect `slot_to_span=[2,0,1,0,3]`.

## Cross-check outside the table

Independently read the editor's known last tile `DD` at `[26,28)` and compare it with slot 4. The distinct widths `4+4+2+2` plus a zero prefix equal `28-16`; counting the alias twice would give 16. If the manifest said 29 instead, stop at the terminal mismatch. Do not silently replace the supplied end with EOF, reinterpret sentinels or infer whether two consumers mean the same thing.
