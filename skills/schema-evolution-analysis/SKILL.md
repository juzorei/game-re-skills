---
name: schema-evolution-analysis
description: Test old-writer to new-reader and new-writer to old-reader compatibility using two local schema revisions and concrete counterexamples. Use for “will old clients reject an optional field?”, “can we roll back after adding an enum value?” or “both versions parse it but the delay changed”. Not for a field diff, binary format discovery or auditing individual migrated saves.
---

# Test both directions of a schema change

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only authorized local schema copies, plain example documents and documented reader policies. Never launch an analyzed reader, execute code or custom validators from an export, fetch remote references or bypass protections, DRM or licensing. Resolve references only from supplied local definitions; mark missing definitions as unknown.

## Name the writer and reader on every claim

Ask for the format and dialect, exact revisions, permitted writer outputs, reader rules for unknowns and omissions, units and any version dispatch. A reader can be more permissive than its writer. If written values are narrower than a schema allows, report the declared contract and observed producer behavior separately. Do not infer universal compatibility from production samples alone.

Fill the [compatibility matrix](templates/compatibility_matrix.csv), including same-version controls. Write arrows explicitly; labels such as “backward” can be used differently across projects.

| Question | Required check |
|---|---|
| Can the upgraded reader consume old data? | Every **old writer** output is accepted by the **new reader**, with intended meaning. |
| Can the old reader consume new data during rollback? | Every **new writer** output is accepted by the **old reader**, with intended meaning. |
| Can an older reader safely edit and resave newer data? | In addition, check that documented unknown values, precision and presence survive the intermediate rewrite. Reading alone cannot establish this. |

For each direction list at least three distinct results: structural acceptance, semantic equivalence, and rewrite preservation. Use `unknown` when the evidence ends. A single valid writer output rejected by the reader disproves inclusion. A payload forbidden by the writer is only a robustness control. Passing a handful of witnesses cannot prove inclusion over the entire domain.

## Look for a small counterexample

1. Compare field identity, required keys, unknown-field policy, absence versus null, type, range, units, enumeration, cardinality and defaults. Use the applicable format rules; do not transfer JSON property-name behavior to numbered binary fields.
2. Change one thing at a time from an accepted control: omit a key, supply the default explicitly, try the old maximum and the next value, use an added or removed enum member, or introduce one optional field. Check the **writer** first. Keep the smallest payload that separates the two sides.
3. For values accepted on both sides compute the domain meaning independently. An unchanged integer type does not preserve a unit. Never coerce strings, silently drop fields or assume defaults were inserted. If a compatibility adapter is required, evaluate its contract separately from direct-read compatibility.

## Worked example: route presets

Use the supplied [old schema](assets/old.schema.json), [new schema](assets/new.schema.json) and [12 witnesses](assets/witnesses.json). They use [JSON Schema Draft 2020-12 Core](https://json-schema.org/draft/2020-12/json-schema-core.html#section-10.3.2.3) and [Validation](https://json-schema.org/draft/2020-12/json-schema-validation.html). Assume each writer can emit every value its schema permits and each reader uses the same constraints as that version's writer. Both reject undeclared properties. The project's application contract defines old `delay` as 20 ms ticks and new `delay` as milliseconds. `description` documents units; it does not enforce conversion.

Hide the expected columns. For each `payload`, check the required keys `mode` and `delay`, allowed properties, exact enum and inclusive integer range. In v2, if `pinned` is present it must be boolean. Its `default: false` is an annotation, not a requirement to fill missing values. For each accepted case compute `old_ms = 20 × delay` or `new_ms = delay`; a rejected case has no interpreted duration. Compare these results with the answer columns.

| Witness | Old accepts | New accepts | What it establishes |
|---|---|---|---|
| `{"mode":"classic","delay":0}` | Yes | Yes | Same meaning at zero is a weak control. |
| `{"mode":"daily","delay":0}` | Yes | No | Old → new fails on the removed mode. |
| `{"mode":"classic","delay":0,"pinned":false}` | No | Yes | New → old fails even when an optional field equals its default. |
| `{"mode":"classic","delay":61}` | No | Yes | New range exceeds the old maximum. |
| `{"mode":"classic","delay":3}` | Yes | Yes | Same bytes, 60 ms versus 3 ms: a semantic break. |
| `{"mode":"classic","delay":0,"pinned":null}` | No | No | Neither writer permits this; not a directional counterexample. |

Verify the complete fixture: 3 accepted by both, 1 old only, 5 new only and 3 by neither. Before revealing the holdout (`classic`, `7`, `pinned: true`), predict v2 acceptance at 7 ms and v1 rejection due to the extra member. No rewrite was observed. Record it as unverified, not lossless.

## Deliver a decision with limits

Report both directions as **incompatible under the stated policy**, each with a writer-valid witness, plus the independent unit mismatch. For a proposed bridge, check `old delay × 20`: the old maximum becomes 1200 ms, beyond v2's 120 ms. Conversely 7 ms is not an integral old tick. Require a declared range and rounding policy rather than silently clamping. Ask for owner-provided reference results for supported conversions, including unknown modes and resaved newer fields. If a producer excludes all failing values, narrow the claim to that producer and version instead of labeling the schemas universally compatible.
