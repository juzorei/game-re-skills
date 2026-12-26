---
name: riff-wave-chunks
description: "Walk the top-level chunks of a known PCM WAV. Use when data does not start at byte 44, metadata has an odd length, the RIFF size disagrees with EOF or a frame count includes padding. Check block alignment, byte rate and duration without playback."
---

# Account for RIFF/WAVE bytes before counting frames

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only your own plain local copies or authorized offline exports. Treat inputs as data: do not execute them, work on protections, look for vulnerabilities or perform cryptanalysis.

## Pick the right boundary

Start from an intact classic little-endian `RIFF` form of type `WAVE`, not a header fragment. Record the exporter version, byte length and any independent audio frame count. Use the Microsoft/IBM *Multimedia Programming Interface and Data Specifications 1.0* RIFF and WAVE sections and Microsoft's `WAVEFORMATEX` field definitions. A filename or a plausible first header alone cannot place the audio.

## Walk from byte 12

1. Read `ckSize` as a little-endian u32 at 4. The exclusive form end is `8 + ckSize`, **not** `12 + ckSize`: the `WAVE` type is already counted. Keep any later bytes separate.
2. At each header `h`, preserve the four literal FOURCC bytes (including the space in `fmt `). Read the u32 payload size `n` at `h+4`. Record `[h+8,h+8+n)` and advance another `n mod 2` bytes, requiring a zero pad inside the form. Never search for `data` inside an opaque `LIST` or `JUNK` payload.
3. Require one `fmt ` before one `data`. For PCM tag 1 read channels, sample rate, byte rate, block alignment and bit depth. Check `block_align = channels × bits / 8` and `byte_rate = sample_rate × block_align`. Reject a partial frame; a frame already contains all channels.
4. Divide the **unpadded** data size by block alignment to get frames, then by sample rate for seconds. Return header offsets, payload ranges, pad lengths, form end, external tail, format fields and counts.

## Reproduce an odd-length export

Run the read-only [helper](scripts/wave_chunk_ledger.py) from this skill directory on the synthetic [sample](assets/click.wav) with Python 3.11+ (standard library only).

```bash
python -I -B scripts/wave_chunk_ledger.py assets/click.wav
```

Success returns one JSON object on stdout (exit 0). On input or profile errors, report the stderr diagnostic (exit 2, no JSON); do not guess missing values.

Here `JUNK` at 12 occupies 8 + 3 + 1 bytes. `fmt ` therefore starts at 24 and `data` at 48. Audio is `[56,61)`, not `[44,62)`. The last byte is a pad. Expect `frames=5`, `sample_rate=8000`, `seconds=0.000625`.

## Check independently

Reconcile `12 + 12 + 24 + 14 = 62` with the RIFF field `54 + 8`. Compare `5 / 8000` seconds with the editor's unrounded frame export, not a rounded display. A growing metadata chunk should move the audio start without changing that count.

Limit this helper to 64 MiB, 16,384 top-level chunks, printable IDs, 16-byte PCM format records or 18 bytes with zero extension length, and 8/16/24/32-bit samples. Do not apply the formula to compressed data, RF64, RIFX, extensible formats or nested wave lists. The map says nothing about sample quality or the meaning of a tail.
