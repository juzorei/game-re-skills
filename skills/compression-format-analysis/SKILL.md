---
name: compression-format-analysis
description: Check one small gzip member or zlib-wrapped DEFLATE stream from your own local data export. Use for "is this gzip or zlib?", "does the trailer check pass?" or "check a truncated stream without extracting it to disk". Bound both input and decoded bytes. Not for archive extraction, arbitrary wrapper discovery, raw DEFLATE guessing or opening the payload.
---

# Verify one bounded compressed data stream

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Accept only the user's own authorized, small, plain local test exports or the synthetic streams here. Never execute, display, save, recursively decode or pass the payload to another interpreter. Do not analyze cryptography, protected files, DRM or licensing. Do not extract archives or follow stored filenames.

## Establish the container and limits

Ask for the exporter's documented wrapper and whether the copy is complete, starts at byte zero and contains exactly one stream. A suffix is not evidence. DEFLATE is a compression method; gzip and zlib are different wrappers. ZIP is an archive format, not another name for either wrapper.

| Candidate | Header evidence | End-of-stream evidence |
| --- | --- | --- |
| gzip | `1f 8b`, method 8 and no reserved flag bits in the fixed header. Optional fields can move the payload start. | The decoder verifies the CRC-32 of uncompressed bytes and ISIZE, the length modulo `2^32`, in the little-endian trailer. |
| zlib | CMF method 8, window indicator at most 7, and the 16-bit big-endian CMF/FLG pair divisible by 31. Do not require a particular compression level. | The decoder verifies the big-endian Adler-32 trailer. Preset dictionaries are outside this check. |

Require at most **65,536 input bytes** and **262,144 decoded bytes**. The helper enforces both limits independently with one extra byte to detect overflow. It does not allocate from a declared size, use an unbounded flush, trust a compression ratio, retry other codecs or follow nested data. If the limits are exceeded, request a smaller complete test export; slicing a stream is not a valid substitute.

## Run the read-only check

Use [compression_format_analysis.py](scripts/compression_format_analysis.py) with Python 3.11+ and standard-library `zlib` from the installed skill directory. From another trusted directory supply absolute paths. Each invocation reads one file and returns only wrapper information, byte counts and passed checks.

```bash
python -I -B scripts/compression_format_analysis.py assets/gzip.dat
python -I -B scripts/compression_format_analysis.py assets/zlib.dat
```

On exit `0`, the decoder reached the end of a single stream, checked its trailer within the limits and left no extra bytes. Read one JSON object on stdout. On exit `2`, quote the stderr diagnostic and withhold a success claim. A failed decode need not isolate the exact fault. Extra bytes, even a second valid gzip member, are outside this **single-member** policy; this does not make all multi-member gzip files invalid.

## Example and controls

The [gzip sample](assets/gzip.dat) and [zlib sample](assets/zlib.dat) wrap the same five synthetic bytes. The first command returns:

```json
{"wrapper":"gzip","input_bytes":25,"output_bytes":5,"verified":["crc32","isize"]}
```

The second should report `wrapper` = `zlib`, 13 input bytes, 5 output bytes and `verified` = `["adler32"]`. Cross-check the stored sizes and byte order: the gzip trailer ends in `05 00 00 00`; the zlib header is `78 9c`, and `0x789c % 31 = 0`. The zlib trailer is `06 05 01 b9`, not a length. Identical decoded counts alone do not establish identical content.

Use the [CLI tests](tests/test_compression_format_analysis.py) as negative vectors. A missing final byte, changed checksum, incorrect gzip ISIZE, second member or 262,145 decoded bytes must give exit `2` with no payload or partial JSON. A complete stream with exactly 262,144 decoded bytes is within the limit. No archive paths are created.

**When you cannot tell:** a short prefix, a raw DEFLATE fragment or a stream requiring a dictionary cannot establish a supported complete wrapper. Request the producer's settings and a complete standalone export. A passed integrity check does not establish provenance, safety or semantic correctness.

## Deliverable and sources

Return the command, declared boundary, limits, observed wrapper, counts, verified checks and remaining uncertainty. Distinguish unsupported input and validation failure from a verified stream. Consult [RFC 1950, zlib](https://www.rfc-editor.org/rfc/rfc1950), [RFC 1951, DEFLATE](https://www.rfc-editor.org/rfc/rfc1951), [RFC 1952, gzip](https://www.rfc-editor.org/rfc/rfc1952) and [Python's bounded decompression API](https://docs.python.org/3/library/zlib.html#zlib.Decompress.decompress).
