---
name: hardware-register-map
description: Verify a documented register field map against saved examples from the user's own educational sensor. Use for "is this 12-bit reading signed?", "do these masks overlap?" or "can I trust the value when the ready flag is clear?". Check byte order, masks, status and scaling on paper, not live device access, undocumented registers, bus commands or calibration fitting.
---

# Verify documented sensor fields from saved snapshots

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use the published register description and inert, non-sensitive examples from the user's own educational sensor or the synthetic worksheet below. Never contact a device, issue read or write commands, probe undocumented addresses, investigate protections or handle secrets. Treat offsets as labels in the provided document, not as instructions to access hardware.

## 1. Establish a revision-specific contract

Get the exact model, document revision, register width, byte order, bit numbering, field widths, signedness, validity flags, scale and unit. Ask whether each saved byte pair belongs to one coherent sample. A partly updated or mixed-revision snapshot is not reliable even if its numeric value looks plausible. Do not guess missing bytes or assume that every reserved bit should be zero.

For this exercise use the [fictional ThermTile T1 document](assets/thermtile-t1.txt), [field table](assets/fields.csv) and [retained snapshots](assets/snapshots.csv). These are already labeled local records, not raw device memory or a bus trace. The [Open-CMSIS-SVD field specification](https://open-cmsis-pack.github.io/svd-spec/main/elem_registers.html#elem_field) explains register field offsets, widths and ranges. It does not define this sensor's scale, status rules or byte order.

## 2. Audit the map independently of observed values

1. Number assembled word bits from zero at the least significant bit. Convert an inclusive document range `msb:lsb` to `width = msb - lsb + 1`. Require `width > 0`, `lsb >= 0` and `lsb + width <= word_bits`.
2. Compute `mask = ((1 << width) - 1) << lsb`. Compare the result with every published mask, not just the mask of the field of interest. Check pairwise intersections. For overlapping aliases or mode-dependent layouts, require the documented active interpretation; never silently assign overlapping meanings.
3. For T1, expect reading `FFF0`, ready `0008`, reserved `0006` and fault `0001` (hex). Their pairwise ANDs are zero and their OR is `FFFF`. This covers 16 bits. In another document leave uncovered bits unknown instead of inventing a field.

## 3. Decode a retained example on paper

- Check the revision first. The T1 table uses exactly two hex digits per labeled byte. Assemble `word = low + 256 * high`. For T1 only, bit 3 must be set, bit 0 must be clear and reserved bits 2:1 must be zero. Record every violated condition. Do not report a temperature for unknown revisions, missing bytes or invalid status.
- Extract the unsigned field with `(word & mask) >> lsb`. Apply sign extension at the **field width**, not at the byte boundary: if the 12-bit result is at least `0x800`, subtract `0x1000`. Then multiply signed counts by `1/16` degC. Do not scale the whole word or include the flags in the value.
- Keep documented conversion and empirical calibration separate. Confirm the units with the revision document. A successful field extraction does not establish that a measurement is accurate or current.

## Example and verification

For “Why does this saved sample look like a large positive temperature?”, start with B: low `68`, high `FF` give `FF68`. Its low nibble is `8`, so ready is set with no fault or reserved bits. The extracted field is `FF6` = 4086 unsigned, hence `4086 - 4096 = -10` counts or **-0.625 degC**. For A, `1908` gives `190` hex = 400 counts or **25 degC**.

Classify C, D and E separately: fault, not ready, and nonzero reserved bits. Each has the same reading bits as A but must not yield a temperature. H has A's bytes and a different revision; the map cannot be assumed to apply.

Predict F and G before checking [expected.csv](assets/expected.csv). The 12-bit endpoints are `800` and `7FF` hex, giving -2048 and +2047 counts, or **-128** and **127.9375 degC**. Compare all eight dispositions and blank cells with the key. Reverse-check a valid example arithmetically: the signed count modulo 4096 must equal the extracted field. This is a consistency check, not an instruction to construct or transmit register values.

## Deliverable

Return the document revision, byte and bit conventions, field ranges, independently calculated masks and coverage. For each saved observation give the assembled word when applicable, status evidence and valid signed value with unit, or the reason for withholding it. Identify the smallest missing source detail if byte coherence, revision, sign convention or validity policy cannot be confirmed.
