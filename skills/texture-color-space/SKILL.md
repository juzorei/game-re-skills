---
name: texture-color-space
description: Compare core glTF 2.0 material texture roles with exported Vulkan RGBA8 views and manual sRGB decode flags. Use for missing or double RGB conversion, gamma applied to roughness, or one image shared across color and data slots. Not an image editor or monitor calibration tool.
---

# Trace RGB transfer expectations per material use

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Read authorized local copies of a material document and observations from the same build and variant. Do not open image URIs, access buffers, execute shaders or connect to an engine. Record the export identities separately: matching filenames alone do not establish provenance.

## Keep the two evidence sources distinct

Use [glTF 2.0 Materials](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#materials) and [Vulkan 1.3 Formats](https://registry.khronos.org/vulkan/specs/1.3-extensions/html/vkspec.html#formats). The first defines material semantics; the second defines what a sampled view does. Neither defines the observations file below.

1. Read the **native glTF JSON** `asset.version`, core `materials`, `textures` and `images` arrays. Follow `textureInfo.index → textures[index].source → images[source]`. Never equate texture and image indices. Use extension-free 2.0 documents only; no GLB, alternative source extensions or generated textures. The helper checks referenced fields, not whole-document conformance.
2. Under `pbrMetallicRoughness`, `baseColorTexture` needs sRGB RGB decoding while `metallicRoughnessTexture` carries linear G/B data. At material level, `emissiveTexture` needs sRGB decoding; `normalTexture` and `occlusionTexture` carry linear data. Alpha, including base color opacity, is not sRGB-decoded. Do not apply this table to factors or framebuffer output.
3. Transcribe the actual **sampled view**, not allocation format, into the [local observations profile](assets/views.json). `document` is the exact input basename. Each unique `(material, slot)` row names its original `texture` index, `format` (`VK_FORMAT_R8G8B8A8_UNORM` or `VK_FORMAT_R8G8B8A8_SRGB`) and boolean `manualDecode` for one additional sRGB-to-linear RGB operation. Omit a row if either observation is unknown. Never guess `false`.
4. Both UTF-8 files are limited to 2 MiB each. Use up to 4096 materials and 8192 images or textures. Reject mixed variants, partial per-channel conversions and intervening re-encodes; they cannot be represented by this model.

## Check a shared image

Run the [helper](scripts/texture_color_space.py) from this directory with Python 3.11+ (standard library).

```bash
python -I -B scripts/texture_color_space.py assets/coat.gltf assets/views.json
```

Exit 0 prints one JSON report including mismatches and unknowns. Invalid input or conflicting joins give exit 2, stderr only. Replace both paths together when changing the document.

- In [coat.gltf](assets/coat.gltf), material 0 uses texture 0 for base color and texture 2 for metallic/roughness. Both select image 0; expect `mixed_images = [0]`. Different views of one image can be deliberate, so inspect each use.
- Count one decode for an SRGB view and one for a true manual flag. Base color has one and is `consistent`; metallic/roughness has one but expects zero, so `uses[1].status = unexpected_decode`. Normal data has zero conversions. The absent emissive observation is `unknown`, even though its texture also serves base color.
- Substitute [review.json](assets/review.json) for the second argument. Expect `double_decode` on base color and `consistent` on emissive (UNORM plus one manual decode). Counting conversions does not prove that a manual implementation filters or decodes correctly.

## Independent challenge and reporting

For a held-out normalized RGB code of 0.5, the sRGB inverse transfer gives `((0.5+0.055)/1.055)^2.4 ≈ 0.214`, but linear roughness should stay 0.5. Compare to a separate exported pre-lighting sample with filtering, mip and channel held fixed. Do not use a screenshot after tone mapping as that control.

Return the document/build identity, material-slot-texture-image chain, expected role, observed count, missing rows and a discriminating control. Without independent pixels, report a role/view inconsistency only; the image encoding, shader behavior and visual cause remain unverified.
