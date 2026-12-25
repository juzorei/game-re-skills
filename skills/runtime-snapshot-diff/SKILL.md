---
name: runtime-snapshot-diff
description: Compare two local JSON debug snapshots exported by the user's own Unity, Unreal or Godot game during one session. Use for "diff these runtime snapshots", "which object fields changed between samples?", "which IDs appeared or disappeared?" or "how did allocated bytes change?". Not for save files, live inspection, memory dumps or network capture.
---

# Compare runtime snapshots

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only two existing, local JSON debug exports from the user's own game or the synthetic examples below. Do not access processes, dumps, networks, proprietary formats, protections or DRM. If the exports are missing, ask for them rather than collecting data.

## 1. Check the inputs

Request `before.json` and `after.json`, each containing one UTF-8 JSON object. Require all five top-level keys. The contract is the same for all three engines:

```json
{"engine":"unity","session":"lab-1","sample":1,"memory_bytes":{"allocated":1048576,"reserved":2097152},"objects":[{"id":"crate-1","fields":{"active":true,"world_y":1.5}}]}
```

- Match `engine` exactly (`unity`, `unreal` or `godot`) and require the same nonblank `session`. Both `sample` values must be nonnegative integers; the second must be larger. A sample number is not elapsed time.
- Treat `memory_bytes` as a map of named counters to nonnegative integer bytes or `null` (unavailable). Check that the exporter used the same counter definitions in both samples. Do not sum potentially overlapping categories.
- Accept any number of `objects`, including zero. Require a unique, nonblank string `id` and a `fields` object of flat JSON scalars per entry. Confirm IDs are stable and not reused within the session. Check that the same object filters and field units apply; matching names alone cannot verify this.
- Reject duplicate keys and non-finite numbers. Do not repair data by guessing values or renumbering IDs.
- Check precision errors at export time. For each decimal or exponent token, the CLI compares its decimal value with the decimal value printed by Python's float conversion. `0.1` is accepted, but `9007199254740992.0` → `9007199254740993.0` would collapse to one float, so the second input triggers exit `2` instead of an empty diff. Ask for another export from the original data: use exact integers such as `9007199254740993`, or strings for exact decimal **fields**. Keep `sample` and measured byte counters as integers. This check cannot recover digits already rounded by the exporter.

## 2. Run the read-only comparison

Use [runtime_snapshot_diff.py](scripts/runtime_snapshot_diff.py) with Python 3.11+ and the standard library. From this skill's directory, run the synthetic [before](assets/before.json) and [after](assets/after.json) pair:

```bash
python -I scripts/runtime_snapshot_diff.py assets/before.json assets/after.json
```

Substitute the two local export paths in chronological order. From another trusted directory, use absolute paths for the script and inputs. Exit `0` returns one JSON report on stdout, even for an empty diff. On exit `2`, report the stderr diagnostic and request corrected input; do not infer a partial comparison.

## 3. Interpret and verify

1. Confirm `engine`, `session` and `sample` in the report. Check `added_ids` and `removed_ids` by membership, not array order. Appearance or disappearance in an export does not prove creation or destruction.
2. Read `field_changes` by shared ID and field name. An omitted `before` or `after` key means the field was absent on that side; explicit `null` is a value. Booleans differ from numbers, while `1` and `1.0` compare equal. Fractional numbers use Python float precision.
3. Inspect `memory_bytes` for both readings. Verify `delta = after - before` in bytes. An absent or unavailable reading means **no delta**, not zero. A positive delta alone does not establish a leak.

For “Did the crate move and did memory grow?”, verify the example against both source files. Expect this answer:

> Unity, `lab-1`, samples 1 to 2: `crate-1.world_y` changed from 1.5 to 2.5. `spark-1` appeared and `dust-1` disappeared. Allocated bytes increased by 4,096 (1,052,672 minus 1,048,576). Reserved bytes were unavailable in sample 2. These snapshots do not establish a leak or attribute the increase to any object.

## Deliverable

Return the command and JSON report, then summarize the sample pair, ID changes, changed fields and signed byte deltas. Flag missing readings and unverified assumptions. For a suspected trend, request additional comparable exports at the same point in repeated gameplay cycles.
