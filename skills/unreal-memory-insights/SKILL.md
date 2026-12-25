---
name: unreal-memory-insights
description: Analyze allocation lifetimes, tags and symbolized allocation sites from your own UE5 Memory Insights exports. Use for “which allocations were still live after streaming out?”, “why do new live bytes exceed net growth?” or comparing repeated map returns against an idle trace. Not for two Actor JSON snapshots, a package dependency graph or connecting to a running game.
---

# Separate live allocations from churn in UE5 exports

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use copies of local, owner-generated project exports only. Do not connect to a trace server, attach to a process, open proprietary binaries or bypass protections. Keep raw traces and symbols private. Replace user and machine paths with consistent labels before sharing results.

## Check that a lifetime question is answerable

Ask which allocations should end when the map returns to a settled state. Two `unreal-runtime-memory` JSON samples report a known Actor and process `UsedPhysical`. A process delta cannot identify an allocation site. A memory report with only category totals cannot reconstruct individual allocation and free times either.

Use the owner's matching [Memory Insights documentation](https://dev.epicgames.com/documentation/en-us/unreal-engine/memory-insights-in-unreal-engine?application_version=5.5) (UE 5.5 reference). Request exported allocation rows and checkpoint times from the same recording. Record engine version, build and matching symbols, platform, allocator, standalone versus PIE, map, trace coverage, bookmark clock and active filters. Keep PIE and standalone separate. If stacks are unresolved, use an explicit unresolved bucket and limit attribution to the available tag, not a guessed function.

1. Require continuous allocation **and free** coverage from before the warm baseline through the last checkpoint. A late trace start, dropped events or a callstack-only excerpt can hide baseline allocations or frees. Request a complete owner export rather than treating missing data as a live object.
2. Match independent control and exercise sessions from the same build. Warm the map, caches and observer first. Mark cycle 0 in a settled hub. Repeat a load, stream-out and return in the exercise run; use time-matched idle intervals in the control. Match streaming completion, deferred work, collection policy and world state before each marker. Keep interventions in separate runs.
3. Compare lifetime intervals, not raw allocation volume. For a marker `T`, count a block when `alloc_us <= T` and `T < free_us`, or no free was observed through a fully covered end. An allocation freed at the marker is absent. A short-lived spike between markers is churn, not a survivor at either endpoint.

## Prepare the `unreal-lifetimes/v1` worksheet

These are normalized UTF-8 CSV tables for a small, consistently filtered population, not a native `.utrace` parser or a promise about UE column names. Copy the exact headers from the synthetic project exports. Use one clock per session and integer microseconds without changing event order. If timestamps round onto a boundary or event ordering is uncertain, move the marker to a quiet interval or report the ambiguity.

| Table | Required evidence |
|---|---|
| [checkpoints](assets/checkpoints.csv) | One row per `session,cycle`. Use `series` = `control` or `exercise`, one session each, the same `checkpoint` label and matching consecutive cycles starting at 0. `at_us` increases within each session. |
| [allocations](assets/allocations.csv) | One row per `session,lifetime`. Use an allocation event ID, not a reusable address. `alloc_us` is the start, `free_us` is the exclusive end or literal `open` for a verified unfreed interval at trace end. Use a nonnegative `size_bytes`, one leaf `tag` and one consistent allocation `callsite` per block. |

Validate IDs, labels, record widths and exact nonnegative integer units before importing. Every allocation must belong to a listed session. Reject duplicate keys, unknown ends, frees before allocation and missing cycles. Represent a resize as separate non-overlapping lifetimes only if supported by the source events. Do not combine parent and child tag totals. Keep integer times, byte sizes and sums within SQLite's signed 64-bit range. The query casts text; it does **not** validate a malformed export.

## Run the read-only query and verify

From the skill directory, use an empty in-memory SQLite 3 database. If the SQLite shell is available, run `sqlite3 :memory:` and enter:

```text
.mode csv
.import assets/checkpoints.csv checkpoints
.import assets/allocations.csv allocations
.headers on
PRAGMA query_only=ON;
.read templates/live_at.sql
```

Alternatively, reproduce the bundled case with `python -I -B -m pytest -q tests/test_unreal_memory_insights.py` (Python 3.11+, pytest and standard `sqlite3`; no engine or shell needed). The [SELECT template](templates/live_at.sql) uses one row per checkpoint and tag/site pair. A zero for an absent bucket is meaningful only when both sessions cover the same complete filter. For large exports, narrow to a comparable site or tag before applying this worksheet.

For the synthetic `Inventory::BuildRows` site, verify:

| Series | Live blocks at cycles 0–3 | Live bytes | New live bytes since cycle 0 |
|---|---|---|---|
| Control | 1, 2, 2, 2 | 1024, 2048, 2048, 2048 | 0, 1024, 1024, 1024 |
| Exercise | 1, 2, 2, 3 | 1024, 3072, 4096, 6144 | 0, 2048, 4096, 6144 |

At 3,000,000 µs the exercise baseline block has just been freed; at 4,000,000 µs `rows-3` has just started. The 32,768-byte exercise scratch allocation spans neither return. The final 6144 new live bytes are **not** the net increase: the old 1024 bytes left. Exercise grew 5120 bytes, control 1024, a difference of 4096. `World / Hub::Start` stays at 8192 bytes in both sessions.

## Deliver a falsifiable observation

Return the recording context, marker rule, time window, coverage limits, tag/site, count and byte sequences, control-adjusted change and source lifetime IDs. Cross-check one interval against the owner's active-allocation view with matching filters. An allocation stack identifies where a block was allocated, not who still owns it. Growth is not proof of a leak or an explanation of process residency. Ask for longer matched returns past the expected cache limit and an owner-side eviction or release check. If later frees appear, revise the lifetime claim.
