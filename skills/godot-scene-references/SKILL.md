---
name: godot-scene-references
description: Trace broken Godot .tscn and .tres references after a move, rename or export. Use for “Can't load external resource”, a stale res:// path, UID/path disagreement, missing SubResource, or a scene that works on Windows but fails on Linux. Reads text resource declarations without running a project.
---

# Resolve Godot scene and resource links

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Inspect copies of authorized text files and project-relative path lists only. Don't launch the editor, load scripts, regenerate UIDs, or unpack protected projects. Keep `user://` and other external locations outside the project inventory.

## Resolve a failing edge

1. Identify the engine version and the directory containing `project.godot`. Ask for the failing scene, an exact-case path inventory, and the export manifest if only the build fails. Resolve `res://` from the project root, **not** the scene directory. Use the inventory, not the host filesystem's case rules.
2. For each `.tscn` or `.tres`, build two separate local dictionaries: `[ext_resource ... id=...]` and `[sub_resource ... id=...]`. Keep the declared type, raw ID, path, optional UID and line. Accept older numeric IDs and newer quoted IDs according to the file format. Don't treat a local ID as a persistent UID or require IDs to be sequential.
3. Track each `ExtResource(...)` and `SubResource(...)` back to its owning node or resource property. Match **file + kind + ID**; mark duplicates as ambiguous and missing declarations as local failures. A `NodePath` addresses a node/property, not an external asset. Treat comments, quoted strings and multiline values as syntax, not free-text search hits.
4. Resolve external paths by exact spelling. If no exact match exists, list case-only candidates without silently changing the path. If a `uid://` identity is present, compare it with a supplied version-matched UID mapping. A stale fallback path with a matching UID is not the same finding as an unresolvable asset. Without the mapping, say what remains unknown.
5. Follow nested text resources and instanced scenes with a visited set keyed by canonical resource identity. Keep the referring edge even on a cycle. For export-only failures compare the project inventory to the target's remap/import records and include filters; a missing original `.png` in a remapped build is not by itself a broken resource.

## Worked example: two different failures

`res://ui/Card.tscn` (Godot 4 text excerpt):

```ini
[gd_scene load_steps=2 format=3]

[ext_resource type="Texture2D" path="res://Art/Card.png" id="1_card"]

[node name="Card" type="Sprite2D"]
texture = ExtResource("1_card")
material = SubResource("1_card")
```

The inventory contains only `res://art/Card.png` for that image. `Card.texture` has a declaration but a case mismatch (`Art` vs `art`) on a case-sensitive target. `Card.material` has **no local subresource declaration**, even though the external ID has identical spelling. No UID is present in this excerpt.

## Verify and deliver

Test the explanation on a text copy: changing only `Art` to `art` should resolve the texture against the inventory and leave the material failure untouched. If both disappear, the resolver is mixing namespaces. For a build-only report, require one known-good remapped resource as a control.

Return `file:line / owner.property / kind + ID / declared path and UID / lookup result / next check`. Distinguish a missing declaration, missing file, case mismatch, ambiguous UID and unknown export state; don't propose a blanket project-wide replacement.
