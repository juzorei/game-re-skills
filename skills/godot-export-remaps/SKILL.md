---
name: godot-export-remaps
description: "Check Godot .remap sidecars against a single export inventory. Follow each res:// source to its converted target and distinguish an omitted original from a missing or case-mismatched sidecar or payload. Not for scene UID resolution, .import variants or unpacking PCK files."
---

# Check Godot export remap sidecars against one preset

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Inspect only permitted text sidecars and exported inventory lists from the user's own project, offline. Do not open a PCK, run Godot, follow a `res://` path on disk or load resources. Route local `ExtResource` and UID/path questions to `godot-scene-references`.

## Identify the evidence layer

Use the Godot **4.3-stable** [export platform source](https://github.com/godotengine/godot/blob/4.3-stable/editor/export/editor_export_platform.cpp) and [resource loader source](https://github.com/godotengine/godot/blob/4.3-stable/core/io/resource_loader.cpp) for export remaps. Record the actual version, preset, conversion options, filters, revision and whether the inventory covers the final export or only a patch. Use one matched, complete listing for absence claims.

1. Preserve logical names using exact-case `res://` paths, slash-separated with no empty or dot segments. For `res://ui/Menu.tscn`, look for `res://ui/Menu.tscn.remap`, **not** `res://ui/Menu.remap`. Never construct a target from an assumed hash or filename pattern.
2. [Menu](assets/Menu.tscn.remap) and [Badge](assets/Badge.tscn.remap) are invented examples of the **real single-path text subset**: `[remap]` followed by one `path="res://..."` line. Blank lines are allowed. Reject escaped paths, more keys, selectors, other sections and `.import` files. Do not substitute an editor import cache for an export sidecar.
3. [linux.json](assets/linux.json) is a **synthetic inventory wrapper**, not a Godot manifest. Supply `preset`, unique ordered logical `sources` and unique exact `files` from that same export. Pass one explicit sidecar copy per source in list order, retaining the exact basename including both extensions. Split same-basename sources into different runs and verify their full origins separately. A local copy does not establish inclusion.

## Replay the routes

From this skill folder, use Python 3.11+ (standard library only).

```sh
python -I -B scripts/check_export_sidecars.py assets/linux.json assets/Menu.tscn.remap assets/Badge.tscn.remap
```

The helper only reads the named UTF-8 inputs. Success writes one JSON report to stdout (exit 0); malformed or unsupported input writes a diagnostic to stderr only (exit 2).

Read each result as **source → listed sidecar → declared target**. Check the sidecar first; if it is absent, the local declaration is only a candidate. `sidecar_absent` or `sidecar_case_only` takes priority over any target result. With an exact sidecar, distinguish `target_absent`, `target_case_only` and `present`. Case-folded candidates are leads, never automatic matches.

- Menu's original is not listed. Its sidecar and `res://.godot/exported/menu-81.scn` are present, so the one-hop check passes without a source `.tscn`.
- Badge's sidecar is listed, but requests lowercase `badge-09.scn`. Only uppercase `Badge-09.scn` appears. Expect `routes[1].status` to be **`target_case_only`**, not “file found”.

## Independent control and handoff

Check Menu against a separate final-file inventory or packaging log for that preset. On a copy, change only the inventory spelling of `Badge-09.scn` to `badge-09.scn`: both routes should now report `present`, with neither original required. Removing the sidecar itself must still defeat that positive result.

Return the preset, source, exact sidecar, literal target, first failed lookup, candidate spellings and inventory coverage. This checks one name hop only, not chained remaps, UID redirects, feature selection, mount precedence, file validity or successful loading. With a partial inventory, say “not listed”, not “missing from the deployed game”.
