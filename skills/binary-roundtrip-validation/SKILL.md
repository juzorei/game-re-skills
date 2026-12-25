---
name: binary-roundtrip-validation
description: Validate a binary export after parsing and reserialization, with separate semantic, opaque-data and byte-for-byte checks. Use for “my no-op export changed bytes”, “does the writer preserve unknown fields?” or “did this edit only change the requested quantity?” when a layout and a writer or rebuilt output exist. Not for discovering the format or merely comparing two unrelated saves.
---

# Audit a binary round trip

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Keep the original immutable. Use permitted plain exports and separate scratch destinations, never the active save slot. Request an authorized plain export if a protected layer prevents comparison. Record the format revision, editor options and exact reader and writer builds. If only unrelated outputs exist, compare them as samples; do not claim to have tested a round trip.

## Define success before producing the candidate

Set up two trials from the **same original bytes** `A`:

- **No edit:** parse A, serialize that model to fresh `B`, then reopen B with a fresh reader. Require byte identity for a lossless claim. An editor with documented canonicalization may satisfy a different policy; name that policy and still list every byte difference.
- **Controlled edit:** make one stated change to a fresh model and serialize to `C`. Independently write down the target values and allowed byte spans before looking at C. Include only evidenced dependent changes, such as a documented length update. Reject a writer that just returns A even though it passes the no-edit test.

Run the original exporter twice without edits as a control. A timestamp that changes there is evidence of variation, not permission to ignore a whole header. Keep the unfiltered diff alongside any justified normalized comparison. If no writer can be run, label the result as an audit of supplied candidates, not a reproduction of their provenance.

## Keep three comparisons independent

1. **Structure and meaning.** Check the revision, declared counts, bounds, unique keys and complete consumption on both sides before comparing values. For invalid output, mark semantic and opaque comparisons unavailable. Compare the fresh decode against the intended model, including additions, deletions and ordering where significant. Distinguish absent, empty and zero. Use exact numbers unless a documented precision rule requires otherwise. Confirm at least one value with a separate reader, editor or hand decode: the same bug in reader and writer can cancel out.
2. **Opaque bytes.** Inventory each unknown span by owner, relative offset, width and exact bytes, including gaps, reserved fields and tails. Keep the source order for lossless output. Carry raw spans through the model or retain an explicit sidecar keyed by stable identity. Compare each span to its original owner, not just the multiset of bytes. Never substitute zeros for “probably padding.” If a variable-size edit moves an unknown region that may contain offsets, stop unless its relocation rule is known.
3. **Physical bytes.** Report original and candidate lengths, exact equality and zero-based half-open differing intervals. Compare through the longer length, treating missing bytes as different. For insertions, report the first mismatch and unmatched spans, then realign by known boundaries before assigning blame. For an edit, require every change to be inside the predeclared spans **and** verify the new value. A match after a second rewrite only establishes stability of that output, not preservation of A.

## Exercise the writer with fixed vectors

Use [inventory_vectors.json](assets/inventory_vectors.json). Treat each case as a separate trial. Decode the hex strings, not their whitespace. The synthetic inventory is `49 54`, revision `01`, a one-byte count `n`, then `n` six-byte rows and an opaque two-byte trailer. Each row is `id:u16le, quantity:u16le, opaque:2`. Require exactly `6 + 6*n` bytes and distinct IDs. This example defines semantics as the ID-to-quantity map; row order matters only to byte preservation.

The 18-byte source has `42 → 3`, `77 → 5`. Keep `80 01` at row 42 offset `+4`, `aa 7e` at row 77 offset `+4`, and `fe 00` at the end. With `set_quantity: null` allow no byte changes. For `42 → 259`, permit only `[6,8)`; `03 00` must become `03 01`, so only `[7,8)` actually differs.

| Candidate | What the evidence rules out |
|---|---|
| `reordered` | Values and per-ID unknowns survive, but this is not a lossless no-op. |
| `discarded-unknowns` | The map matches while `[8,10)` and `[16,17)` lose information. |
| `unrequested-change` vs `intentional-change` | The exact same bytes fail one contract and pass the other. |
| `edit-ignored` | Exact equality to the source is the wrong result for an edit. |
| `duplicate-key` or `missing-tail-byte` | Do not silently overwrite a key in a map or compare only a common prefix. |

## Recheck and report

Hide `expected` while computing results. Group adjacent unequal offsets into `changed_ranges`; use `null` for an unavailable comparison, not `true`. Check all eight vectors against their answers. Only `no-op` and `intentional-change` should pass this strict policy. Then run both trials with the real writer on a held-out export. Reopen the result independently and check one untouched row and the entire trailer, not just the edited value.

Return the provenance and operation, validity, expected versus decoded fields, opaque-span ledger, lengths and raw differences, allowed exceptions with evidence, and separate semantic and lossless verdicts. If an unexplained byte changes, report its location and request a no-action control or a specification for that span. A successful reload alone cannot tell whether it was safe to discard.
