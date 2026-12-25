---
name: debug-symbol-resolution
description: Resolve an already captured stack from your own local ELF build using matching build IDs, archived symbols and documented frame coordinates. Use for "which debug file matches this crash?", "can I trust these file and line numbers?" or "why does addr2line show question marks?" Keep unresolved and inline frames explicit. Not for reading live memory, attaching a debugger or finding code locations in other software.
---

# Verify an offline symbolic stack

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only a saved text stack and local release artifacts from the user's own builds. Never attach to a process, read live memory, collect a dump, run the target, download symbols or work around protections, DRM or licensing. Redact source roots and personal paths from shared output.

## Establish identity before asking for lines

1. Preserve the original frame order, module key, recorded target, build ID and coordinate convention. For each module, obtain the crash manifest, archived image identity and separate debug-file identity. File names, timestamps and similar release numbers are not identity checks.
2. Use saved note exports, or inspect build-ID notes on trusted local copies with an already available offline reader such as `readelf --notes libroute.so` and `readelf --notes libroute.so.debug`. Compare the **entire** GNU build ID from all three sources and the target architecture. Never match by prefix. Reject a missing, mismatched or ambiguous identity before accepting a source line.
3. Require the crash producer to state that the supplied values are ELF **link-time virtual PCs** suitable for this image. A raw runtime PC, file offset, relative offset and return address are not interchangeable. If normalization or call-site adjustments are unclear, ask the build owner for normalized frames. Do not guess a base or subtract one from each value.

## Resolve without executing the program

Use a saved symbolizer transcript keyed by module, build ID and PC. Alternatively, with a trusted local GNU tool and an already verified debug file containing line information, look up one recorded PC at a time. Keep symbol lookup offline, with no external symbol service. This illustrates a local command, not a command for the JSON samples:

```bash
addr2line -e libroute.so.debug -f -C -i 0x1214
```

Preserve each returned function and file/line pair. With `-i`, record the inline chain from innermost to enclosing function under **one physical frame**. Do not inflate the physical stack depth. Treat `??` or a line of zero as missing evidence for that field. A known function with no source line is only partly resolved. Matching IDs cannot create missing line tables.

## Rehearse the join

Read the synthetic [saved stack](assets/stack.json) and [archived symbol records](assets/line-evidence.json). These are paper vectors, not binaries or debug files. Hand-match the target and IDs **before** reading any line record.

| Physical frame | Expected finding | Independent check |
| --- | --- | --- |
| 0, route | `Grid::inside` at `grid.cc:18`, inlined in `Route::step` at `route.cc:73` | All three IDs equal `1020304050607080`; keep both rows at index 0. |
| 1, paint | Unresolved: mismatched symbols | Last ID byte is `02` instead of `01`. Reject even a plausible recorded function. The PC happens to equal frame 0's PC. |
| 2, route | Unresolved: no line information | The IDs agree but the transcript says `??:0`. |
| 3, route | `Preview::tick` at `preview.cc:46` | Compare to the separate `source_cross_check` record at revision `route-r17`. |

Expect four physical frames: two resolved, one rejected by identity and one lacking a line. As a negative control, change the recorded route ID **on paper** by one digit. All three route lookups must then be withheld, even though the PC strings and paths still match.

## Deliverable and limits

Return an ordered [frame table](templates/frames.csv) with the original index, coordinate convention, three IDs, inline depth, source revision, resolution status and evidence or next step. Give the command or transcript provenance. Check at least one location against an independent source or line-map record for the same revision.

**When you cannot tell:** without matching symbols or a documented coordinate convention, preserve the original frame as unresolved and request that specific missing evidence. Even an accurately resolved top frame is not proof of the root cause; optimization, inlining and incomplete unwinding can affect the trace.

Consult the GNU manuals for [separate debug files and build IDs](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Separate-Debug-Files.html), [readelf notes](https://sourceware.org/binutils/docs/binutils/readelf.html) and [addr2line output](https://sourceware.org/binutils/docs/binutils/addr2line.html).
