---
name: sprite-atlas-bounds
description: Check packed sprite rectangles, quarter-turn rotation and original-canvas trims in an exported JSON atlas. Use for clipped frames, apparent overlaps, shared rectangles or a spriteSourceSize mismatch. Not for packing, drawing or diagnosing texture filtering.
---

# Separate atlas bounds from sprite trim bounds

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only authorized local exports. Never execute them, follow image paths, start an editor or connect to a game. Record the exporter build, sheet identifier, scale and coordinate conventions. Split pages and scale variants first: a coordinate match on two different sheets is not an overlap.

## Normalize one sheet without losing evidence

Use the [Aseprite v1.3.7 sprite sheet exporter source](https://github.com/aseprite/aseprite/blob/v1.3.7/src/app/doc_exporter.cpp) and [JSON hash export documentation](https://www.aseprite.org/docs/cli/#format) for the field family. [ui.json](assets/ui.json) is a **local projection**, not the full Aseprite schema. In particular, quarter-turn support is a rule of this profile, not a claim about which rotations a particular exporter produces.

- Supply a UTF-8 JSON object up to 2 MiB with exactly `meta.size` and a `frames` object. Copy only the sample keys. Preserve 1–256 unique printable frame names, up to 128 characters each. Do not collapse repeated filenames or translate a list to a hash until identity is unambiguous.
- Use top-left integer pixels, x right, y down. `meta.size` and each `sourceSize` have positive `w,h`. `frame` and `spriteSourceSize` have signed `x,y` and positive `w,h`, all signed 32-bit. Negative origins remain visible as findings. Use actual JSON booleans for `rotated` and `trimmed`.
- `frame` is the **stored footprint after packing**, excluding gutters and extrusion. `spriteSourceSize` is the unrotated crop in the original `sourceSize` canvas. For `rotated: true` swap the packed dimensions once when comparing to the crop, never for the sheet boundary. Do not guess if the exporter already reports unrotated dimensions.
- If a trim is declared absent, require the entire original canvas at `(0,0)`. A declared trim may retain the whole canvas. Exclude polygon packing, arbitrary angles and unknown rescaling.

## Run and check

Run the [helper](scripts/sprite_atlas_bounds.py) from this directory with Python 3.11+ (standard library).

```bash
python -I -B scripts/sprite_atlas_bounds.py assets/ui.json
```

Exit 0 prints one JSON object, including measured violations. Exit 2 gives a stderr error and no partial stdout for malformed or unsupported input. Use a different local profile path to repeat.

1. Treat rectangles as `[x,x+w) × [y,y+h)`. In the 32×16 sample, `needle` occupies `[0,6) × [0,12)`. After undoing rotation its 12×6 crop starts at `(2,1)` in a 16×8 source, so there is no issue. `dial` starts at x=6 and only touches it.
2. Check `frames.tab.issues` for `outside_atlas` and `outside_source`. Its packed right edge is `24 + 9 = 33`; its source bottom is `2 + 5 = 7` against height 6. Report both, not a single generic clipping label.
3. `dial` and `glow` share x values 14–15 and y values 8–9: four occupied cells. Expect exactly one overlap with `area = 4` and `identical = false`. The helper measures declared rectangles before clipping and sorts each pair by name.

## Independent control and report

On a paper grid, mark x=5 and x=6 separately to check the edge convention. Cross-check `meta.size` against an independent exported image header and trim corners against an untrimmed frame manifest, not just another copy of the JSON. Substitute [aliases.json](assets/aliases.json): `hold` and `idle` share all 64 cells with `identical = true`. A deduplicating packer could do this intentionally.

Return the sheet and coordinate convention, named extents, exact excess pixels, positive-area pairs and control result. If borders look wrong but rectangles fit, request the missing gutter or sampler export. Geometry alone cannot establish alias intent, transparent coverage, mip bleed, UV correctness or a rendering defect.
