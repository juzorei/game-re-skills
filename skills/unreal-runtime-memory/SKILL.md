---
name: unreal-runtime-memory
description: Sample a known Actor and process memory in a UE5 C++ Debug or Development build you control. Use for “why does UsedPhysical grow in PIE?”, “is this pooled actor still hidden?”, “what changed after level streaming?” or checking actor state against a memory report. Not for package dependencies, external process reads or SDK offsets.
---

# Compare UE5 actor state with process memory

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use a development project the user controls or existing diagnostics from that project. Never attach to an unrelated process. Use `unreal-asset-dependencies` if the actual question is whether a package reached the build.

## Establish a comparable run

Record engine version, build configuration, platform, map, streaming state and whether this is an editor, Play In Editor (PIE) or standalone run. Single-process PIE can include several worlds, the editor, previews and unrelated caches. A rise in process memory is not a measurement of a single actor. Prefer a standalone Development build for a gameplay baseline.

Pick one actor the project already tracks, a unique ID for its lifetime, and a repeatable transition. Use the same world, session and observation point before and after the change. A later actor with a recycled display name is not the same object.

## Sample on the game thread

1. Copy [RuntimeMemorySample.h](templates/RuntimeMemorySample.h) into the private part of a project module using `Core`, `CoreUObject`, `Engine` and `Json`. Add `Json` to the module's private dependencies if necessary. Include the header in the observer's `.cpp`. Use the same build guard as the helper.
2. Keep a `TWeakObjectPtr<AActor>` in the observer rather than a strong reference that prevents collection. Resolve it at the checkpoint. The target needs a valid root component; a missing root is not a height measurement of zero.

```cpp
#if UE_BUILD_DEBUG || UE_BUILD_DEVELOPMENT
FString Payload;
if (RuntimeMemorySample::Capture(ObservedActor.Get(), TEXT("lift-1"),
                                 TEXT("dock-1"), 10, Payload))
{
    UE_LOG(LogTemp, Display, TEXT("%s"), *Payload);
}
else
{
    UE_LOG(LogTemp, Warning, TEXT("Actor observation unavailable"));
}
#endif
```

3. Save only the complete JSON payload, without log decoration. Repeat at sample `11` with the same session and actor, after streaming has settled. Do not poll `GetStats()` every tick. A failed capture is not an empty roster. If an actor is expected to disappear, verify its lifecycle through the owning project's registry and capture a complete roster separately.
4. `world_z` is the root's world-space Z coordinate (normally cm); record any world-origin shift. `hidden` reports the actor flag, not occlusion, component visibility or tick state. [UsedPhysical](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Core/FGenericPlatformMemoryStats) is process physical memory **in bytes**. An unavailable zero reading is omitted. Do not substitute `PeakUsedPhysical` or system-wide available memory.

## Verify and deliver

Example: `lift-1` moves from Z 100 to 350 while the flag stays false and `used_physical` goes from 536870912 to 545259520. The deltas are +250 world units and +8 MiB **for the process**. A second observation in the same session with an idle lift and the same memory increase would weaken any attribution to movement.

Use `runtime-snapshot-diff` to verify the pair. Cross-check the actor with a known debug display and compare repeated settled checkpoints, ideally before and after returning to the original map. To narrow unexplained growth, ask for a matching owner-generated Memory Insights trace or memory report. Return the build context, actor state, signed process delta, measurement gaps and what the control run showed. Never infer a leak or retained allocation owner from one pair.
