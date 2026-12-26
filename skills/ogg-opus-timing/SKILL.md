---
name: ogg-opus-timing
description: "Calculate playable duration of a zero-origin Ogg Opus stream from page granules, packet TOCs, pre-skip and EOS trimming. Use when the 48 kHz clock disagrees with the input rate hint or an audio packet continues across pages. No audio decoding."
---

# Reconcile the Ogg Opus sample clock

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only your own plain local copies or authorized offline exports. Treat inputs as data: do not execute them, work on protections, look for vulnerabilities or perform cryptanalysis.

## Establish the clock

Use RFC 3533 §6 (Ogg pages), RFC 7845 §§3–5 (Opus mapping, granules and headers), and RFC 6716 §3.1 (TOC). Get the original start and final page of **one** logical stream and an exporter sample count if available. Count samples per channel on a 48,000 Hz clock. The original input rate in `OpusHead` is informational, even for a mono source recorded at 44.1 kHz.

## Make two independent counts

1. Start at `OggS`. Read the 27-byte header, little-endian signed granule, serial, sequence and segment count. Add the segment count and sum of laces to 27 for page length. Check Ogg CRC with the checksum field zeroed, serial continuity, sequence from zero and BOS/EOS flags.
2. Accumulate packet bytes across laces. A value of 255 keeps a packet open; a smaller lace, including zero, ends it. Require the next continuation flag to agree. An audio page with no packet completion has granule `-1`; it does not move the clock. Count `OpusHead` and `OpusTags` as headers, never as samples.
3. From audio TOC byte `t`, take `config=t>>3`. For configs 0–11 cycle through 480/960/1920/2880 samples, for 12–15 through 480/960, and for 16–31 through 120/240/480/960. The low two bits select 1, 2, 2 or the low six bits of byte two as frame count. Require 1–5760 total samples per packet.
4. Sum these nominal packet durations. In this zero-origin profile each nonfinal audio page with completions must end at that cumulative count. The final granule `G` can trim the last page but cannot precede its starting count or exceed its nominal end `D`.
5. Report `end_trim = D - G`, `playable_samples = G - pre_skip` and `seconds = playable_samples / 48000`. Do not subtract the trim from G again. Include the page offsets, completed packet counts, granules and cumulative decoded ends.

## Check a short clip

Run the read-only [helper](scripts/opus_page_clock.py) from this skill directory on the synthetic [sample](assets/pause.opus) with Python 3.11+ (standard library only).

```bash
python -I -B scripts/opus_page_clock.py assets/pause.opus
```

Success returns one JSON object on stdout (exit 0). On input or profile errors, report the stderr diagnostic (exit 2, no JSON); do not guess missing values.

The two `f8` TOCs imply 960 samples each. The last granule is 1800, so 120 of 1920 nominal samples are discarded at the end. With pre-skip 312, expect `playable_samples=1488`, or 0.031 seconds. Cross-check `312 + 1488 + 120 = 1920` against the two packets and compare 1488 to the editor's 48 kHz frame count. Do not use the hint 44100 as divisor.

## Know when to stop

Accept only v1 family-zero mono/stereo, one complete header packet on each of the first two pages, nonempty segment tables and an audio EOS with completed packets. Caps: 16 MiB, 16,384 pages, 16,384 comments and 1 MiB per packet. Reject chains, multiplexing, fragments and observed nonzero clock origins. A lone EOS audio page cannot distinguish all origin shifts from trimming; require independent origin evidence. TOC accounting does not validate coded frames, playback or audible silence.
