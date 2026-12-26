---
name: binary-string-pools
description: "Audit deduplication in a known NUL-terminated UTF-8 pool with resolved byte offsets. Separate repeated pointers, physical duplicate records, equal targets at different offsets and legal suffix references. Compute unique byte coverage, not codec discovery or ID lookup."
---

# Distinguish duplicate storage from shared string suffixes

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only your own plain local copies or authorized offline exports. Treat inputs as data: do not execute them, work on protections, look for vulnerabilities or perform cryptanalysis.

## Fix the pool contract first

Use a plain, bounded pool export and its consumer's ordered **pool-relative byte offsets**. Confirm from the format definition that records are consecutive UTF-8 byte sequences terminated by one NUL, with no alignment gaps or null sentinel, and that references may begin at any code-point boundary. RFC 3629 defines UTF-8. If the codec, offset base, ID mapping or length unit is still uncertain, establish it first; this audit cannot choose those rules.

## Keep four questions separate

1. Walk from byte zero to each NUL. Require strict UTF-8 for the entire pool, including unused records. A physical record includes its terminator. Group byte-identical physical records by start (`physical_duplicates`), whether referenced or not.
2. Preserve consumer slot order. Reject offsets outside the pool or on UTF-8 continuation bytes. Group repeated offsets (`aliases`) with zero-based slots; these are repeated references, not multiple stored copies.
3. Assign each distinct offset to its physical record. A later offset in the same record is a suffix with the same exclusive end (`suffixes`). A reference directly to its NUL resolves to the empty string. Compare target slices including NUL across **distinct offsets** (`equal_targets`); do not normalize Unicode or fold case.
4. Sum each target length once per slot for `logical_bytes`. For `covered_bytes`, union the ranges: within each touched physical record the earliest referenced byte through its NUL covers every shorter suffix. List records with no reference anywhere inside as `unreferenced_starts`. A suffix-only record may still have an uncovered prefix.

## Account for six consumers

Run the read-only [helper](scripts/pool_sharing.py) from this skill directory on the synthetic [sample](assets/labels.dat) with Python 3.11+ (standard library only).

```bash
python -I -B scripts/pool_sharing.py assets/labels.dat 0 0 3 8 21 24
```

Success returns one JSON object on stdout (exit 0). On input or profile errors, report the stderr diagnostic (exit 2, no JSON); do not guess missing values.

Pass offsets in slot order after the file, decimal or `0x`. The pool is `sunrise\0rise\0sunrise\0猫rise\0\0` where each `\0` denotes one zero byte. Starts are 0, 8, 13, 21 and 29. Slots 0 and 1 both point to 0. Physical records at 0 and 13 are equal, but only the first is referenced. Offsets 3 and 24 are suffixes and match the full record at 8. The three-byte character at 21 makes 24 valid and 22 invalid.

## Cross-check the byte budget

Expect logical `8+8+5+5+8+5=39` and union `8+5+8=21`. Independently subtract the untouched records of lengths 8 and 1 from the 30-byte export. Compare the three equal targets with the consumer's own exported label list. Report offset groups and coverage rather than dumping text.

Caps: 4 MiB, 65,536 physical records, 8,192 references and 16 MiB summed across distinct target slices. The 18-byte difference measures repeated coverage, **not** guaranteed space savings. Unobserved consumers may use apparently idle records. Sharing does not establish exporter intent or permission to merge, delete or rewrite references.
