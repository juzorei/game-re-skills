---
name: legacy-format-migration
description: Plan and verify a loss-aware conversion of a documented local legacy data format to a specified new schema. Use for "migrate length-prefixed Windows-1251 names to UTF-8", "which characters or fields would be lost?" or "check our converter against independent byte vectors". Track byte lengths, unrepresentable text and layout changes. Not for guessing arbitrary encodings from appearance, editing originals or reverse engineering an undocumented format.
---

# Check a legacy migration against independent byte vectors

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only authorized plain local copies, supplied format documentation and the synthetic fixtures below. Keep the exercise read-only. Never execute input files, run a converter supplied with the data, overwrite originals, analyze cryptography or work around protections, DRM or licensing.

## Define what must survive

Ask for both schema versions, the producer's **explicit** code page and a labeled non-ASCII example. Record each field's offset basis, byte or character length units, width, terminator, padding policy, signedness, ordering and null/empty convention. Identify which fields are text and which must remain byte-for-byte unchanged. Avoid treating a whole structured file as one encoded string.

For every change, distinguish:

- **Preserved:** the same ordered records and field values, with evidence such as exact Unicode code points or exact non-text bytes.
- **Representational:** a permitted change to encoding, lengths, offsets or padding that can be recomputed from documented rules. Recompute dependent indexes in the target coordinate system; do not carry over source byte positions.
- **Loss or unknown:** an undefined source byte, unrepresentable character, dropped field, truncation, width overflow, normalization, replacement or unexplained discrepancy. Stop at the affected record. Record the original position, reason and proposed decision; never apply `ignore`, `replace`, best-fit conversion or silent clipping as a fix.

## Verify before recommending migration

1. Parse the **source framing** first with strict bounds. Decode only declared text fields using the documented codec and strict errors. Preserve embedded NULs and line endings unless the schema says otherwise. Do not guess the code page from successful decoding.
2. Compare the resulting code points with an independently labeled reference. Decide whether normalization or a BOM is explicitly required; neither is implicit. Encode in memory under the target's strict rules. Measure the encoded bytes before checking field capacity. Distinguish an encoding failure from an otherwise valid string that no longer fits.
3. Check each target length, record boundary, count and end-of-file against an independently prepared target vector or a supplied export from a different implementation. Use a separate target reader; do not use converter-generated output as the sole expected result. A reversible migration also needs a source-byte round trip, but the wrong codec can round-trip perfectly.
4. Keep the candidate separate from the unchanged original. If an independent check or loss decision is missing, report that migration is unverified. Do not authorize replacement or data loss from these checks alone.

## Worked example: one-byte lengths

Compare [source.dat](assets/source.dat), [expected.dat](assets/expected.dat) and the independent [record and failure vectors](assets/vectors.json) as inert data. Each record starts with an unsigned one-byte **payload byte count**. There is no terminator, padding, record count or BOM. Read to exact EOF. Only the payload encoding changes, from Windows-1251 to UTF-8. The intervals below include the prefix.

| Old range and bytes | Independent scalar values | Expected target range and bytes |
| --- | --- | --- |
| `[0,4)` `03 cc e8 f0` | `U+041C U+0438 U+0440` | `[0,7)` `06 d0 9c d0 b8 d1 80` |
| `[4,6)` `01 a8` | `U+0401` | `[7,10)` `02 d0 81` |
| `[6,9)` `02 41 00` | `U+0041 U+0000` | `[10,13)` `02 41 00` |
| `[9,10)` `00` | empty string | `[13,14)` `00` |

Reproduce the check by advancing `cursor = cursor + 1 + length` for each record. Expect four records in both files, ending at 10 and 14 bytes respectively. The first name grows from three to six bytes, so the second prefix moves from offset 4 to 7. Verify the third payload retains its NUL and is distinct from the empty fourth record. Decode the target separately, compare each listed scalar sequence, then re-encode as Windows-1251 with recalculated prefixes: expect the original ten bytes.

## Negative controls and uncertainty

- `01 98`: byte `98` is undefined in this strict Windows-1251 mapping. Stop at source offset 1 rather than inserting a replacement.
- `03 cc e8`: only two of three promised payload bytes remain. Report incomplete framing before attempting character conversion.
- `01 a8` with an ASCII target: `U+0401` is not representable. Preserve the source and request a loss policy.
- A valid input length of 128 followed by 128 copies of `cc` needs 256 UTF-8 payload bytes. The one-byte target length can hold at most 255. Require a documented wider schema or reject the record.

**When you cannot tell:** `cc e8 f0` also decodes under Windows-1252, to `U+00CC U+00E8 U+00F0`, and encodes back unchanged. A successful reversal cannot select the right text. Request the producer's code-page declaration and an independently known string before deciding.

## Deliverable and references

Return the source/target contract, a field mapping with preserved and changed invariants, a per-record loss ledger, expected versus observed boundaries, control results and the next unresolved decision. Explicitly distinguish verification on fixtures from verification of the user's own converter.

Consult the Unicode Consortium's published [Windows-1251 mapping](https://www.unicode.org/Public/MAPPINGS/VENDORS/MICSFT/WINDOWS/CP1251.TXT) and [Windows-1252 mapping](https://www.unicode.org/Public/MAPPINGS/VENDORS/MICSFT/WINDOWS/CP1252.TXT), [RFC 3629 on UTF-8](https://www.rfc-editor.org/rfc/rfc3629) and [Python's strict codec error handling](https://docs.python.org/3/library/codecs.html#error-handlers).
