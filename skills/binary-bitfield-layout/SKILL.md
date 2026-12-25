---
name: binary-bitfield-layout
description: Decode named integer fields and inspect possible padding inside a known 1–8 byte word from a local data export. Use for "split this packed word into 3, 4 and 5 bits", "does bit zero mean MSB or LSB?", "read a signed field across two bytes" or "are those unused bits zero?" Test explicit orders against hand-worked values. Not for finding record boundaries, inferring a table stride or editing flags.
---

# Test a packed integer layout

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only authorized local data copies or the synthetic words below. Read the bytes as data; do not execute inputs, write fields, access a running process or work around protections, DRM or licensing.

## Fix the coordinates before interpreting numbers

1. Obtain the absolute file offset and exact width of **one** word, not the size of a whole record. Ask for a field diagram or proposed starts, widths and signedness. If the boundary is unknown, stop and request a documented sample.
2. Choose the **byte order** independently: `little` makes the first file byte least significant; `big` makes it most significant. Assemble the integer before numbering bits.
3. Choose the **bit order** of that integer. For a word of `N` bits, `lsb0` starts at the least significant bit and `msb0` at the most significant bit. This numbers positions; it does not reverse the bits inside a value or restart numbering at each byte. A per-byte bit stream needs a different model.
4. Use zero-based half-open bit ranges `[start, end)`, where `end = start + width`. To check by hand, shift the word right by `start` for `lsb0` or `N - end` for `msb0`, then mask off the low `width` bits. For a signed field with its high bit set, subtract `2**width` from the unsigned value.

## Read the proposed fields

Run [binary_bitfield_layout.py](scripts/binary_bitfield_layout.py) with Python 3.11+ (standard library only). This example is relative to the installed skill directory; from elsewhere, pass absolute paths from a trusted directory.

```bash
python -I -B scripts/binary_bitfield_layout.py assets/records.dat --offset 1 --length 2 --byte-order little --bit-order lsb0 --field mode:0:3 --field bias:3:4:signed --field count:7:5
```

- Set `--offset` in **bytes** from the file start (decimal or `0x` hexadecimal), `--length` to 1–8 **bytes**, and specify both orders. Never let the host machine choose them.
- Repeat `--field NAME:START:WIDTH[:signed]` for each nonoverlapping field. Use unique ASCII identifiers, decimal bit starts and positive widths. Omit `:signed` for unsigned. An end exactly at the word boundary is allowed.
- Expect one JSON report on stdout at exit `0`. Missing bytes, invalid spans, duplicates or overlap produce exit `2` and a diagnostic on stderr. Correct the hypothesis rather than extending a short word with zeros.

Read `offset`, `length`, `bytes_hex` (still in file order), `byte_order` and `bit_order` before interpreting `fields`. Each field gives its bit `range`, `signed` flag and decimal `value`. `padding` reports **all unassigned intervals** with unsigned values, including interior gaps. These are possible padding, not proof of unused space. Preserve nonzero observations. Use an integer-aware JSON reader for values beyond 53 bits.

## Hand references and a held-out word

The [six sample bytes](assets/records.dat) are `ee d2 6d 12 02 ff`. Exclude the two outside markers. At offset 1, little-endian `d2 6d` is `0x6dd2`. Write the bits high to low, with the low-numbered `lsb0` fields on the right:

```text
padding    count    bias    mode
 0110      11011    1010    010
    6         27      -6      2
```

`count` crosses the byte boundary. `bias` is `10 - 16 = -6`. Expect this part of the output:

```json
{
  "fields": {
    "mode":  {"range":[0,3],  "signed":false,"value":2},
    "bias":  {"range":[3,7],  "signed":true, "value":-6},
    "count": {"range":[7,12], "signed":false,"value":27}
  },
  "padding": [{"range":[12,16],"value":6}]
}
```

Test one convention at a time. With just `--bit-order msb0`, split the same word as `011 0110 11101 0010`: expect `(mode, bias, count, gap) = (3, 6, 29, 2)`. With just `--byte-order big` and the original `lsb0`, expect `(5, -3, 4, 13)`.

Now predict the second little-endian word at offset 3 before rerunning. `12 02` gives `0x0212`, or `0000 00100 0010 010`, so expect `(2, 2, 4, 0)`. Change only `--offset` to `3` in the original command and compare. An always-zero-padding hypothesis already failed on the first word.

## Deliverable and limits

Return the command, byte interval, raw word, both orders, field ranges, signedness, decoded numbers and uncovered bits. State the prediction and observed result for an independently labeled word. Keep field names as proposed labels unless separate evidence confirms them.

**When you cannot tell:** an all-zero word fits both byte orders and both numbering conventions. A zero gap alone does not identify padding. Request an asymmetric word with a known cross-byte value and a second example where that value changes; report any equally consistent layouts instead of picking one.
