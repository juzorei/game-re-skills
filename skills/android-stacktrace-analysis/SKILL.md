---
name: android-stacktrace-analysis
description: Interpret an R8-minified Java or Kotlin Android exception from your own release using its exact mapping.txt, raw stack and offline Retrace output. Use for "what source line is p.a.a(SourceFile:13)?", "which frame wrapped the exception?" or "why did Retrace return alternatives?" Not for native tombstones, APK size comparison, restoring source or guessing names without the build mapping.
---

# Retrace an Android release stack using its own R8 mapping

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only the owner's local managed exception text, same-build mapping, source excerpts and existing tool output. Never upload a mapping or stack, inspect a process, open or run an app, retrieve other parties' symbols, investigate vulnerabilities or work around protections. Request sanitized text instead of an APK. Native addresses and ANR thread dumps require different evidence.

## 1. Prove the build match before translating names

Ask for the application ID, flavor/build type, version code, exact shipped CI artifact or release ID, source revision, R8 version when available, and the mapping archived **with that artifact**. Check mapping identifiers recorded in the crash pipeline or release manifest when available. A matching version code, a fresh rebuild from the same source, a plausible name or the newest mapping is insufficient. If provenance conflicts, stop attribution and request the matching mapping. You can still describe exception structure without asserting original names.

Preserve the original stack order and spacing, thread label, exception types, `Caused by`, `Suppressed`, source tokens, line numbers and `... N more`. Redact personal values, file paths and arguments in messages without changing frame syntax. Keep mapping metadata comments intact: they can describe versions, inlining or source file information. Ask whether the reporting system already retraced any frames. Do not retrace known original frames a second time.

## 2. Obtain a reproducible offline Retrace result

Ask for the owner's existing output from an Android SDK Retrace version compatible with the mapping. Record its version and diagnostics. For the bundled files, the equivalent invocation **for the build owner**, relative to this skill folder, is shown below. It is a provenance example, not a request to launch SDK tools or application code.

```text
retrace assets/mapping.txt assets/crash.txt --verbose
```

Mapping comes first, then stack; `--verbose` can add return types and parameter lists to distinguish overloads. Ask for standard output and warnings separately. If frames with log prefixes remain unchanged, compare the owner's raw and normalized lines. Keep the original as evidence. Treat an unsupported mapping-version warning, truncated text or unrecognized frames as an unresolved translation, not a successful match.

Use the [Android R8 Retrace guide](https://developer.android.com/tools/retrace) for command syntax and [R8 mapping format](https://r8.googlesource.com/r8/+/refs/heads/main/doc/retrace.md) for metadata, frame expansion and version semantics. For real optimized stacks, prefer compatible Retrace output over hand substitution. A mapping is not a copy of the source or local variable values.

## 3. Correlate exception blocks and frames

1. Separate the outer failure from each cause and from suppressed exceptions. Within a block, the first frame is nearest the recorded throw site; subsequent frames are callers. Expand `... N more` only as the shared tail of the enclosing exception if the original tail exists. Do not treat it as N unknown additional crashes.
2. Pair each obfuscated class and method **within that class** with its translated frame(s), line and signature. Mark framework frames, library frames without mappings and missing source positions separately. One optimized frame can represent an inline call chain. Preserve all frames in that chain; alternative translations are different possibilities, not successive calls.
3. Select the deepest relevant cause and its first attributable application frame as a **diagnostic lead**. Also identify the wrapper or boundary that surfaced it. A throw site need not be where the bad state originated. Kotlin synthetic methods, suspend state machines and async handoffs can obscure logical callers. Never invent missing callers or coroutine history.
4. Verify against the pinned source revision, independent build symbols or a second owner-supplied trace. If the source line is outside the named method or the caller disagrees, revisit provenance, inlining, source positions and frame parsing before suggesting any fix.

## 4. Work the synthetic checkpoint failure

Read the [build record](assets/build-record.txt), [raw crash](assets/crash.txt) and [mapping](assets/mapping.txt). Both inputs cite or are linked to `waypoint-318-r2`; `r1` shares the version code but is not interchangeable. Predict the following semantic frames, not a tool-specific output layout. These are hand-checkable synthetic rows, not a captured SDK run.

| Exception block | Raw frame | Expected original frame | Evidence |
| --- | --- | --- | --- |
| Outer `IllegalStateException` | `p.b.b:9` | `SaveLoader.open(String):50` | Mapped range 8–9 corresponds to 49–50 |
| Outer caller | `p.c.c:2` | `MapMenu.onOpen():32` | Single position |
| Cause `IllegalArgumentException` | `p.a.a:13` | `TileCodec.decode(String):88` | 13 lies in 12–14, not the integer overload's 16–17 |
| Cause caller | `p.b.a:4` | `SaveLoader.restore(String):41` | Single position |
| Cause caller | `p.b.b:8` | `SaveLoader.open(String):49` | Entry point to restore, not the wrapper line |

For these simple equal-length ranges only, verify `87 + (13 − 12) = 88`. Do not generalize the arithmetic to inlined or rewritten mappings. The shared final frame is `MapMenu.onOpen():32`. Now compare the predicted overload and callers with the independent [source index and incomplete control](assets/source-and-control.txt). The line-less control `p.a.a(Unknown Source)` alone cannot choose between the two `decode` overloads. The complete stack locates a rejection, not the bad label, its producer or proof of corruption.

Return the verified build pair, redacted exception chain, raw-to-original frame table with uncertainties, mapping/tool provenance and independent check. Ask for the smallest discriminating follow-up, such as a same-build trace with line information or a sanitized input-category record from the failing checkpoint. Do not publish the full mapping or sensitive crash text.
