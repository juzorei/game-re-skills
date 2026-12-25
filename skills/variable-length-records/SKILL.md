---
name: variable-length-records
description: Test length-prefixed records in a bounded local export. Use for “does length include the header?”, “why does the cursor drift after an accented name?”, “is this a UTF-8 byte or character count?” or verifying the last record stays before a footer. Not for fixed strides, variable-width integer prefixes, transport captures or guessing the beginning of a container.
---

# Check where each length-prefixed record ends

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only authorized local plain data or the synthetic examples. Keep copies read-only. Do not execute analyzed code, invoke supplied parsers, collect traffic, access a live process or bypass protections, licensing or DRM. Request an owner-provided plain table with known bounds when data is packed or protected.

## Specify the candidate framing

Ask for a format revision, the zero-based **byte** interval `[start, end)` of one entire table, the source of that boundary and an independent record count if available. A footer outside the interval cannot supply missing payload bytes. Exclude a container header explicitly. Do not discover the start by repeatedly skipping bytes until one walk succeeds.

The local `prefix-table/v1` profile has one fixed-width **unsigned** length prefix immediately followed by the body, with no tag, padding, terminator or extra header fields. State the width `W`, byte order, recorded number `L` and what it counts. At record start `S` the payload begins at `P = S + W`.

| Hypothesis | Next byte position | Required check |
|---|---|---|
| Payload bytes | `P + L` | `L <= end − P` |
| Whole record bytes | `S + L` | `W <= L <= end − S`; the prefix is the entire header |
| UTF-8 payload code points | First position after exactly `L` decoded Unicode scalar values starting at `P` | Strict UTF-8 within the interval; never count the binary prefix as text |

Require `W <= end − S` before every prefix. Even an empty body advances by `W`. Ranges must touch with no gap or overlap and the last exclusive end must equal the table end. Empty sections are allowed. Do not invent a sentinel for zero or discard leftover bytes.

A length in bytes, Unicode scalar values, UTF-16 code units or user-perceived characters can differ. Compare ASCII, `é` (`c3 a9`), decomposed `e` + U+0301 (`65 cc 81`), and U+10437 (`f0 90 90 b7`). The last is four UTF-8 bytes, one scalar and two UTF-16 code units. A combining sequence may be one grapheme but several scalars. See [RFC 3629 §4](https://www.rfc-editor.org/rfc/rfc3629#section-4) and [Unicode text segmentation, UAX #29](https://www.unicode.org/reports/tr29/). The helper does not count UTF-16 units or graphemes.

## Test one explicit hypothesis at a time

Run [variable_length_records.py](scripts/variable_length_records.py) with Python 3.11+ (standard library only) from this skill directory. Use absolute paths elsewhere, from a trusted working directory.

```bash
python -I -B scripts/variable_length_records.py assets/labels.hex --hex --start 2 --end 15 --unit utf8-codepoints --count 3
python -I -B scripts/variable_length_records.py assets/inclusive.hex --hex --endian big --length record --count 3
```

- Default input is raw bytes. `--hex` accepts ASCII hex pairs, contiguous or separated by ASCII whitespace, without comments, addresses or `0x`. Apply bounds **after** decoding. Input is capped at 1,048,576 file bytes including hex spacing; output is limited to 10,000 records.
- `--start` defaults to 0, `--end` to the decoded size. `--width` is 1, 2 (default) or 4 bytes. `--endian` is `little` (default) or `big`. See [Python's explicit integer byte order](https://docs.python.org/3.11/library/stdtypes.html#int.from_bytes).
- `--length payload` (default) excludes the prefix. `--length record` includes it and only works with `--unit bytes` (default). `--unit utf8-codepoints` requires text-only payloads. Byte mode does not validate or print payload text.
- `--count N` asserts the independent count **after** walking the complete section. It does not stop the walk early or excuse a trailer. An omitted count is unknown, not zero.

Exit `0` prints one JSON map of absolute byte ranges. Exit `2` reports an input error or contradicted hypothesis on stderr with no partial JSON. A failed walk need not mean the data is corrupt. Record the failing offset, section bounds and proposed rule; never resynchronize silently.

## Verify on two envelopes

The [label table](assets/labels.hex) has 16 decoded bytes. Exclude `aa bb` at the start and `ff` at the end. Predict these rows for the first command:

| Record `[start,end)` | Declared scalars | Payload interval | Payload bytes |
|---|---:|---|---:|
| `[2,7)` | 2 | `[4,7)` | 3 |
| `[7,9)` | 0 | `[9,9)` | 0 |
| `[9,15)` | 1 | `[11,15)` | 4 |

Check `3 × 2 + 3 + 0 + 4 = 13 = 15 − 2`. Omit `--unit utf8-codepoints` as a negative control: the first byte length ends at 6, inside `é`. The next prefix `a9 00` claims 169 bytes and the walk fails at **offset 6**. Keeping the scalar rule but shrinking `--end` to 14 must also fail, even with the remaining bytes present in the file.

In the [inclusive table](assets/inclusive.hex), big-endian declarations `4, 2, 3` include the two-byte prefix. Expect `[0,4)`, `[4,6)`, `[6,9)` with bodies of `2, 0, 1` bytes. Subtract the header exactly once. The ASCII bodies do not independently prove byte versus character units.

Return the exact command, revision, boundary source, offset table, count, arithmetic checks and first contradiction for each alternative. A successful walk is not proof of a unique schema. If several profiles fit, request an independent export containing a multibyte label, an empty body and a known next record. For length prefixes encoded as varints, tagged headers, mixed binary/text bodies or alignment, request the actual layout rather than forcing this profile.
