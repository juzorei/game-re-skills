---
name: abi-compatibility-diff
description: Assess the native ELF ABI of two versions of your own shared library for existing compiled clients. Use for "abidiff is clean on our stripped builds; is that enough?", "did a public struct layout change?" or "same exported names but a different ABI?" Check type coverage with a known control. Not for managed API lists, loader dependency checks or comparing implementation bytes.
---

# Review a native ABI change with a type control

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Limit the review to the user's own local ELF releases, their matching debug artifacts, public declarations and saved comparison reports. Do not execute or load either release, inspect a live process, analyze vulnerabilities or work around DRM or licensing.

## Set up a directional comparison

Ask whether an existing client built against **old** can consume **new**. Record release IDs, target triple, architecture, ABI flags, calling convention, packing, standard library ABI, public headers and supported interface. Confirm both libraries represent the same target and role. Separate a deliberate architecture change from an ABI regression.

1. Record available public symbols and versions, then establish whether each library has usable **type** evidence. Check for matching embedded or separate DWARF, or another type format actually supported and read by the installed libabigail. Match separate files to their own releases. A stripped file may still have matching external debug data; an unrelated debug file is not a substitute.
2. Prefer the archived `abidiff` output and exit status. If the trusted offline tool is already available, compare only local copies with `abidiff old/libtile.so new/libtile.so`. These are illustrative paths, not bundled executables. Record tool version, stderr, filters, suppressions and exactly which debug inputs it found. Do not install tools or fetch symbols. If coverage is unclear, ask for the build system's type-aware report.
3. Without usable type information, the tool may compare only ELF symbols. A removed or version-changed export can still matter. Unchanged symbol names do **not** test parameter types, record sizes, member offsets or calling conventions. If one side lacks comparable type information, qualify the entire type comparison.

## Read both the status and the evidence

Interpret the documented status as a bit mask. Treat error (`1`) or usage (`2`) bits as a failed comparison first. Bit `4` reports an ABI change; bit `8` marks a change classified as incompatible by the tool, often together as `12`. A change without bit `8` still needs review. Zero means no detected change **within coverage**. Investigate unexpected statuses instead of treating every nonzero code as a break.

Trace each reported type through a public interface used by the consumer. Distinguish a client-allocated record from an opaque handle that only the library creates. Record concrete evidence: export, parameter, reachable type, old/new size and offsets with units. Do not treat an internal type change alone as a public incompatibility.

## Check the comparison itself

Use [synthetic layouts and observations](assets/type-control.json) as a paper exercise. The status values are test vectors, not guaranteed output wording or classifications for every tool version. Never pass this JSON to `abidiff`.

- **Identity control:** old against itself should show no changes. A difference here invalidates the comparison setup.
- **Type-only control:** both libraries export the same C name `tile_read`. A client supplies `const struct Tile *`. Widening `weight` from 16 to 32 bits shifts `flags` from byte 6 to 8. The new last member ends at byte 10; four-byte alignment rounds size to 12 instead of 8. Verify `64 → 96` size bits and `48 → 64` offset bits by multiplying by eight.
- **Coverage check:** a symbol-only run reports zero in this vector; a type-aware run exposes the changed record. If a supposedly type-aware comparison misses this known public change, do not clear the release. Recheck type availability, selected headers and suppressions. A separate removed-export control (`12`) checks the symbol comparison, not type coverage. An unreadable input (`1`) gives no ABI verdict.

**When you cannot tell:** if only the stripped pair and a zero status are available, report “no reported symbol change; type compatibility unverified.” Request matching type data and the known-change control for the same configuration. Even a clean type-aware run cannot verify behavior or every client assumption.

## Deliverable and primary sources

Fill the [comparison template](templates/abi-check.json) in the answer. Include old-to-new direction, coverage on each side, control outcomes, consumer impact and the smallest check that could resolve uncertainty. For the example, a caller allocating the old eight-byte record cannot rely on the new layout despite the stable C name.

Consult the [libabigail abidiff manual](https://sourceware.org/libabigail/manual/abidiff.html) for fallback behavior, options and return codes, and the [DWARF 5 standard](https://dwarfstd.org/dwarf5std.html) for type and member descriptions.
