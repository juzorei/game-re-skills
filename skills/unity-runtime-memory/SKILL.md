---
name: unity-runtime-memory
description: Read a known GameObject's live state and Unity allocator counters inside your own C# Editor or Development Build. Use for “why did reserved memory stay high?”, “does this pooled object actually deactivate?”, or capturing a reproducible Mono or IL2CPP development snapshot. Not for .meta links, player binaries or external process access.
---

# Read a Unity object and its memory context

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use code in a project the user controls, or work from their existing profiler exports. Do not attach to another process. If the only input is a prefab and `.meta` files, use `unity-yaml-references` instead.

## Ask a falsifiable question

For “does unloading the inventory release these objects?”, distinguish deactivation, destruction and allocator reuse. Record the Unity version, build target, scripting backend, development flags, scene, checkpoint and the pool policy. Keep Editor and player results in separate sessions. Compare the same platform and backend; don't compare a Mono Editor allocation to an IL2CPP player as if only the scene changed.

## Take a sample

1. In a development-only copy, use [RuntimeMemorySample.cs](templates/RuntimeMemorySample.cs). It accepts an existing `GameObject` reference. Supply a stable game-defined ID per lifetime, a fresh session label per run, and increasing sample numbers. Never reuse a slot name for a replacement instance without a generation suffix.
2. Call on the main thread at a known checkpoint, e.g. from a persistent observer after pool checkout or return. Use a separate observer: `LateUpdate` on an inactive target will not run. Guard the call site as well as the helper so a release build does not reference a missing class.

```csharp
#if UNITY_EDITOR || DEVELOPMENT_BUILD
string json = RuntimeMemorySample.Capture(crate, "crate-1", "lab-1", 10);
Debug.Log(json);
#endif
```

3. Copy only the JSON payload to a local UTF-8 file. At the next checkpoint sample `11` with the same live reference and session. The template rejects a destroyed object, a non-finite position or unavailable counters; do not turn an invalid reference into an “inactive” observation. For a full roster, collect all tracked IDs at each checkpoint and sample global counters once, not once per object.
4. Warm up the observer and repeat an idle control. Sampling and formatting allocate memory themselves. Avoid per-frame logging, forced collections or unloading assets during the baseline unless they are the explicit experiment.

## Interpret a pair

`active` is `activeInHierarchy`, not `activeSelf`. A disabled parent can make it false. `world_y` is the world transform, not a local offset. From the [Profiler API](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Profiling.Profiler.html), `allocated` is used Unity allocator memory and `reserved` is the pool held for allocations, both in bytes. Neither is a per-object size or the process's resident memory. Do not add them.

| Checkpoint | crate-1 active | allocated | reserved |
|---|---|---:|---:|
| 10, visible | true | 12582912 | 16777216 |
| 11, returned to pool | false | 10485760 | 16777216 |

The crate still resolves and is inactive. Allocated memory fell 2 MiB; reserved stayed at 16 MiB. This is consistent with reuse, **not** proof that the crate accounted for 2 MiB or that the pool leaked. Run `runtime-snapshot-diff` on the two exports to check signs and matched IDs.

## Verify and deliver

Cross-check the state in the Inspector or a known debug assertion, and the counters against a nearby frame in the Memory Profiler on the same target. For suspected retention, repeat load/return cycles after warm-up and compare retained instance counts and references in owner-provided Memory Profiler snapshots. Return sample IDs, observed field changes, signed byte deltas, measurement context and the next observation that would disprove the hypothesis.
