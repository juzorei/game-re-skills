---
name: binary-format-identification
description: Check the first bytes of a local data file against PNG, GIF, RIFF/WAVE and SQLite 3 headers and corroborate the signature with structural fields. Use for "what format is this renamed .dat?", "is this really a PNG?" or "is this WAVE header cut short?" Report weak, conflicting or unknown evidence. Not for extracting embedded files, decoding payloads, validating an entire file or discovering a proprietary schema.
---

# Identify a data header without trusting the filename

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Examine authorized local copies as inert data. Do not launch, render, import, extract, decompress or open them with a database engine. Do not work around protections, DRM or licensing. Use a documented export when the original is not available as plain data.

## Start with the boundary

Ask whether byte zero is the original file start, a fragment or a wrapper. Record the supplied size and any known truncation. Treat an extension or a label from the exporter as a hypothesis, not evidence. If the start is missing, request an intact copy; do not search later bytes for a convenient signature.

Run the read-only [binary_format_identification.py](scripts/binary_format_identification.py) with Python 3.11+ (standard library only). These commands are relative to the installed skill directory. Otherwise use absolute paths from a trusted working directory.

```bash
python -I -B scripts/binary_format_identification.py assets/tile.dat
python -I -B scripts/binary_format_identification.py assets/cut.dat
```

The probe uses the file size and at most the first 100 bytes. A readable file returns a single JSON object on stdout with exit `0`, even if unrecognized. For an invalid path or failed read, exit `2` gives a diagnostic on stderr, not a classification.

## Require more than magic bytes

Compare the signature and at least one independent field or bound. Use zero-based byte offsets. Restrict the conclusion to the tested profile.

| Profile at offset 0 | Corroborating evidence | What remains unchecked |
| --- | --- | --- |
| PNG: `89 50 4e 47 0d 0a 1a 0a` | First chunk is a 13-byte `IHDR`; big-endian dimensions, color/depth combination, methods and the CRC over bytes `[12,29)` agree. | Later chunks, pixels and the end marker. |
| GIF: `GIF87a` or `GIF89a` | The 13-byte logical screen header gives nonzero little-endian dimensions. If a global palette is declared, its background index and extent fit. | Local palettes, image blocks and trailer. |
| WAVE: `RIFF` plus `WAVE` at 8 | Little-endian RIFF extent fits. A leading `fmt ` chunk fits the container, with nonzero format, channels, rate and alignment. For PCM, check frame size and byte rate too. | Other chunk orders, sample data and any bytes after `riff_end`. |
| SQLite 3: `SQLite format 3` followed by NUL | Check the 100-byte header, version bytes, usable space, fixed payload fractions and whole pages. The big-endian page size at 16 encodes 65536 as 1. | Tables, transactions and database integrity. |

## Read the verdict

Read `size` in bytes, `status`, `candidate`, `reason` and the decoded `fields` together. Do not promote the candidate name alone to a verdict.

- `match`: the listed header checks passed. A complete PNG header can pass even with no image data. Report **consistent header**, not “valid file” or “safe to open.”
- `incomplete`: only a signature prefix, part of a required header or less than a declared extent is available. A single matching byte is weak evidence. `RIFF` without a complete form type does not imply WAVE. Ask for the original length and a complete copy.
- `inconsistent`: a recognized signature conflicts with a tested field. Quote `reason`. A contradictory field alone does not establish corruption or its cause.
- `unknown`: no supported header at offset zero, an empty file or an unsupported profile. For example, a WAVE with a metadata chunk before `fmt ` is outside this probe. Do not infer encryption, compression or a proprietary format by elimination.

## Example and deliverable

For the synthetic [tile](assets/tile.dat), expect these fields in the report:

```json
{
  "size": 67,
  "status": "match",
  "candidate": "PNG",
  "fields": {"width": 1, "height": 1, "bit_depth": 8, "color_type": 0}
}
```

Independently check the bytes: `00 00 00 0d` at 8 denotes 13, followed by `IHDR` at 12. Width and height at 16 and 20 are each `00 00 00 01`. The stored IHDR CRC is `3a 7e 9b 55`. The filename contributed nothing.

**When you cannot tell:** the [12-byte prefix](assets/cut.dat) returns `incomplete` with candidate `PNG`. It has the signature and length but not the chunk type, dimensions or CRC. Request at least the first 33 original bytes before judging the header. Renaming the fragment is not verification.

Return the command, original boundary and size, verdict, positive checks, any conflicting or missing bytes, and one next observation that could change the verdict. Keep the distinction between identifying a header and validating the payload explicit.
