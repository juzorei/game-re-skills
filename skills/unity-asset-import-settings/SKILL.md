---
name: unity-asset-import-settings
description: "Compare Unity TextureImporter snapshots by asset GUID and target platform. Separate active format or size overrides from dormant edits, texture-wide mipmap and sRGB changes, and path moves. Use on exported settings, not for texture decoding or memory estimates."
---

# Compare requested Unity texture import settings

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Analyze only authorized offline settings exports from the user's own project. Do not run Unity, reimport textures, edit `.meta` files or inspect image contents. Route GUID ownership questions to `unity-yaml-references`; a build file size delta needs separate build evidence.

## Distinguish requested settings from imported results

Use Unity 2022.3 [TextureImporter](https://docs.unity3d.com/2022.3/Documentation/ScriptReference/TextureImporter.html), [GetDefaultPlatformTextureSettings](https://docs.unity3d.com/2022.3/Documentation/ScriptReference/TextureImporter.GetDefaultPlatformTextureSettings.html) and [TextureImporterPlatformSettings.overridden](https://docs.unity3d.com/2022.3/Documentation/ScriptReference/TextureImporterPlatformSettings-overridden.html). Record project revisions, Unity patch, exact texture platform key, importer type and exporter coverage. Compare the same platform and editor patch; do not translate a build target label by guesswork.

[art7](assets/art7.json) and [art8](assets/art8.json) are **synthetic normalized snapshots**, not Unity `.meta` files. For each revision provide only `unity`, `platform`, `revision`, `textures`. Export one row per unique path and lowercase nonzero 32-hex asset GUID:

- Keep `guid` and exact `path` separate. Join on GUID. A path change with the same GUID is a move candidate; a new GUID at an old path is an addition and removal.
- Preserve texture-wide booleans `sRGBTexture` and `mipmapEnabled`. Use `defaults` with a positive integer `maxTextureSize` and a `format` enum label. Preserve `Automatic` literally.
- Set `platformSettings` to the selected target's `{overridden,maxTextureSize,format}`. Use JSON `null` only for a confirmed absent record, not an uncollected target. A false `overridden` means use defaults even if stored platform fields differ. Missing evidence is not a false flag.

## Reproduce the comparison

From this skill folder, use Python 3.11+ (standard library only).

```sh
python -I -B scripts/diff_texture_imports.py assets/art7.json assets/art8.json
```

The helper only reads the named UTF-8 inputs. Success writes one JSON report to stdout (exit 0); malformed or unsupported input writes a diagnostic to stderr only (exit 2).

For each shared GUID, select both size and format from the active platform record or from defaults, then compare the two global flags independently. `changes` maps each changed field to `[before, after]`; `sources` records the selector on each side. `stored_only` means some stored settings changed while all four selected values stayed equal. A pure path change does not count.

1. Badge moves from `Assets/UI` to `Assets/HUD` under the same GUID. Enabling the Android override changes the requested cap from **2048 to 1024** and `Automatic` to `ASTC_6x6`.
2. Map's stored cap changes from 512 to 256 with the override off in both exports. Its selected cap stays at 2048; `stored_only` is true. Expect **one** shared texture with effective request changes, not two.

## Independent control and limits

Verify the Android override checkbox and requested cap against a separate inspector capture from the same revision. On a copy, disable only the new Badge override: the two size/format differences should disappear, while the move remains. If a texture-wide flag differs, disabling a platform override must not hide that difference.

Report revision pair, platform, matched GUIDs, added and removed GUIDs, path moves, selector changes and changed requests. A maximum is not an output dimension. `Automatic` is not a resolved device format. Do not infer compressed bytes, GPU residency, visual quality or the cause of a reimport without independent artifact evidence.
