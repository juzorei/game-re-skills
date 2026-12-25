---
name: serialization-format-analysis
description: Distinguish how a known value was serialized in authorized offline exports using control vectors and explicit units. Use for “is this pair CBOR, MessagePack, JSON or fixed fields?”, “why does 128 change the size?” or “does the timer store ticks or milliseconds?”. Not for identifying a whole file by magic bytes, testing schema compatibility or running a deserializer supplied with a sample.
---

# Distinguish serialization choices with control vectors

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only authorized, local, plain exports or the synthetic vectors. Keep originals intact. Do not run the analyzed program, load classes, invoke object constructors, evaluate strings or use supplied decoders or plugins. Never bypass protections, licensing or DRM. For opaque inputs request a documented plaintext export with known boundaries.

## Fix the experiment before choosing a format

Ask for the producer revision, the original **typed value** and its units, and an exact byte range for one complete serialized value. Record whether the display is hex, actual text or a view of raw bytes. Exclude any separately documented size prefix, container header and footer; do not hunt through the file for a plausible start. Distinguish three questions:

1. What is the logical value: an ordered pair, a map with named keys, or a sequence of separate objects? Does omission differ from an explicit null?
2. Which wire rule accounts for the full region: delimiters and escapes, typed length markers, or positions and externally specified widths?
3. How does each decoded number or length relate to the original quantity? A serializer may store `128` accurately while telling you nothing about whether it means bytes, ticks or milliseconds.

Use [the vector ledger](templates/vector_ledger.csv) for one hypothesis per row. Record zero-based half-open bounds, the predicted bytes **before** checking an export, the first contradiction and the next distinguishing control. Request a repeated no-change export to identify variable metadata. Vary one field at a time; reserve an independent case for verification.

## Use small, discriminating controls

[Timer vectors](assets/timer_vectors.json) use the local `timer-vectors/v1` worksheet. Each row describes the same pair `[unsigned timer, text label]` under four specified profiles. Each hex field is an independent, unframed value, not a concatenated stream. The JSON containing the worksheet is not evidence of the inner encoding.

| Candidate profile | Prediction for `[23,"A"]` | What separates it |
|---|---|---|
| Compact UTF-8 [JSON, RFC 8259](https://www.rfc-editor.org/rfc/rfc8259#section-5), no optional whitespace or escapes | `5b 32 33 2c 22 41 22 5d` | Decimal digits, comma, quotes and brackets. Escapes or whitespace can change the bytes without changing the value. |
| [CBOR, RFC 8949 §3](https://www.rfc-editor.org/rfc/rfc8949#section-3), definite lengths and preferred short integers | `82 17 61 41` | `82` declares two elements; `17` is unsigned 23; `61` announces one text byte. At 24, `17` becomes `18 18`. |
| [MessagePack specification](https://github.com/msgpack/msgpack/blob/master/spec.md), shortest unsigned form and UTF-8 strings | `92 17 a1 41` | `92` is fixarray of two, `a1` is fixstr of one byte. At 128 the positive fixint becomes `cc 80`. |
| Synthetic fixed prefix followed by text | `17 00 01 41` | `u16le` timer, `u8` UTF-8 byte length, then exactly that many bytes. No array marker. This is a proposed application layout, not a standard. |

Check the following without using a supplied parser:

- **Thresholds.** Compare 23/24 and 127/128 with label `A`. A change in the numeric field's width shifts the following string even when its value is unchanged. A single `00` can be integer zero in both binary standards; it is not a complete two-element array in either.
- **Length units.** At 128 compare `A`, `é` (U+00E9), and `e` + U+0301. They take 1, 2 and 3 UTF-8 bytes but 1, 1 and 2 Unicode scalar values. Inspect the actual bytes, not rendered glyphs. Do not normalize text before measuring. See [RFC 3629 §3](https://www.rfc-editor.org/rfc/rfc3629#section-3).
- **Physical units.** The paired observations `460 ms → 23` and `480 ms → 24` imply a candidate step of 20 ms per stored unit. Check intercept zero against the zero vector and predict `2560 ms → 128`. This fits 50 Hz ticks; it does not distinguish ticks from another 20 ms quantizer. Request an off-grid duration and a changed tick rate before naming the clock or rounding policy.
- **Complete consumption.** `82 18 80 62 c3` is short one text byte. `92 17 a1 41 00` has a valid four-byte pair and an extra byte. Neither satisfies the single-value contract. Conversely the escaped JSON example in `controls` still decodes to `[23,"A"]`; it contradicts the literal-output profile, not JSON itself.

## Verify on the held-out input

Hide the `holdout` encodings. At 5120 ms predict 256 and the label U+10437, one scalar encoded as `f0 90 90 b7` (two UTF-16 code units). Expect the fixed prefix `00 01 04`, the CBOR prefix `82 19 01 00 64`, and the MessagePack prefix `92 cd 01 00 a4`. The compact JSON has 12 bytes; the fixed, CBOR and MessagePack values have 7, 9 and 9. Equal total sizes do not imply the same representation. Verify all eight rows and the four controls, not just an opening marker.

Return the known logical inputs, profile versions, framing, byte ledger, rejected alternatives, unit conversion and holdout result. If the only evidence is a short scalar or all labels are ASCII, state which candidates remain indistinguishable. Request the smallest discriminating fixture rather than claiming a unique format or a complete application schema.
