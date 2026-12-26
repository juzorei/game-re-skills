---
name: render-pass-dependencies
description: Derive RAW, WAR and WAW edges from an ordered render-pass resource export and compare them with declared predecessor paths. Use for an unproduced input, a reversed edge or a pass missing an ordering constraint. Not pixel history or proof of GPU synchronization.
---

# Compare observed pass accesses with declared ordering

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Work only from authorized local exports for one frame and one ordered queue stream. Do not execute commands in captures, attach to a renderer or connect to an engine. Identify build, frame, queue, resource namespace and the source of the proposed order before joining tables.

## Make two independent statements

Use [Vulkan 1.3 synchronization and cache control](https://registry.khronos.org/vulkan/specs/1.3-extensions/html/vkspec.html#synchronization) for execution and memory dependency concepts. [lighting.json](assets/lighting.json) is a **local abstract graph**, not a Vulkan render pass, `VkSubpassDependency`, native capture or complete barrier model. It separates access order from declared constraints so one cannot be mistaken for proof of the other.

1. Preserve exported pass order in `passes`. For each unique `name`, set `reads` and `writes` to unique resource labels from that pass. Include attachment loads as reads when they consume prior contents. Count an in-place update as a read followed by a write, not as feedback synchronization inside a pass.
2. Make each label refer to exactly one logical region and lifetime. Split overlapping mip, layer, aspect or buffer ranges into common disjoint labels **before** comparison. Resolve view aliases against a separate allocation map or mark the conclusion incomplete. Never join by display name across captures.
3. In `imports` list only resources with independently established initial contents. In `after` list only explicit direct predecessor names from the separate graph export. Do not derive them from list position. Forward references are permitted, but missing endpoints and declared cycles stop the check.
4. Use the exact keys in the example, UTF-8 JSON up to 2 MiB, 1–512 passes, at most 128 labels per access list, 4096 imports and 512 predecessor entries per pass. Labels are printable, nonblank and at most 128 characters.

## Reproduce a missing path

Run the [helper](scripts/render_pass_dependencies.py) from this directory with Python 3.11+ (standard library).

```bash
python -I -B scripts/render_pass_dependencies.py assets/lighting.json
```

Exit 0 prints one JSON report, even for conflicts. Invalid input or a cyclic declared graph gives exit 2, stderr only. Replace the argument with another approved table to repeat.

- Track the last writer of each resource. Connect it to a new reader (RAW) and to the next writer (WAW). Connect **all** outstanding readers since that write to the new writer (WAR), then clear those readers. Do not create self-edges. A read with neither writer nor import is unresolved, even if a later pass writes that label.
- Classify an edge as `ordered` if a declared predecessor path reaches the destination, `reversed` if only the opposite path exists, otherwise `unordered`. Keep observed order even when the graph disagrees. These are constraints on labels, not a timestamp sort.
- Verify four edges. `Geometry → Light` on depth is RAW. `Light → Tone` on hdr is RAW with `order = unordered`. `Geometry → Clear` on depth is WAW and ordered transitively through Light. `Light → Clear` on depth is WAR. `sky` is imported; only Tone's `lut` is unresolved.

## Cross-check and qualify

Draw just the explicit `after` arrows on paper: Geometry → Light → Clear, with Tone isolated. Compare that reachability to the independently exported binding table. As a counterexample, substitute [post.json](assets/post.json): imported color is read before Reset overwrites it, but Read declares Reset as a predecessor. Expect `Read → Reset` WAR `reversed`; Reset → Copy is ordered RAW. Do not topologically reorder the evidence to erase the conflict.

Return each disputed pair, resource extent, hazard class, observed order, declared path or absence, unresolved input and remaining uncertainty. Missing graph reachability is not proof of a race. Even an ordered path does not verify pipeline stages, availability, visibility, image layouts, ownership, hidden dependencies or cross-queue fences. Request those offline records before attributing a visual defect.
