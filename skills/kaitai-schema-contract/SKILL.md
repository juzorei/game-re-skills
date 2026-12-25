---
name: kaitai-schema-contract
description: Turn an evidenced binary layout into a Kaitai Struct .ksy contract with explicit section bounds and positive and negative fixtures. Use for “write a schema for my length-prefixed records”, “Kaitai reads into the footer” or “should size go on the repeated field?” when the layout and length units are known. Not for guessing an unknown stride or validating a writer.
---

# Specify a bounded Kaitai Struct reader

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Work on permitted plain exports or invented bytes. Request a documented offline export for packed or protected inputs. Use a local compiler and runtime if available; do not upload user files to a web IDE.

## State the contract before writing YAML

1. Record the format revision, byte order, offset origin and half-open section range `[start, end)`. For each length, name its unit, whether it includes its own header, and its evidence. A byte count is not a record count. Compare an empty section and a multi-record section whose records differ in width.
2. Require `start <= file_size`, `length <= file_size - start` and enough remaining bytes for any required suffix. Cap lengths and counts **before** allocating or iterating. For an untrusted revision, stop instead of reusing an old bound. State any size limit imposed by the reader rather than the format.
3. Make advancing the stream unavoidable: even a record with an empty payload must consume its header. Give an unknown tag a bounded opaque payload, not a guessed enum meaning. If the final bytes might be alignment rather than another record, ask for a boundary rule; do not silently catch EOF and discard a partial item.

## Apply the User Guide's section pattern

The [Kaitai Struct User Guide, §5.2, “Repeating until total size reaches limit”](https://doc.kaitai.io/user_guide.html#repeat-until-size-limit) gives a `total_len: u4` example. In that example, assigning `size: total_len` and `repeat: eos` to the same `entry` sizes **each** iteration. Instead, a single `file_entries` field gets that size and its inner `entry` sequence repeats to the substream's end. Reuse this distinction, not the guide's field widths.

Use [marker_export.ksy](assets/marker_export.ksy) as a complete synthetic example. It specifies one map-marker export, not an arbitrary container:

| File range | Rule |
|---|---|
| `[0, 3)` | Bytes `4d 4b` and revision `01` |
| `[3, 5)` | Little-endian `u2` named `len_entries`, counting only the next section; this reader caps it at 4096 bytes |
| `[5, 5 + len_entries)` | A single `entry_section` containing zero or more records: `tag:u1`, `len_payload:u1`, then exactly `len_payload` raw bytes |
| `[5 + len_entries, 8 + len_entries)` | Fixed footer `45 4e 44` (`END`) |

Keep `size: len_entries` on `entries` and `repeat: eos` on `entry_section.records`. The substream cannot read from the footer. The outer sequence checks the footer but does **not** assert whole-file EOF. For this standalone envelope, separately require `file_size == 8 + len_entries`; when embedded, compare against the supplied slice instead.

## Predict successes and failures

Use [marker_vectors.json](assets/marker_vectors.json). Each `hex` string is one independent file; spaces are for readability. Offsets start at zero. Compare decimal tags and lowercase payload hex, including empty values.

- `two-widths`: `10 02 2a 00` and `f3 01 80` occupy 4 + 3 bytes. Expect two records, an opaque `80` for tag 243 and the footer at offset 12. An empty section instead puts it at 5.
- `would-borrow-footer`: only the second payload length changes from 1 to 2. The file length still matches. Reject the read inside the section: only one payload byte remains. A top-level size check alone misses this defect.
- `partial-record-header` lacks even the length byte. The version and footer counterexamples must fail their respective validations. `extra-byte` may parse a prefix but must fail the envelope check. Do not classify an import or compiler error as a successful rejection.

## Verify and deliver

From the skill directory, with a compatible pre-existing compiler and a separate empty output directory, a typical generation command is `ksc -t python --outdir scratch assets/marker_export.ksy`. Check the installed compiler's help for its executable name and options. Use the matching runtime in a trusted local harness. For each input, decode the hex to bytes, parse a fresh stream and apply the envelope check. In the Python target the positive-case checks are:

```python
# case is one accepted vector; MarkerExport is the generated class.
raw = bytes.fromhex(case["hex"])
doc = MarkerExport.from_bytes(raw)
assert len(raw) == 8 + doc.len_entries
assert 5 + doc.len_entries == case["footer_offset"]
assert [{"tag": r.tag, "payload_hex": r.payload.hex()} for r in doc.entries.records] == case["records"]
assert sum(2 + len(r.payload) for r in doc.entries.records) == doc.len_entries
```

Hold back `held-out-embedded-footer` until the schema is fixed. Predict two records: a zero-length payload followed by a three-byte payload equal to `END`. Only the second `END` is the footer. Independently sum the widths and check the predicted offset against the hex. A reader that scans for a delimiter fails here.

Return the schema, size ledger, compiler/target/runtime used, and expected versus actual outcome for every vector, distinguishing parser rejection from envelope rejection. If no compiler is available, label checks as manual or structural, **not compiled**. Successful parsing cannot tell what tag 243 means or establish that a writer will preserve it; ask for a controlled editor export before naming it.
