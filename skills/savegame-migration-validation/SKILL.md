---
name: savegame-migration-validation
description: Audit a versioned offline save migration against an explicit one-to-one item ID map, slot references and quantity invariants. Use for “did my upgrade keep the right stacks equipped?”, “all totals match but the hotbar changed” or “were any mapped items dropped?”. Not a same-version gameplay diff, a schema compatibility proof or a tool for transforming saves.
---

# Validate an exported inventory migration against its contract

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use copies of authorized local plain JSON exports only. Never execute a migration, load an analyzed save into a game, evaluate export content or modify a save slot. Do not work around protections, DRM or licensing. Request sanitized exports with consistent pseudonyms if any IDs are private.

## Establish independent expectations

Ask for the exact original export, a target produced **from that original** without intervening gameplay and a separately documented ID correspondence. Record the build pair, slot/profile, export filters, migration route and owner-defined invariants. A comparison of unrelated save versions cannot validate migration. If the question is simply what changed after an action in the same schema, use a normal save diff instead.

Define the expected relation before reviewing the output. Here every source stack must map to exactly one distinct target stack; its kind and integer quantity are conserved. Slot **names** remain stable; every non-null slot must point to the mapped item, and null must stay null. Array order and object member order are irrelevant. Per-kind totals provide an independent cross-check. Never construct the expected map from matching quantities, array positions or the target references being tested.

If the real contract allows stack splits, merges, removals, new default items, renamed slots or unit conversion, this profile does not apply. Request an explicit allocation and conversion ledger for those operations. Do not interpret an intended transformation as data loss.

## Prepare `inventory-migration/v1` documents

This is a normalized teaching profile, not a native save decoder. Use [source](assets/source.json), [target](assets/target.json) and [mapping](assets/mapping.json) as templates. Project only the agreed inventory fields; retain the original export and field correspondence separately. The checker rejects extra members, so unprojected fields are **outside** the result.

| Document | Exact fields and rules |
|---|---|
| Source and target | `profile`, `version`, `items`, `slots`. A nonnegative integer version must match its side of the map. Both profiles must match the map. |
| Each `items` entry | `id`, `kind`, `quantity`. Unique string ID per export; nonnegative integer units. Identical kinds in distinct stacks are allowed. |
| `slots` | Object mapping stable slot names to item IDs or JSON null. Missing keys differ from null. Multiple slots may reference the same item. The source must already resolve all non-null links. |
| Mapping | `profile`, `from_version`, `to_version`, `keys`. Versions must differ. `keys` maps **every and only** source ID to its expected target ID. Targets must be distinct. A mapped ID absent from the target is a finding, not a reason to shorten the map. |

Use one UTF-8 [JSON document](https://www.rfc-editor.org/rfc/rfc8259#section-4) per file, optional BOM, up to 1,048,576 bytes each. Require unique object member names at every level. All identifiers and labels are printable strings of 1–128 characters without surrounding whitespace. Compare literally: `"01"` and `"1"` are different IDs. Use integer tokens from 0 to 2^63−1, not booleans, floats, exponents or quoted numbers. Keep large counts exact through export and downstream JSON processing; see [RFC 8259 §6](https://www.rfc-editor.org/rfc/rfc8259#section-6).

## Run the audit

Use Python 3.11+ (standard library only). From the skill folder run the [read-only CLI](scripts/savegame_migration_validation.py) with **source, target, mapping** in that order. From another trusted folder pass absolute paths.

```bash
python -I -B scripts/savegame_migration_validation.py assets/source.json assets/target.json assets/mapping.json
python -I -B scripts/savegame_migration_validation.py assets/source.json assets/swapped.json assets/mapping.json
```

Exit `0` means a completed JSON audit, **not** necessarily a successful migration. Read `status` and `issues`. Exit `2` means the input or evidence is unsuitable: a missing file, duplicate key, mismatched profile or version, ambiguous map or broken source link, for example. Use stderr to request a corrected input; there is no partial report.

- `mapped_items` is the number of expected mappings, not the count found. `missing_item` and `unexpected_item` check both sides of coverage.
- `changed_kind` and `changed_quantity` compare the mapped stacks. `quantity_total` compares units per kind across **all** rows, including unexpected ones.
- `missing_slot` and `unexpected_slot` compare the set of slot names. `dangling_slot` means a target reference does not resolve. `retargeted_slot` means the link is not the expected mapped ID or null. A slot may fail both checks, so issue counts are not counts of independent losses.

## Verify with a counterexample

The first command should return `consistent`, three mapped items, three source slots and `issues: []`. Check `01 → stack-A` with quantity 2 despite the reordered array. The `spare` key exists and is null on both sides.

For [the swapped candidate](assets/swapped.json), both exports still total seven potions and one rope, all links resolve, and the quick slot still selects two potions. Yet the expected stack identities were lost. Expect `violations`:

| Check | Expected | Observed |
|---|---|---|
| Quantity for `01 → stack-A` | 2 | 5 |
| Quantity for `1 → stack-B` | 5 | 2 |
| `quick` reference | `stack-A` | `stack-B` |

Verify the negative control by reading the map first, not by pairing equal counts. A mapping that sends both potion IDs to `stack-A` is ambiguous and must instead exit `2`.

Return provenance, scope of the projection, the map source, status, failing keys, expected versus observed evidence and invariant totals. A clean audit does not prove an entire save is loadable, a second migration is idempotent or rollback is safe. Request separately supplied repeat, reload or reverse-path exports if those guarantees are required.
