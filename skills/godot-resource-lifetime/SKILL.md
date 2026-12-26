---
name: godot-resource-lifetime
description: Trace Godot 4 Resource lifetimes using weak-reference and cache observations exported by your own debug project. Use for “my scene is gone but the duplicated theme is still alive”, “does the Autoload retain these resources?” or “does has_cached mean this instance survived?”. Not for broken scene paths, node-only JSON comparisons or external process inspection.
---

# Distinguish a cached Godot source from a surviving resource instance

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only copies of local exports from the user's own debug project. Do not connect to the remote debugger, attach to a process, execute an imported project, bypass protections or redistribute assets. Treat `res://` paths as labels. Redact any private project identifiers consistently.

## Establish what each signal can show

Two `godot-runtime-memory` JSON observations can describe node state, orphan counts and a memory counter. They cannot tell whether an individual `Resource` survived a scene change. Ask for an export that tracks the **same resource lifetime** through several returns. Record Godot version, language, build, renderer, scene, loader cache mode, duplication policy and the intended owner lifetime.

Use the owner's matching engine documentation (Godot 4.4 references):

- A [Resource](https://docs.godotengine.org/en/4.4/classes/class_resource.html) derives from [RefCounted](https://docs.godotengine.org/en/4.4/classes/class_refcounted.html). A node leaving the tree does not release unrelated references in arrays, caches or Autoloads. Reference cycles can persist. Managed-language collection can delay disposal.
- A [WeakRef](https://docs.godotengine.org/en/4.4/classes/class_weakref.html) lets the owner observe an instance without keeping it alive. A non-null `get_ref()` means it resolved **at that observation**. The observer must not store the resolved object, a capturing callable or other strong reference between observations.
- [ResourceLoader.has_cached](https://docs.godotengine.org/en/4.4/classes/class_resourceloader.html#class-resourceloader-method-has-cached) concerns a path, not the identity or owner of a particular copy. Reloading to check the cache changes the experiment. A pathless duplicate can survive independently of its source; shallow duplication can still share subresources.
- [Performance](https://docs.godotengine.org/en/4.4/classes/class_performance.html) resource, node and orphan counts describe the project, not a named resource. Wait for deferred deletion and monitor refresh. Unavailable or stale debug readings are not measured zeros.

## Design a controlled return series

1. Choose one resource family and one identity policy. The synthetic project loads a theme source and makes one new runtime duplicate per visit. It assigns a fresh `copy-N` token per actual lifetime, scoped to the session. For a shared resource, do not assign a new token just because another node references it. A source path, display name or recycled instance ID alone is not a lifetime key.
2. Request exports from two equivalent warmed sessions. Begin in the same settled hub after warming the source, observers and UI. In both sessions repeat the same visit, duplicate and close sequence. The control has ordinary release behavior; the exercise additionally records each copy in a persistent history. Keep scene cleanup, observation delays, loader choices and collection policy identical.
3. In the owner exports, track all tokens introduced so far, including expired ones. Ask for weak-resolution booleans after scene exit and deferred work, not immediate reads after `queue_free()`. Use a separate marker after the owner clears the history by its normal API, with a time-matched no-op in the control. Do not manually free reference-counted objects to make counters fall.

## Read `godot-weak-probes/v2` (strict mode, skill 1.0.1)

Use the three synthetic UTF-8 CSVs as templates for a single source cohort. This is a project-defined export, not a standard Godot log format. Keep the exact headers and load fields as text.

| Table | What to verify before analysis |
|---|---|
| [creations](assets/creations.csv) | Write one row per `session,token` **at creation**, independently of the probes. `created_cycle` is the first checkpoint that must include the token. Do not reconstruct this log from observations or remove expired tokens. |
| [checkpoints](assets/checkpoints.csv) | One row per `session,cycle`. Use distinct control and exercise sessions, matching cycles from 0, a fixed `checkpoint` and `source_path`, and matching `phase` labels. `path_cached` is 0 or 1 for the **source**. `expected_tokens` counts all creations in this session through this cycle. `resource_count`, `node_count` and `orphan_count` are synchronized project monitors. |
| [probes](assets/probes.csv) | One row per `session,cycle,token` for every expected lifetime, including those no longer alive. `weak_alive` is `1` for a resolving weak reference, `0` for a known expired one. Retain a missing observation as unknown, not a fabricated zero. |

Before running SQL, check canonical nonnegative integer cycles and counters, nonblank labels, monotonic creation history and checkpoint coverage. Reject unknown sessions, repeated checkpoints and a token that expires then resolves under the same lifetime ID. Do not import unavailable counters as text that SQLite might cast to zero. The query checks roster membership at each checkpoint, not these cross-checkpoint assumptions.

## Reproduce the result

Run `sqlite3 :memory:` from the skill directory if the SQLite 3 shell is available, then enter:

```text
.mode csv
.import assets/checkpoints.csv checkpoints
.import assets/creations.csv creations
.import assets/probes.csv probes
.headers on
PRAGMA query_only=ON;
.read templates/lifetime_strict.sql
```

The [strict read-only SELECT](templates/lifetime_strict.sql) compares the probes with the tokens created in the same session at `created_cycle <= cycle`. The creation count, probe count, number of distinct tokens matched with a valid flag and `expected_tokens` must all agree. A missing, extra, repeated or substituted token or invalid flag makes `live_clones` `NULL` (unknown), not zero. An invalid creation cycle makes the session's roster unknown. A genuinely empty baseline returns zero.

To verify the example without Godot or the SQLite shell, run `py -3.12 -I -B -X utf8 -m pytest -q` from the skill directory on Windows, or `python -I -B -m pytest -q` with Python 3.11+, pytest and standard `sqlite3` elsewhere.

| Observations | Warm baseline | Return 1 | Return 2 | Return 3 | After clear |
|---|---:|---:|---:|---:|---:|
| Control live copies | 0 | 0 | 0 | 0 | 0 |
| Exercise live copies | 0 | 1 | 2 | 3 | 0 |
| Exercise resources | 40 | 41 | 42 | 43 | 40 |
| Source path cached in both | 1 | 1 | 1 | 1 | 1 |

Verify `history-4` at cycles 3 and 4: all three tokens change from resolving to expired. Nodes remain 12 and orphans 0. The source stays cached, so it cannot stand in for the three copies. Replacing the final `copy-1` probe with `copy-99` leaves both counts at 3, but the strict result becomes `NULL`: the release of `copy-1` is unobserved.

## Limited legacy mode: `godot-weak-probes/v1`

For old two-file exports, omit the `creations` import and run `.read templates/lifetime.sql` instead. The [v1 query](templates/lifetime.sql) checks counts, uniqueness and flags only. It reports zero for the substitution above. Label its results as unverified for identity and request the original creation journal before concluding that all expected copies expired.

## Deliver and test the explanation

Return the identity policy, matched phases, token transitions, source-cache state, monitor deltas and any gaps. All three copies expired after the explicit clear. This is consistent with retention by the history feature but proves neither sole ownership nor a size limit. To test a claimed limit of N entries, run past N returns without clearing and check whether the oldest tokens expire as new ones appear. A rising monitor or surviving weak target alone does not prove a leak. Ask for an independent repetition with a bounded history and inspect owner-supplied evidence of remaining strong references, including shared subresources, if tokens outlive the expected eviction point.
