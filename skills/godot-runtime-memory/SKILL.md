---
name: godot-runtime-memory
description: Observe a live Node3D, static memory, node count and orphan nodes from GDScript in your own Godot 4 debug project. Use for “memory climbs after changing scenes”, “did queue_free finish?”, “where do orphan nodes come from?” or comparing runtime state with the Debugger Monitors panel. For broken .tscn paths use godot-scene-references.
---

# Check Godot node lifetimes and memory

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only the user's own debug project or supplied monitor exports. No external process access. Record the Godot version, build type, renderer, scene, and whether nodes are intentionally pooled or held by an Autoload.

## Separate the questions

- Did a specific node remain valid, visible in the hierarchy and at the expected world position?
- Did nodes leave the `SceneTree` but remain alive? Children of a detached subtree can still have a parent. Check `get_parent()` separately if parentage matters.
- Did memory return to a stable baseline after the same transition was repeated?

These are distinct. `remove_child()` detaches a node; it does not free it. `queue_free()` schedules deletion, so an immediate read is not a post-deletion measurement. A reference-counted resource can also outlive the node that displayed it.

## Capture at comparable checkpoints

1. Put [runtime_memory_sample.gd](templates/runtime_memory_sample.gd) in a trusted Godot 4 project. From an observer that survives the transition, pass a known `Node3D` on the main thread. A persistent camera rig makes a good control. Use one stable ID per lifetime, a fresh session per run and a monotonic sample number. `@tree` is reserved for global counts.

```gdscript
const Probe = preload("res://runtime_memory_sample.gd")

func report(rig: Node3D, sequence: int) -> void:
    if OS.is_debug_build():
        var payload := Probe.capture(rig, "rig-1", "harbor-1", sequence)
        if not payload.is_empty():
            print(payload)
```

2. Record a warm baseline, load and unload one scene, wait for deferred deletion and the next monitor refresh, then sample again. The [Performance reference](https://docs.godotengine.org/en/stable/classes/class_performance.html) notes delays of up to one second for some monitors. Check for stable readings rather than assuming an exact one-frame delay. Keep just the JSON object per file, not the console prefix.
3. An empty return is an error, not an empty tree. For a deliberately freed node use the persistent control to collect counters, and check the old reference separately with `is_instance_valid()` before any access. Never substitute a replacement node under the old ID.
4. Compare files with `runtime-snapshot-diff`. `memory_bytes.static` comes from `MEMORY_STATIC`; unavailable readings are `null`, not evidence of zero use. Node and orphan counts live under `@tree.fields`, not in the byte totals. A visible flag reports hierarchy visibility, not whether a camera drew the node.

## Worked example and controls

```text
sample   phase           static bytes   nodes   orphans
20       hub, warm          8388608       42       0
21       level loaded      12582912       68       0
22       hub, settled       9437184       42       3
```

Compare 20 to 22: +1 MiB, unchanged tree count and three more orphans. That is a reason to inspect detach/reparent paths, **not** proof of three leaks. In a debug run, compare the remote scene tree with the Debugger's Monitors and, if available, `Node.print_orphan_nodes()` from the controlled project. Account for intentional pools before attributing ownership.

## Deliverable

Give the state and monitor deltas, checkpoint timing, unavailable metrics, and the result of a second cycle and an idle control. A plateau and steady growth imply different follow-ups. If only a release export with zero debug-only counters exists, ask for a debug capture instead of guessing.
