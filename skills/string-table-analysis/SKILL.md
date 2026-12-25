---
name: string-table-analysis
description: Determine how an offline game's plain string pool stores and references text. Use when “names are garbled”, “which string does ID 37 refer to?”, “is the length in bytes or characters?” or a language export has broken offsets. For already decoded localization keys and placeholders use localization-audit.
---

# Decode a string table without losing its references

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use authorized, unprotected files or editor exports. Work on copies and report short examples, not entire proprietary text banks. If the pool is protected, ask for a plain export.

## Identify the contract

1. Establish the index and pool ranges from the export specification or `chunked-file-map`. Get at least two known ID/text pairs from the editor, ideally one with a non-ASCII character. Distinguish a numeric ID from an index row number and from a byte offset.
2. Write down testable choices: offset origin (file, pool or entry), width and byte order, length units (bytes, UTF-16 code units or Unicode code points), and whether a terminator counts. Apply one choice across the table. Never treat a sentinel such as `0xffffffff` as null unless the format says so.
3. Bound every slice to the pool. For terminated strings stop at the bounded end. For UTF-16 look for a zero **code unit** on a two-byte boundary relative to that string. A raw search for `00 00` can match across adjacent code units. Only use offsets in the unit promised by the format.
4. Decode strictly. Record the first failing byte position and preserve the original bytes for ambiguous rows. Do not use replacement characters to make a candidate pass. Encode back using the same explicit byte order, BOM policy and terminator rule. Byte equality alone does not identify a codec: several single-byte encodings can round-trip the same bytes.
5. Retain duplicate IDs, aliases and references into the middle of another string as distinct findings. Some formats intentionally share suffixes. Join from the consuming records to the index to find unresolved IDs; unused rows by themselves are not errors.

## Worked example: byte offsets vs character counts

The pool starts at file offset `0x80`. The index below is a decoded export; lengths exclude the zero terminator. The editor shows `Café` for ID 9 and `猫` for ID 10.

```text
pool: 43 61 66 c3 a9 00 e7 8c ab 00
id    offset   length
 9      0         5
10      6         3
11      6         3
12      9         3
```

A strict UTF-8 interpretation gives `Café` at `[0x80,0x85)` (four characters, five bytes), `猫` at `[0x86,0x89)` (one character, three bytes). The terminators are at `0x85` and `0x89`. ID 11 aliases ID 10. ID 12 requires end `0x8c`, beyond pool end `0x8a`; do not display it as an empty string. A consumer requesting ID 13 instead has a missing key, not an invalid range.

## Verify and deliver

Check a withheld non-ASCII row. If UTF-16 lengths are ambiguous, a known supplementary character occupies two UTF-16 code units but one code point. If all examples are ASCII, report the ambiguity instead of declaring UTF-8 proven.

Return the pool bounds, codec evidence, index rule, and rows of `ID / raw offset / byte range / decoded preview / reference status`. Include a count of invalid, ambiguous and aliased rows. Send decoded catalogs to `localization-audit` only after preserving the ID mapping.
