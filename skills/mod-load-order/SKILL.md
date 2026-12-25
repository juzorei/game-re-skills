---
name: mod-load-order
description: Sort an offline mod list using loader manifests and explain missing dependencies, incompatible versions, cycles and load-before/load-after rules. Use for “which mod loads first?”, “dependency loop”, “works alone but not in this profile” or “why won't the loader enable this mod?”. For two mods shipping the same path use mod-file-conflicts.
---

# Diagnose a mod dependency graph

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Read a copy of the active profile, manifest exports and loader rules. No plugin execution, downloads, activation, deletion or live profile edits. Preserve the current order as the baseline.

## Separate feasibility from ordering

1. Identify the loader and version. Ask for the enabled IDs, versions, manifest locations, platform/game compatibility and current priority order. Distinguish installed from enabled. Use canonical IDs, not display names. Flag duplicate providers before choosing versions.
2. Resolve mandatory requirements against the enabled set. Record `missing`, `disabled`, `incompatible version`, `ambiguous provider` or `unknown constraint syntax` separately. Use the loader's version rules, not lexicographic sorting (`1.10` vs `1.9`). Don't invent SemVer semantics. Two enabled mutually exclusive mods cannot be fixed by reordering.
3. Make an edge `A → B` mean **A must load earlier**. Translate `B after A` and `A before B` the same way. A requirement implies order only if the loader says so. Add optional edges only when the provider is enabled and the rule applies. Preserve whether an edge is required or advisory and its source line.
4. Sort mandatory edges by repeatedly choosing a zero-incoming-edge node, breaking ties by previous order, then ID. If nodes remain, find an actual closed path with a recursion stack or strongly connected components. A downstream node blocked by a cycle is not necessarily part of it. Include self-loops.
5. Apply advisory rules in documented priority order only when they do not create a cycle. Report ignored hints. A hard conflict, missing requirement or unresolved cycle means **no verified full order**; a partial order must say what it excludes. Don't drop required edges just to return a list.

## Worked example: the last mod is not the culprit

Normalized manifest excerpts for a loader where requirements imply order:

```text
Core  2.1   enabled
Map   1.0   requires Core >= 2.0; after HUD
HUD   1.0   after Map
Pins  1.0   requires Map; requires Icons
```

Assume both `after` rules are mandatory. `Map → HUD → Map` is a cycle. `Pins` is blocked by `Map`, but is **not** in that cycle. `Icons` is independently missing. Installing `Icons` alone cannot fix this profile.

If a corrected export removes `Map after HUD` and includes enabled `Icons`, one valid order is `Core, Icons, Map, HUD, Pins`. This is an example, not a change to the user's profile. If `Map after HUD` was only a hint, show the rejected hint instead of calling the hard constraints cyclic.

## Verify and deliver

Check each enabled ID occurs exactly once in a proposed full order. For every hard edge, verify `index(A) < index(B)`; recheck version requirements and exclusions separately. Show a concrete violating pair for the original order or a cycle with source lines. If available, compare the **effective** startup order in a fresh loader log, not just the UI list.

Return blockers first, then a candidate order and changes from the baseline. Keep load order distinct from file precedence: pass overlapping asset paths to `mod-file-conflicts`. If there are no manifest blockers but startup still fails, use `game-log-triage`.
