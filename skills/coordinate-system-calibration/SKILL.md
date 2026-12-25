---
name: coordinate-system-calibration
description: Calibrate a 2D map against exported world landmarks. Use for “my map is mirrored”, “markers drift toward the edges”, “centimeters or meters?”, “which axis is up?” or aligning level-editor, tile and replay coordinates. Produces a checked offline transform and error measurements, not a live overlay.
---

# Calibrate an exported map with held-out landmarks

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use static maps, level-editor exports and recorded landmarks from authorized projects. No running process or live player positions. This is a planar mapping, not a perspective camera projection.

## Establish the coordinate frames

1. Pair landmarks by stable IDs. Get source units, axes, coordinate space (local vs world), map origin, pixel or tile units, crop bounds, width, height, floor and export revision. An image may count down from the top while a level editor counts up. Establish whether a pixel denotes its center or its corner.
2. Ask for at least three non-collinear calibration points and a **separate** check point, preferably near the far edge. Spread points across the map. Hold out several when comparing models. Use the same revision and zoom; a cropped image needs its own translation.
3. Choose the horizontal source plane from evidence (`X,Y` vs `X,Z`). A vertical movement at the same ground location should not change a top-down marker. If multiple planes fit, request another landmark with a different elevation. Do not assume engine units from the engine name.
4. Start with an axis swap, sign flips, uniform scale and translation. If justified, try rotation, then independent scales. Fit a full affine map only with independent baselines and a reason to allow shear. A perfect fit on the three defining points does not validate an affine model.

## Solve and test

For source `(x, z)` and destination `(u, v)`, use `u = a*x + b*z + tx`, `v = c*x + d*z + ty`. Subtract the first pair from the others to remove translation. Solve the two systems against the same source differences, then recover `tx,ty` from the first pair. With extra points, use a least-squares fit and retain individual residuals. Reject collinear or nearly collinear baselines; small input errors can dominate the result.

```text
ID      world (x,z) m     map (u,v) px
Gate       0, 0             100, 300
Dock      10, 0             100, 260
Mill       0, 5             120, 300
Bridge     8, 3             112, 269   held out
```

`Dock − Gate` moves −40 pixels vertically per 10 m; `Mill − Gate` moves +20 horizontally per 5 m. Thus `u = 100 + 4*z`, `v = 300 - 4*x`. The predicted Bridge is `(112,268)`; the observed residual is `(0,+1)` px, magnitude `1` px or `0.25` m here. The axes are swapped with one sign change. The determinant `a*d - b*c = 16` is positive: this is not a reflection in the two stated coordinate frames.

## Verify and deliver

- Set a tolerance **before** testing, based on export precision and picking error. With 2 px tolerance Bridge passes; with 0.5 px it fails. Report individual errors, maximum and RMS in destination units. Don't include training points in the held-out score.
- If invertible, round-trip an **unrounded** prediction: `x = (300-v)/4`, `z = (u-100)/4` gives `(8,3)` for `(112,268)`. Round-trip consistency checks the math, not the real-world accuracy.
- Constant residual suggests a crop/origin error; increasing residual suggests scale or rotation; discontinuities can indicate floor changes or tiled origins. Test these on new points rather than fitting away every discrepancy.

Return both frame definitions, formula or matrix with direction, valid map bounds, held-out results, tolerance and limitations. If evidence only covers one line, report the missing perpendicular baseline instead of a full transform.
