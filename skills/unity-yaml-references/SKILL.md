---
name: unity-yaml-references
description: Trace missing scripts, materials, prefabs and sub-assets in a Unity project's text-serialized scenes, prefabs and .meta files. Use for “Missing (Mono Script) after moving an asset”, “which asset owns this GUID?”, duplicate GUIDs or a fileID that resolves in one checkout but not another. Works on project files, not player binaries.
---

# Trace Unity references from a serialized field to its owner

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Work from a copy of a permitted project or a text export. Do not open untrusted projects in the editor, run importers, regenerate `.meta` files, or reserialize the project. Ask for an export from the owner if only binary assets are available.

## Trace one failing property

1. Get the Unity version, affected scene/prefab, hierarchy path, property and revision. Record which roots are present (`Assets`, embedded packages and available package exports). A missing package checkout can look exactly like a lost script.
2. Index **top-level** `guid:` values in `.meta` files as `GUID → list of asset paths`. Strip only the final `.meta`. Keep duplicate owners and orphaned metadata visible; GUIDs in importer settings are references, not owners.
3. In the source file, index document headers such as `--- !u!114 &4001` by signed local ID. Track the owning document and property path for each reference. Unity's tagged multi-document format is not a generic YAML dictionary. Preserve long IDs exactly, including negative values and `stripped` headers.
4. Resolve a reference in the correct namespace:
   - `{fileID: 0}` is null. Check whether the field is optional before calling it a defect.
   - A nonzero `fileID` without an external GUID normally addresses a document **in the same file**. Never join it against all scenes globally.
   - For an external `{fileID, guid, type}` resolve the GUID first, then the local ID **inside that target**. Reserve built-in resources and package references for their own catalog. `type` is not the target's class ID.
   - Imported meshes, sprites and other sub-assets may have no text document header. Require an editor-exported GUID/local-ID list for those targets. A valid GUID alone doesn't prove the sub-asset still exists.
5. For prefab instances, inspect the source prefab and property overrides separately. A reference in `m_Modifications` can override a valid source property. For a script whose reference resolves, check available compilation logs and assembly/type changes before blaming metadata.

## Worked example: one local link and one missing external link

A project snapshot contains this excerpt from `Assets/HUD.prefab`:

```yaml
--- !u!1 &90
GameObject:
  m_Component:
  - component: {fileID: 4001}
--- !u!114 &4001
MonoBehaviour:
  m_GameObject: {fileID: 90}
  m_Script: {fileID: 11500000, guid: 11111111111111111111111111111111, type: 3}
```

Both local edges resolve. The current `Assets/HUD.cs.meta` declares `22222222222222222222222222222222`; there is no owner for `11111111111111111111111111111111` in the supplied roots. The correct finding is **unresolved external GUID** on document 4001, not a missing component or permission to replace all GUIDs. A same-named script is not proof of identity.

## Verify and deliver

Compare the last working `.meta` and script revision. If they show the same script with the old GUID, identify the exact pair to restore in a reviewable change. If two owners exist, list both and stop. Verify a known-good field through the same index and recheck the broken edge against a fresh owner-provided export.

Return `source path:line / document / property / GUID + fileID / candidate owner(s) / status`, the roots searched, and the smallest missing piece of evidence. Never silently convert “not in this export” into “deleted”.
