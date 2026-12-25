---
name: binary-record-layout
description: Infer a fixed-size record layout from several plain offline game data exports. Use for “what's the stride of this item table?”, “is this little-endian?”, “which bytes store the quantity?” or “my parser drifts after the first row”. Start with a bounded table, not a whole container or a running process.
---

# Recover a record layout

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Work on copies of permitted, unprotected data files. Ask for an editor export if the data is protected or packed. Use `chunked-file-map` first if the table boundaries are unknown.

## Measure before naming fields

1. Record the file version, the table's **file offset**, its exclusive end and how the row count was obtained. Ask for two exports with different counts and one small controlled change to a known row. Keep a third sample out of the inference step.
2. If only the row count changes, test `stride = (bytes_B - bytes_A) / (count_B - count_A)`. Reject a zero denominator, fractional or nonpositive stride. Check `bytes - count * stride` across samples. A constant remainder suggests fixed overhead; it does not locate the header or prove there is no footer.
3. Split the candidate table at that stride. Align rows by a known **stable key**, not by index, if an editor can sort them. Look at the first, middle and last row. A length that changes when only a name changes points to variable-length data, not padding.
4. Compare the changed row with its control. For each candidate column, try explicit byte orders and widths against the known values. Use a value above 255 to distinguish adjacent bytes from a 16-bit field. Don't infer signedness from positive samples, floats from a single plausible value, or padding from zeros.
5. Before decoding, require `0 <= start <= end <= file_size`, `stride > 0`, and `0 <= count <= (end - start) // stride`. Account for leftover bytes explicitly. Decode with explicit layouts, never the host ABI. Do not allocate based on an unchecked count.

## Worked example: inventory export

The exporter documents a little-endian two-byte row count. Each line below is a separate file in hex. In B, the editor appends one row. In C, it changes quantity 3 to 259 for item 42.

```text
A  01 00  2a 00 03 00 80 01
B  02 00  2a 00 03 00 80 01  4d 00 05 00 00 02
C  02 00  2a 00 03 01 80 01  4d 00 05 00 00 02
```

`(14 - 8) / (2 - 1) = 6` bytes per row. B and C differ only at absolute byte 5, **row-relative** byte 3. The pair `03 00 → 03 01` is consistent with a little-endian word at `+2`, not an 8-bit quantity. The editor confirms item IDs 42 and 77; the two trailing bytes remain unnamed.

```python
from struct import Struct

row = Struct("<HH2s")  # provisional unsigned decoding; preserve the unknown bytes
sample = bytes.fromhex("01 00  01 01 00 02 fe 10")
assert row.size == 6
assert row.unpack_from(sample, 2) == (257, 512, b"\xfe\x10")
```

## Verify and deliver

Predict the held-out row's ID and quantity **before** checking the editor. The sample above should show item 257, quantity 512. Remove one byte from the test input in memory: the bounds check must reject it, not produce a shorter final row. Check an empty export as well.

Return the version, table range, row formula, columns (`relative offset / width / interpretation / evidence / uncertainty`), the held-out prediction and any unexplained bytes. If two layouts fit, give the smallest new observation that separates them instead of choosing one by convention.
