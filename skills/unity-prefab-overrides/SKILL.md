---
name: unity-prefab-overrides
description: "Trace Unity prefab property overrides from source through variants to a scene instance in an aligned export. Distinguish a restored value, a redundant write, an explicit null reference and an unknown source field. Not a YAML GUID resolver or an apply/revert tool."
---

# Trace a property through Unity prefab layers

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Work offline on authorized reports from the user's own project only. Do not run Unity, apply overrides, edit prefabs or follow asset references. If the task is to find a GUID owner rather than compare property writes, use `unity-yaml-references`.

## Build a single lineage

Use Unity 2022.3 [PrefabUtility.GetPropertyModifications](https://docs.unity3d.com/2022.3/Documentation/ScriptReference/PrefabUtility.GetPropertyModifications.html), [PropertyModification](https://docs.unity3d.com/2022.3/Documentation/ScriptReference/PropertyModification.html) and [instance overrides](https://docs.unity3d.com/2022.3/Documentation/Manual/PrefabInstanceOverrides.html) as the source vocabulary. Record revision, source asset, variant chain and a single instance path. Separate default transform overrides and structural changes from ordinary property modifications.

[Chest](assets/chest.json) is an invented **normalized JSON projection**, not `.prefab` YAML or raw API output. Require the following evidence before using it:

- One `sourceGuid` and `source` property array. Map each modification's persistent target to the same source object's signed local ID using the supplied correspondence export. A variant-local ID alone is not a source identity. Stop on ambiguous nested instances, component replacement or array reordering without a verified correspondence.
- `layers` in actual precedence order, from the least specific variant to the selected instance. Each has a unique `name` and its own `modifications`, not a cumulative snapshot. If the provider cannot distinguish local writes from inherited ones, do not attribute a layer.
- Every row uses `target` (canonical nonzero signed 64-bit decimal **string**) and the exact `propertyPath`, at most once per layer. Retain array indices. Use exactly one value channel: `value` as serialized text, including empty text, or `objectReference` as `{guid,fileID}` or JSON `null` for an explicitly cleared reference. Use lowercase nonzero 32-hex GUIDs; `fileID` follows the target ID convention. Do not infer a null from a missing record or a scalar's unused reference slot.

## Replay the evidence

From this skill folder, use Python 3.11+ (standard library only).

```sh
python -I -B scripts/trace_prefab_layers.py assets/chest.json
```

The helper only reads the named UTF-8 inputs. Success writes one JSON report to stdout (exit 0); malformed or unsupported input writes a diagnostic to stderr only (exit 2).

Read each `(target, propertyPath)` history in input order. `final` is the last supplied payload or the source if untouched. `source: null` means no baseline row; `{ "objectReference": null }` is a real reference payload. Compare exact serialized representations, not parsed numbers.

| Target and path | Evidence | Expected status |
|---|---|---|
| `-42 / damage` | `10` → `IceVariant: 14` → `Dock/Chest: 10` | `restored` |
| `9 / damage` | `3` → `IceVariant: 3` | `same_as_source` |
| `-42 / icon` | external reference → explicit null | `changed` |
| `-42 / legacyCost` | no baseline, last write `4` | `unknown_source` |

## Verify and report

Check a separately supplied instance property snapshot against `final` for `damage` and `icon`. As a counterfactual, omit only `Dock/Chest` from a copy: `-42 / damage` should become `changed` with `14`, while `9 / damage` must remain `3`. A source row with no modifications is `untouched`, not a redundant write.

Return source GUID, instance, target ID, property path, baseline, ordered writes and status. A return to the original text does not prove Unity performed Revert. An absent baseline is not a deleted field. Do not claim runtime values, reference validity or that any override is safe to remove.
