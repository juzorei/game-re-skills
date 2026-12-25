---
name: unreal-asset-dependencies
description: Trace why an Unreal Engine map, material or Data Asset is missing after cooking or migration. Use with exported Asset Registry edges, Reference Viewer reports and cook manifests for “what still references this package?”, “why isn't this in the build?” or “which dependency pulled this in?”. This is package analysis, not runtime offsets.
---

# Trace an Unreal package through a build

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use authorized editor reports and exported manifests. Don't open untrusted projects, unpack protected archives or assume an arbitrary `AssetRegistry.bin` has a stable schema. Ask for a readable export with package identifiers and relationship types.

## Choose the question and the evidence

| Question | Start with | Check against |
|---|---|---|
| Why does this map need a texture? | Map → dependencies | A path of typed edges |
| What could break if a package disappears? | Target → referencers | Reverse traversal back to relevant roots |
| Why is a package absent in a build? | Expected roots and dependency policy | Same-platform cook and staging manifests |

1. Record engine version, project revision, target platform, cook profile, selected roots, plugin mounts and export filters. Separate editor-only references and on-disk vs in-memory snapshots. If the export is just an asset list, it proves membership, not edges.
2. Keep raw identifiers next to canonical package names. `/Game/Props/Chair.Chair` identifies an object in `/Game/Props/Chair`; preserve the object and subobject portions for diagnostics. Keep `/PluginName/` distinct from `/Game/`. Treat `/Script/` references separately from content packages. Do not guess a redirect just because two basenames match.
3. Normalize **package dependency** arrows to `source → required package`, recording hard vs soft and game vs editor-only when present. Keep management and searchable-name relationships separate; neither is proof of a runtime load. If a report lists referencers, reverse those edges exactly once.
4. Walk from each selected root with a visited set and predecessor links. Preserve a short witness path, handle cycles and report the first package absent from the relevant manifest. Repeat for optional edges only when requested. A soft reference can be cooked explicitly; it is neither proof of inclusion nor proof of exclusion.
5. Compare registry, cook, staging and installed chunk membership as **different stages**. Cooked but not staged calls for packaging evidence; staged in an optional chunk calls for a mount/install check. A missing hard edge in a filtered report does not rule out dynamic loading.

## Worked example: missing sign texture

Normalized editor export (illustrative CSV, not a prescribed engine format):

```csv
source,target,kind
/Game/Maps/Port,/Game/Props/Sign,hard-game
/Game/Props/Sign,/Game/UI/T_Sign,soft-game
/Game/Maps/Port,/Game/UI/T_Debug,editor-only
```

For the same revision and platform, cook and staging lists both contain `Port` and `Sign` by full package name, but not `T_Sign`. Hard-game traversal reaches two packages including the root. Adding soft-game edges reaches three. The first absent package is `/Game/UI/T_Sign`, reached by a **soft** edge. `T_Debug` is not an expected runtime dependency. The evidence does **not** establish why the cook omitted `T_Sign`.

## Verify and deliver

Trace back from `T_Sign` to `Port` in the reverse graph. Check the active Asset Manager rules, explicit cook lists, platform exclusions and relevant log lines if provided. Repeat against a known-good build with identical export filters. If the package is present there, identify the first differing stage rather than assuming an asset was deleted.

Return the root, direction, filter policy, witness path with edge kinds, per-stage membership (`yes / no / unknown`), and one targeted next check. Route a general startup log without package data to `game-log-triage`.
