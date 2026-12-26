---
name: unreal-cook-comparison
description: "Compare two same-target Unreal Engine cook inventories by long package name. Reconcile added, removed and resized package bytes separately from chunk reassignment, including multi-chunk packages. Not a dependency traversal or a staged container diff."
---

# Reconcile two Unreal package cooks

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use authorized offline exports from the user's own project only. Do not start a cooker, open a project, parse registry binaries or extract containers. A single package's dependency path belongs to `unreal-asset-dependencies`, not this comparison.

## Gate the comparison

Read Epic's Unreal Engine 5.4 [Cooking Content](https://dev.epicgames.com/documentation/en-us/unreal-engine/cooking-content-in-unreal-engine?application_version=5.4) and [Preparing Assets for Chunking](https://dev.epicgames.com/documentation/en-us/unreal-engine/preparing-assets-for-chunking-in-unreal-engine?application_version=5.4) for the distinction between target cooked content and logical chunk assignments.

1. Establish completed snapshots of the same engine patch, platform, build configuration, roots, cultures, plugin mounts, exclusions, chunk rules under study and cook mode. Record the intended change. An iterative log containing only rewritten packages is not a full snapshot.
2. Require the same package-level byte metric and sidecar inclusion policy in both exports. Do not mix source size, estimated memory, cooked bytes and compressed staged container sizes. Carry those conventions in `profile` and in the handoff. Only mark `coverage` as `all-cooked-packages` when independently confirmed.
3. Normalize to [cl80](assets/cl80.json) and [cl81](assets/cl81.json). These are invented JSON records, not native Unreal manifests. Use exactly `engine`, `target`, `profile`, `coverage`, `revision`, `packages`. Every row has a mount-qualified long `package`, unsigned integer `cookedBytes`, and `chunks` as a set expressed by distinct nonnegative integer IDs. `[]` means explicitly no listed assignments; unknown is not empty.
4. Count each package once, regardless of chunk count. Use slash-separated ASCII letters, digits, underscores and hyphens in this profile. Retain plugin mounts. Reject object suffixes, case collisions and changed casing rather than merging rows. Never match by basename.

## Reproduce the two ledgers

From this skill folder, use Python 3.11+ (standard library only).

```sh
python -I -B scripts/compare_cooked_packages.py assets/cl80.json assets/cl81.json
```

The helper only reads the named UTF-8 inputs. Success writes one JSON report to stdout (exit 0); malformed or unsupported input writes a diagnostic to stderr only (exit 2).

Subtract cl80 from cl81. Partition by long package name before comparing retained rows. `resized` and `reassigned` may overlap; the latter never contributes a second size. Compare chunk sets by difference, not position.

- `/Game/UI/Sign` adds 180 bytes across its **one** package row, not 360 for chunks 0 and 1. `/Game/Audio/Rain` removes 250.
- `/Game/World/Hill` grows by 150, loses chunk 0 and gains 3 while retaining 2. `/Game/Props/Rock` only moves from 0 to 1. `/Fog/FX/Mist` is unchanged in measured fields.
- Expect `totals.before = 1400`, `totals.after = 1480`, `totals.delta = 80`. Check `180 - 250 + 150 = 80` without summing chunk memberships.

## Independent control and handoff

Use a separate package-count/byte summary with the same metric to confirm both totals. Check a stable multi-chunk control against an independently exported assignment list. As a negative control, reverse Hill's old chunk order on a copy and compare to the old snapshot: zero lost or gained IDs and zero byte delta are required.

Return revision and profile, coverage, byte ledger, assignment ledger and any missing control. Report “absent from this cook”, not “deleted”. Membership does not prove physical duplication, a download delta, staging, loading or why a package was selected. If the profiles differ, stop before ranking package regressions.
