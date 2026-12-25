---
name: binary-endianness-analysis
description: Test little-endian and big-endian interpretations of known integer fields at fixed offsets in a local data export. Use for "which byte order gives the documented count?", "check a second known value" or "why do both orders match?" Separate sample evidence from control probes. Not for discovering field boundaries, reading individual bit flags or swapping bytes in a file.
---

# Test byte order with independently known values

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Work only with authorized, plain local data copies or the synthetic fixture. Do not execute or edit inputs, access a running process, analyze cryptography or work around protections, DRM or licensing.

## Fix the hypotheses first

1. Ask for the file offset, integer width, signedness, units and exact known value for each field. Record **where that value came from**: an exporter log, documented example or independently counted records. A plausible number obtained by decoding these same bytes is not a reference value.
2. Group only fields expected to use a common byte order. A file header and a payload from another producer can legitimately differ. Use separate runs for separate hypotheses.
3. Reserve a nonoverlapping, independently known field as a control. Prefer bytes that differ when reversed. A one-byte field, all zeros or a palindrome such as `5a 5a` cannot discriminate. Physical separation alone does not prove independence.

## Test a prediction before inspecting the control

Run [binary_endianness_analysis.py](scripts/binary_endianness_analysis.py) with Python 3.11+ (standard library only) from the installed skill folder. Elsewhere supply absolute paths from a trusted directory. Only the named byte spans are interpreted.

```bash
python -I -B scripts/binary_endianness_analysis.py assets/counts.dat --sample 1:u16:0x1234
python -I -B scripts/binary_endianness_analysis.py assets/counts.dat --sample 1:u16:0x1234 --control 3:u32:255
```

Repeat `--sample OFFSET:TYPE:VALUE` and optionally `--control OFFSET:TYPE:VALUE`. Offsets are absolute, zero-based **bytes**. Use Python integer notation with automatic base detection: decimal without leading zeroes, or `0x` hexadecimal, `0b` binary or `0o` octal. For example, `0b1:u16:0o11064` is another spelling of `1:u16:4660`. Types are `u8`, `u16`, `u32`, `u64` or the signed two's-complement `i` equivalents. Do not substitute floats, varints or bit numbering. Retain full integer precision for 64-bit values.

Exit `0` returns one JSON report on stdout even when the observations disagree. Overlap, duplicate probes, out-of-file spans, out-of-range expected values or invalid inputs give exit `2` and a stderr diagnostic, not partial evidence.

## Read the evidence

For each entry in `probes`, compare `bytes_hex` in file order, the known `expected`, both decoded values and `matches`. `sample_orders` and `control_orders` are the orders supported by **every** probe in their respective groups. Null control orders mean no control was used; `[]` means the group supports neither order consistently.

- `result` is the intersection across the groups. `little` or `big` states which single order fits these observations, not a file-wide guarantee.
- `ambiguous` means both orders fit. `inconsistent` means neither common order fits. Check the offset basis, data type, scale, sample provenance and possible mixed regions. Do not use a majority vote.
- Call a prediction independently corroborated only when the sample alone selected one order and the control independently selects the same one. If only the control breaks a tie, it is the first discriminating evidence, not a confirmation.

## Worked example and deliverable

In [counts.dat](assets/counts.dat), the fixture author supplied a tag of `0x1234` at byte 1 and a separate count of 255 at byte 3. The first probe reads `34 12`: `0x12 * 256 + 0x34 = 4660` little-endian, versus `13330` big-endian. Predict `ff 00 00 00` for the count under the little-endian hypothesis. The second command should include:

```json
{"sample_orders":["little"],"control_orders":["little"],"result":"little"}
```

Verify the alternate count is `4278190080`. As a falsification check on the synthetic input, change only the declared control expectation to that value: expect `inconsistent`, not a silent switch to big-endian.

**When you cannot tell:** run only `--sample 8:u16:0x5a5a` on the same file. Both orders give 23130. Request an asymmetric known value, not another identical marker.

Return the commands, field assumptions and sources, raw bytes, both readings, prediction, control outcome and remaining alternatives. Check Python's [integer byte conversions](https://docs.python.org/3/library/stdtypes.html#int.from_bytes) and [standard byte orders and widths](https://docs.python.org/3/library/struct.html#byte-order-size-and-alignment) for the numerical conventions.
