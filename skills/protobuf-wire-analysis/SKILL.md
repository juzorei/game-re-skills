---
name: protobuf-wire-analysis
description: Map field numbers, byte ranges and wire types in one local, unencrypted Protocol Buffers teaching sample, as raw bytes or hex. Use for "where does each protobuf field start?", "how big is this LEN field?" or "why does this hand-written varint run off the end?". Not for traffic captures, schema recovery, decoding application values or generating code.
---

# Walk a Protobuf wire sample

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only synthetic examples or authorized local, unencrypted teaching data from a known serializer. Do not collect traffic, process external service messages, work around protections, infer a protocol implementation or turn a payload into executable code. No generated classes, supplied parsers or schema plugins are needed.

## 1. Check the input boundary

- Require exactly **one** unframed serialized message, not a file header, length-prefixed stream, compressed envelope or transport packet. Ask how its start and end were established. There is no required top-level terminator; concatenated messages may look like one valid sequence of fields. Do not scan for a plausible starting byte.
- Confirm whether the file is raw bytes or ASCII hex pairs. For hex, allow whitespace between whole bytes, but no addresses, comments or `0x` prefixes. Use at most 1 MiB of input (including hex text and spacing) and 10,000 top-level occurrences.
- If the boundary or representation is unknown, ask for one documented, locally generated fixture rather than guessing. An empty serialization is possible, but supplies no field evidence.

## 2. Map occurrences, not a schema

Run [protobuf_wire_analysis.py](scripts/protobuf_wire_analysis.py) with Python 3.11+ (standard library only) from this skill folder. Use absolute paths from any other trusted directory.

```bash
python -I scripts/protobuf_wire_analysis.py assets/sample.hex --hex
```

For a raw sample, replace the path and omit `--hex`. Exit `0` prints one JSON report on stdout. Exit `2` reports an input error on stderr, never a partial map. For a wire error, the offset is in message bytes, not hex characters. Check the indicated tag, prefix or value against the supplied boundary; do not silently truncate or resynchronize.

Read `fields` in occurrence order, including repeated field numbers. Each `offset` is zero-based. The exclusive end is `offset + size_bytes`, counting tag, any length prefix and the body. `payload_bytes` excludes tag and length prefix. No field values are printed.

| `wire_type` | How to advance after the tag | What cannot be concluded |
| --- | --- | --- |
| 0 (VARINT) | Continue through the first byte with its high bit clear, at most 10 bytes and 64 bits. | Integer interpretation, signedness, boolean or enum. |
| 1 (I64) | Skip exactly 8 bytes. | Double versus a fixed-width integer. |
| 2 (LEN) | Read a nonnegative length up to `2^31 - 1`, then skip exactly that many bytes. | Text, bytes, packed values or a nested message. Leave the body opaque, even if it looks parseable. |
| 5 (I32) | Skip exactly 4 bytes. | Float versus a fixed-width integer. |

Reject field zero, tags outside 32 bits, overflowing or truncated varints and bodies past the end. Groups (3 and 4) are unsupported, not necessarily corrupt; 6 and 7 are invalid. The helper checks widths, not minimal encoding or schema rules. A repeated number does not establish the declared cardinality.

## Example and verification

For “Does the second tag start an embedded message?”, run the command on [sample.hex](assets/sample.hex). The 12-byte result should contain these three occurrences:

| Offset | Field | Wire | Whole bytes | Payload bytes |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 1 | 0 | 3 | 2 |
| 3 | 2 | 2 | 4 | 2 |
| 7 | 3 | 5 | 5 | 4 |

Check the tag arithmetic by hand: `field = tag >> 3`, `wire = tag & 7`. At byte 3 the tag `12` (hex) gives field 2, wire 2. The next byte `02` limits the body to `[5, 7)`. The bytes `08 01` might themselves look like a field, but nothing here distinguishes a submessage from other LEN contents. Do not recurse.

Verify that successive ranges touch without overlap and `3 + 4 + 5 = message_bytes = 12`. A separate teaching sample missing the last byte should fail at offset 7, not report two successful fields.

## Deliverable

Return the command, input representation, boundary source, message size and occurrence table. State which bounds you verified and which meanings remain unknown. A successful walk is not proof of the format or schema. For semantic questions, request the author's documented field definition or a controlled fixture; do not invent names or types.
