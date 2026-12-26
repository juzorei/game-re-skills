---
name: unreal-data-table-migration
description: "Check two Unreal DataTable CSV exports against explicit row and column renames. Find lost or added row names, ambiguous aliases and changed cells without coercing quoted text. Use for row-struct migrations, not general schema diffs or editing assets."
---

# Audit an Unreal DataTable CSV migration

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only authorized CSV exports and migration notes from the user's own project, offline. Do not launch the editor, import tables, modify a `.uasset`, evaluate formulas or resolve asset paths embedded in cells.

## Pin the table and the rename policy

Use Epic's Unreal Engine 5.4 [Data Driven Gameplay Elements](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-driven-gameplay-elements-in-unreal-engine?application_version=5.4) and [UDataTable](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/UDataTable?application_version=5.4) for row names, row structures and import key context. Record the old/new row struct versions, export flags, locale and key convention. Exported headers and import templates can differ; never assume the first data field is the key just because it is called `Name`.

- [Tea](assets/tea.csv) and [Drinks](assets/drinks.csv) use an invented flat subset of real comma-separated table exports. Require the same verified **first-column row key header**, here `---`, and at least one property. Use UTF-8, optional BOM, standard double-quoted CSV fields and equal field counts. A comma or newline inside a quoted label belongs to that cell.
- [Aliases](assets/aliases.json) is a **synthetic review plan**, not an Unreal import setting. Specify `key`, `rename_rows` and `rename_columns` as in the example. Map exact observed old spellings to exact observed new ones, one step only. Use `{}` for no aliases. Reject missing endpoints or two rows/columns claiming the same destination, including an unrenamed one. Never infer a rename by similar values.
- Restrict row names to ASCII letters, digits and underscores excluding `None` in any case. Match unaliased rows case-insensitively within that subset and retain spelling changes. This is an explicit review convention, not a full FName implementation. Reject colliding names or headers; compare property headers exactly unless mapped. For custom keys, localized names or nested structures outside this profile, obtain a compatible flat export or stop.

## Reproduce the migration audit

From this skill folder, use Python 3.11+ (standard library only).

```sh
python -I -B scripts/audit_table_rows.py assets/aliases.json assets/tea.csv assets/drinks.csv
```

The helper only reads the named UTF-8 inputs. Success writes one JSON report to stdout (exit 0); malformed or unsupported input writes a diagnostic to stderr only (exit 2).

First align rows and columns separately. Compare only their matched intersections, as decoded text without trimming, numeric conversion or array parsing. Report newly added and removed columns separately rather than as thousands of changed cells. A matched count of zero yields **no comparison**, not a clean migration.

`RedTea → RubyTea` and `Gold → Price` are declared renames. `Mint` survives row reordering. `OldBlend` disappears; `Lime` is added. `Legacy` is removed and `Stock` is added. Of two matched rows and two matched fields, only `RubyTea.Price` differs: **`07` → `7`**. The quoted `Tea, red` label remains one unchanged cell.

## Independent control and handoff

Cross-check row keys against a separate exported row-name list and property aliases against the approved struct change. Count both sides independently: `2 matched + 1 unmatched = 3` rows in each. On a scratch plan, remove only the `RedTea` alias: those two names must split into removed and added rows; their price difference should no longer be counted.

Return table revisions, key and case policy, explicit and observed spelling changes, unmatched rows/columns and a cell ledger with both strings. Verify changed text against a typed readback before calling it a value change. The audit does not validate reimport defaults, row handles elsewhere, formula semantics or runtime behavior.
