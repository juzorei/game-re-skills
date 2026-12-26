---
name: zip-entry-inventory
description: "List a local classic ZIP by central-directory index, including duplicate names, local payload ranges, storage methods and declared sizes. Use to reconcile local headers or data descriptors with the directory without extracting, decompressing or comparing builds."
---

# Inventory ZIP entries without opening members

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only your own plain local copies or authorized offline exports. Treat inputs as data: do not execute them, work on protections, look for vulnerabilities or perform cryptanalysis.

## Read the directory first

Use PKWARE *APPNOTE.TXT* §§4.3.7–4.3.12, 4.3.16 and 4.4. Record the original byte length and export tool. Treat names as labels only: never join them to local paths, extract members or load their contents. Preserve ordinal positions even when names repeat.

1. Locate the end-of-central-directory record in the last `22 + 65535` bytes. Require the declared comment to end at EOF, one unambiguous record, disk numbers zero, equal counts and `directory_offset + directory_size` at its start. Do not infer entries from arbitrary `PK` bytes.
2. Walk exactly the declared count of 46-byte central headers plus name, extra and comment lengths. Read little-endian fields. Decode bit-11 names as strict UTF-8 and others as CP437 under this profile. Preserve case and separators. A trailing slash marks `directory` by convention only.
3. Follow each local offset. Check signature, raw name, flags and method. Compute `start = offset + 30 + local_name_length + local_extra_length`; use the **central compressed size** for the exclusive stop. Local and central extra lengths need not match.
4. Without bit 3, compare local sizes and stored CRC fields to central values. With bit 3, allow zero placeholders or matching fields, then check a 12-byte descriptor with or without a preceding four-byte signature. Exclude it from payload bytes. Check disjoint local record extents before the directory.
5. Return central order, exact decoded-name duplicate groups, local ranges, method IDs, descriptor status, CRC labels and both size totals. Totals include every entry, not one per name. Keep raw and compressed totals separate from archive length.

## Reproduce the duplicate

Run the read-only [helper](scripts/zip_directory_ledger.py) from this skill directory on the synthetic [sample](assets/bundle.zip) with Python 3.11+ (standard library only).

```bash
python -I -B scripts/zip_directory_ledger.py assets/bundle.zip
```

Success returns one JSON object on stdout (exit 0). On input or profile errors, report the stderr diagnostic (exit 2, no JSON); do not guess missing values.

`a.txt` occurs at indices 0 and 2 with ranges `[35,37)` and `[104,107)`. Entry 1 is `b/`, with an empty payload. Both totals are 5 bytes, not 3. Check against the packer's ordered manifest rather than a filename-keyed dictionary.

As an independent byte check, the three local records occupy `3×30 + (5+2+5) + 5 = 107` bytes. Three central records occupy `3×46 + 12 = 150`; a 22-byte end record gives 279 bytes. Gaps in other archives are not member data by default.

## Bound the claim

Use classic single-disk stored (0) or DEFLATE (8) copies only, up to 64 MiB, 16,384 entries and 1 MiB of combined central names. Stop on split, protected, ZIP64-sentinel or ambiguous layouts. Extra fields, Unicode overrides, attributes and contents are opaque. Agreement of stored CRC values is not a payload CRC calculation. Do not infer identical content, filesystem collisions, extraction order or which duplicate an application will select.
