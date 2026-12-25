---
name: native-dependency-analysis
description: Compare one native library's exported direct dependency names with the contents of your local build package. Use for "which shared library did our package omit?", "does the bundle include the requested SONAME?" or "is that missing DLL expected from the OS?" Separate packaging gaps from unknown system availability. Not for running a loader, comparing ABI types, managed assembly references or resolving mod load order.
---

# Check a native package against direct imports

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only exported lists from the user's own local builds and release packages. Do not run or load any inspected module, invoke `ldd`, search the host, access a live process or work around DRM or licensing. Treat every listed name as text, never as a path to open.

## Establish what was promised

1. Get the exact package revision, target OS, architecture and variant. Take one module's **direct, required** names from an existing build export: ELF `DT_NEEDED`, PE import descriptors or Mach-O required dylib install names. Don't turn weak, optional, delay-loaded or transitive requirements into known startup failures. Record them separately.
2. Use the actual shipped manifest, not the build tree. List only advertised names and verified shipped aliases for the same target. Preserve version suffixes, case and install-name prefixes. If the two producers use different naming conventions, reconcile the exports first. No host-specific folding or path expansion occurs.
3. Classify each requirement by deployment policy: `package` means the release must supply it; `system` means the platform is expected to supply it; `unknown` means no policy evidence. Do not classify by a familiar filename alone.

## Compare two UTF-8 JSON exports

Follow [imports.json](assets/imports.json) and [package.json](assets/package.json) exactly. The first object has `module`, `target` and `imports` (unique `{name, source}` rows). The second has the same `target` and a `provides` list of unique names. Use nonempty, unpadded printable strings. Empty lists are valid only for a confirmed complete inventory. Keep manifests small enough to fit in memory.

Run [native_dependency_analysis.py](scripts/native_dependency_analysis.py) from the installed skill folder with Python 3.11+ (standard library only). From another trusted directory, pass full paths. Only the two JSON files are read.

```bash
python -I -B scripts/native_dependency_analysis.py assets/imports.json assets/package.json
```

Exit `0` returns one JSON object on stdout, including gaps. An unreadable file, duplicate name or key, wrong schema or different target returns exit `2` with a diagnostic on stderr and no partial comparison.

## Example and control

Expect this partition of the four direct names:

```json
{
  "module": "libroute.so",
  "target": "linux-x64",
  "matched": ["libgrid.so.1"],
  "missing_from_package": ["libink.so.2"],
  "system_unverified": ["libc.so.6"],
  "unknown_provider": ["libweather.so"]
}
```

Check the manifest: `libink.so.1` is not the requested `.2`. Only the package obligation is demonstrably missing from this list. Exact presence takes precedence over expectations, so `matched` also includes a system name if actually listed. Check any such packaging choice against policy; presence does not prove which file a loader would select.

For a positive control, compare a separate manifest that also provides `libink.so.2`. Predict that only this name moves to `matched`. For a negative control, use the original list with the wrong target: expect exit `2`, not a list of missing libraries.

**When you cannot tell:** the package cannot establish whether `libc.so.6` exists on the target, or who should ship `libweather.so`. Request the target's approved runtime inventory and deployment contract. Even complete name coverage does not check architecture, symbol versions, search rules or indirect dependencies.

## Deliverable and sources

Return the module, target, command, four groups, policy evidence and a follow-up check per unresolved name. Verify that the groups are disjoint and total the number of direct imports. Do not diagnose a loader failure from a name match alone.

Consult the [ELF dynamic section](https://gabi.xinuos.com/elf/08-dynamic.html), [Microsoft PE import tables](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format) or [Apple Mach-O load command definitions](https://github.com/apple-oss-distributions/xnu/blob/main/EXTERNAL_HEADERS/mach-o/loader.h) for the source of each declared name.
