---
name: reproducible-build-diff
description: Compare two supplied inventories from your own offline builds by artifact path and SHA-256, plus size, mode and modification time for JSON inputs. Use for “which packaged files actually changed?”, “did my rebuild only touch timestamps?” or “what was added or dropped?” Accept GNU sha256sum text for digest-only comparisons. Not for attributing a difference to a specific compiler pass or reading executable internals.
---

# Compare the evidence from two builds

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only inventories of the user's own builds or the invented examples below. Document compatibility and reproducibility, not program internals. The helper reads only the two supplied text reports. It does not walk a directory, open the listed paths, recompute digests, run build products or modify either input.

## Establish what was measured

Record the source revision, dependency lock, recipe, toolchain, target, configuration, locale, working-root policy and output selection. Ask whether each manifest describes loose files, members of a package or the final package itself. Compare like with like, including the same inclusion rules, path origin, digest scope and timestamp precision. If these differ, report a descriptive inventory diff, not a controlled reproducibility result.

Use the [Reproducible Builds definition](https://reproducible-builds.org/docs/definition/) to distinguish agreement of specified outputs from agreement of build logs. Consult the project's [timestamp guidance](https://reproducible-builds.org/docs/timestamps/) when designing a time control. A changed filesystem timestamp is metadata for a loose file but may also affect the bytes of a containing archive.

## Prepare the input contract

Require a UTF-8 JSON object (optional BOM) with exactly `build` (a nonblank printable label) and `artifacts` (an array of regular-file records). Each record has exactly these fields:

| Field | Required interpretation |
|---|---|
| `path` | Unique printable relative path, case-sensitive, `/` separators, no colon, backslash, empty, `.` or `..` component. No case folding or Unicode normalization. |
| `size` | Byte count, nonnegative JSON integer, not a Boolean. |
| `sha256` | SHA-256 of **the entire file** as 64 hexadecimal digits. Letter case is immaterial. |
| `mode` | Permission string such as `0644` or `0755`, a leading zero and three octal digits. |
| `mtime` | Nonnegative integer seconds since the Unix epoch, not milliseconds or local time. |

Use only recorded values. If a producer lacks modes or uses a different time basis, request compatible exports; do not invent defaults. Duplicate JSON keys or paths and conflicting sizes for a single digest invalidate the comparison. File ordering and build labels do not determine equality. Empty lists are allowed but give no evidence of successful production.

## Compare and classify

Run the standalone [inventory CLI](scripts/reproducible_build_diff.py) with Python 3.11+ and the standard library. Paths are relative to the installed skill directory. From another trusted directory use absolute paths. Give it small local inventory files, not artifact directories; it holds both inventories in memory.

```bash
python -I scripts/reproducible_build_diff.py assets/build_a.json assets/build_b.json
```

Exit `0` prints one JSON report, **even for differences**. Invalid arguments, inaccessible files and invalid records give a diagnostic on stderr and exit `2` without partial JSON. Read `builds` and each `changes` pair as `[left, right]`. Lists are ordered by path. Every path belongs to exactly one category:

- `removed` or `added`: present on one side only. Do not infer a rename or deletion cause.
- `content_changed`: the reported digest differs, even if the lengths agree. The same entry includes any differing metadata.
- `metadata_only`: same reported digest and size, different `mode` or `mtime`. A permission change can still affect usability.
- `unchanged`: all recorded fields agree. This says nothing about omissions, archive order, ownership or unrecorded attributes.

## Optional: compare two GNU `sha256sum` reports

Use saved [GNU SHA-2 utility output](https://www.gnu.org/software/coreutils/manual/html_node/sha2-utilities.html) in the [untagged line format](https://man7.org/linux/man-pages/man1/sha256sum.1.html). Do not run a checksum utility or open paths in the lists. JSON is the default; opt in for **both** inputs:

```bash
python -I -B scripts/reproducible_build_diff.py --format sha256sum assets/build_a.sha256.txt assets/build_b.sha256.txt
```

Require nonempty UTF-8 reports (optional BOM), one row per file: 64 hex digits, one space, a space (text) or `*` (binary), then a relative filename. For example, the separators are `  ` or ` *`, not a tab. Strip at most one leading `./` from names; otherwise preserve spaces and case, applying the JSON path rules above. Reject duplicate normalized paths, `-`, blank lines, escaped names, tagged output and NUL-delimited lists. Use comparable hashing conventions: the marker is not a permission mode, and text processing on some systems can change the bytes hashed.

For [list A](assets/build_a.sha256.txt) and [list B](assets/build_b.sha256.txt), expect the note replacement, `data/map.txt` in `content_changed` with the two digests, and `ui/hud.txt` and `data/wind.txt` in `matching_sha256`. Unlike JSON, there are **no** build labels, `unchanged` or `metadata_only` conclusions. `unavailable` lists `size`, `mode` and `mtime` for every path. A digest match cannot show whether the timestamp changed; use full JSON for that question. The same exit and stream rules apply.

## Worked JSON comparison and independent checks

[Build A](assets/build_a.json) and [build B](assets/build_b.json) each list four files. Expect one path per category. `notes/old.txt` disappears and `notes/new.txt` appears. `ui/hud.txt` agrees. `data/wind.txt` changes only its timestamp by 60 seconds. `data/map.txt` also shifts by 60 seconds, but its seven-byte payload changes, so a timestamp-only explanation fails.

Recreate the payload evidence without opening any listed paths: the map contains the ASCII text `map-v1` in A and `map-v2` in B, each followed by a single LF. The remaining basenames `hud`, `wind`, `old` and `new` are their exact ASCII payloads plus LF. For example, `python -I -c "import hashlib; print(hashlib.sha256(b'map-v2\n').hexdigest())"` should give `177f243f728915493372ec2599864a243335239a8dbf179cde67a1df7ef2e815`.

Compare A to itself: expect four unchanged entries and four empty difference lists. Reverse A and B: additions and removals exchange places and every changed pair reverses. For real data, request a fresh clean build with inputs held fixed and independently verify a reported change against the owner's recorded bytes. If comparing packages, include the final package digest too.

Return the inventory scope, build pair, category counts, affected paths and distinguishing fields, followed by a separate explanation of what is still untested. The inventories alone cannot tell whether time, source edits, packaging or another input caused a changed digest. Never certify full reproducibility solely from matching manifests.
