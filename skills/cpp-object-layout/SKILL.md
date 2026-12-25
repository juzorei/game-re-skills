---
name: cpp-object-layout
description: Explain padding, alignment and array stride in an owner's C++ standard-layout struct from a supplied compiler record-layout dump. Use for “why is sizeof 12 when the fields sum to 7?”, “is that gap a field?” or “does my file row have the same layout as the struct?” Not for finding unknown fields in a binary or deriving a file format from the host ABI.
---

# Keep native layout separate from the file contract

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Work only from the user's own declaration and compiler layout report, plus a separately supplied serialization rule. Use relative member offsets within the declared type, not process locations. If the file contract is absent, report the object layout only. If the compiler target or packing is missing, give the arithmetic as a hypothesis, not the layout of a particular build.

## Build two ledgers

1. Record compiler build, target ABI, language mode, active packing and explicit alignment, complete declaration and the report's units. Verify field widths for that target, not for the machine reading the report. Use [Microsoft's x64 type and storage layout](https://learn.microsoft.com/en-us/cpp/build/x64-software-conventions?view=msvc-170) for the sample target and the [C++ draft on layout support](https://eel.is/c++draft/support.types.layout) for the limits of `offsetof`.
2. For a plain standard-layout type, list each reported member start and its end `start + sizeof(member)`. The gap before the next start is internal padding **only** if no declaration or overlapping storage is omitted. Compute tail padding as `sizeof(T) - last_end`. Reconcile members plus gaps with `sizeof(T)` and compare the reported alignment with `alignof(T)`.
3. For this simple ABI example, predict a member start by rounding the preceding end up to the member's effective alignment; round the last end to the type alignment for array stride. Treat the compiler report as evidence, not the formula as a universal C++ rule. Stop on bit-fields, unions, non-standard-layout classes, bases, overlapping members or special packing unless the owner's report explicitly resolves them.
4. In a separate ledger, derive the file row from its documented order, widths, byte order and explicit gaps. Never infer disk padding from a compiler gap or serialize native padding. Do not change packing to force a match. Decode fields individually from the documented bytes.

## Worked example: one record, two layouts

Read the synthetic [TileRow declaration and assertions](assets/tile_row.cpp), [compiler layout excerpt](assets/tile_layout.txt) and [file vectors](assets/tile_file_vectors.json). The sample was compiled with MSVC 19.51.36248 for x64, C++17 and default packing. The file is a separately specified little-endian `tiles/v1` export with no header or suffix. Ranges are zero-based and half-open.

| Item | Native object | File row |
|---|---|---|
| `kind` | `[0,1)` | `[0,1)` |
| Internal gap | `[1,4)` | none |
| `tile_id` | `[4,8)` | `[1,5)` |
| `quantity` | `[8,10)` | `[5,7)` |
| Tail gap | `[10,12)` | none |
| Stride | 12 bytes, alignment 4 | 7 bytes |

The native field widths sum to 7. Add three bytes before `tile_id` and two at the end: `7 + 3 + 2 = 12`. The second native array element begins at relative byte 12, but the second file row starts at 7. The first file row `03 78 56 34 12 2c 01` decodes to kind 3, ID 305419896 and quantity 300. The three bytes following `03` are **part of the ID**, not disposable output padding.

## Reproduce and challenge the result

On the same toolchain, compile the supplied declaration without linking in a trusted x64 developer environment. A syntax check such as `cl /nologo /std:c++17 /Zs assets/tile_row.cpp` from this skill folder checks the static assertions. If the target differs, request its own report rather than weakening a failing assertion. Two native elements occupy 24 bytes.

Independently check `held-out-pair`: require the file size to be divisible by 7 before reading any complete set. From the skill directory, this standard-library check should print `[(3, 305419896, 300), (5, 257, 512)]`:

```bash
python -I -c "import struct; b=bytes.fromhex('03 78 56 34 12 2c 01 05 01 01 00 00 00 02'); print(list(struct.iter_unpack('<BIH', b)))"
```

The 13-byte `truncated` vector has six bytes after the first row; reject the file as incomplete rather than silently dropping a row. Return both ledgers, toolchain assumptions, assertion results and vector outcomes. `sizeof(T)` by itself cannot tell whether a seven-byte format exists, what its byte order is or whether an unexplained byte in a different export is padding.
