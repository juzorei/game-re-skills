---
name: renderdoc-frame-analysis
description: Correlate RenderDoc Pixel History observations with exported Pipeline State for a frame of the user's own application. Use for "which draw last changed this pixel?", "the fragment passed but the color stayed red" or "compare these per-event write masks". Work from an existing offline frame or normalized tables, not a live process, another program, GPU timing logs or shader reflection alone.
---

# Explain an observed pixel in a RenderDoc frame

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only an existing offline frame of the user's **own application**, its exported observations, or the synthetic tables below. Never connect to, launch, attach to or instrument a running program. Do not open other people's captures. If the evidence is missing, request exports from the application's author.

## 1. Fix the observation point

1. Ask for the expected and observed color, graphics API, build, capture and frame, and the event ID (EID) at which the discrepancy is visible. Use a capture label unique to that frame. EIDs are local to a capture, not stable draw identities across builds.
2. Identify the actual color attachment, resource ID, mip, array slice, sample and texture-space pixel `(x,y)`. Record the attachment slot and view format. A window coordinate, a multisampled render target and its resolved copy are not interchangeable. For a later composite, follow its input resource in a separate investigation rather than joining histories across textures.
3. In the existing frame, select the endpoint event and the exact texture pixel. Use [Pixel History](https://renderdoc.org/docs/how/how_inspect_pixel.html#pixel-history). Its range ends at the selected event, not necessarily at presentation. Expand events with multiple fragments; distinguish shader output from the stored value after tests, blending and write masks. If history is unsupported or values are unavailable, say what is missing rather than inserting zeros.

## 2. Prepare two small tables

Use [history.csv](assets/history.csv) and [pipeline.csv](assets/pipeline.csv) as **transcription templates**, not native RenderDoc formats. Keep the original observations for verification. The helper reads only decoded UTF-8 CSV, never `.rdc`, HTML, a graphics API or process memory. Use the exact headers and order shown, with no blank cells or duplicate events.

- **History:** use one row per EID for one pixel, in increasing numeric order. Include the first pre-event and final post-event stored color, even when several fragments occurred. Use exact `RRGGBBAA` bytes from the same RGBA8 representation, not display-adjusted colors or rounded HDR values. For this helper use only `passed` (at least one fragment passed), `failed` (all failed) or `unknown` (test status not established). A failed event with a net change needs rechecking. Do not represent missing color evidence as `unknown` with invented bytes.
- **State:** select each relevant draw in the same frame. Use the export button in [Pipeline State](https://renderdoc.org/docs/window/pipeline_state.html) to save the selected state as HTML. Transcribe the actual depth comparison, blend enable and color write mask for the matching attachment. Use the same frame and subresource labels; record `disabled` or `none` only when observed. Omit a row if state is unavailable. A header-only state table is allowed. Do not infer active state from a neighboring draw.
- Use nonnegative decimal subresource indices, sample, coordinates and EIDs. Keep labels exact. The export describes pipeline configuration, not whether a fragment wrote this pixel. Check depth/stencil outcomes, scissor, viewport and coverage separately in the source if relevant.

## 3. Compare history and state

Run [renderdoc_frame_analysis.py](scripts/renderdoc_frame_analysis.py) from this skill folder with Python 3.11+ (standard library only). From another trusted folder use full paths.

```bash
python -I scripts/renderdoc_frame_analysis.py assets/history.csv assets/pipeline.csv
```

Exit `0` prints one JSON report on stdout. Exit `2` gives a stderr diagnostic and no partial timeline. The helper matches state by exact EID after checking the frame and subresource. Missing `state` is `null`; unrelated state EIDs are ignored. Treat transcribed state labels as evidence to review, not as a simulated GPU.

- `changed` means a **net** pre/post byte difference, not necessarily a draw or a known writer. Equal colors cannot distinguish no write from a same-value write or several cancelling writes.
- `gap_before` means the preceding observed post-color differs from the next pre-color. Recheck omissions, views and samples. Nonconsecutive EIDs alone are normal. False does not establish complete coverage.
- `last_change_event` is the last observed difference, or `null` if none. Unknown test status, omitted events or an early endpoint limit attribution.

## Example and verification

For “Why is the pixel still red after EID 33 passed?”, run the example. Expect `last_change_event: 20` for `ColorA` at `(16,9)`, sample 0. EID 20 changed black to red. EID 25 failed, and its `LESS` comparison alone does not establish which test failed. EID 33 passed but had `write_mask: none`; no color change is expected. All three `gap_before` flags are false.

Verify by comparing each pre/post pair in the history with the matching EID in the state table. Check the write mask in the original attachment export before attributing the unchanged color to it. If the application author can supply a controlled second frame with only that mask changed and a different fragment color, predict that the color will change when other tests and blending permit it. Without that evidence, report consistency, not causality.

## Deliverable

Return the command, frame and endpoint, pixel identity, observed changes and relevant per-event state. Separate failed tests, passed-but-unchanged events, missing state and discontinuities. Include the source check, one remaining alternative and the smallest additional offline observation needed to distinguish it.
