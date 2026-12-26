# Interchange profiles, version 1

Use these optional profiles to pass reviewed observations between offline tools. They are **not** a new default output for the installed helpers. From a repository checkout:

```sh
python -I scripts/check_contract.py contracts/ranges.json
python -I skills/binary-structure-visualizer/scripts/binary_structure_visualizer.py contracts/ranges.json --format re-ranges/v1
python -I scripts/check_contract.py contracts/evidence.json --payload
```

The first command reports `valid: true` and the schema. The second maps four uncovered and two overlapping bytes. The third prints the original evidence report without its outer `schema` field. `--payload` removes **only** that field. It does not convert units, fill gaps or check that the reported observations actually occurred. On invalid input the checker exits 2, prints a diagnostic to stderr and no JSON. Run the checker from the repository; no skill depends on it at installation time.

Each linked example is a complete UTF-8 object. Use `schema` exactly as shown. No duplicate keys or non-finite numbers. The checker reads up to 2 MiB; lists of spans, events, metrics, nodes and edges are limited to 10,000 entries each. Use integers for exact coordinates, not floats, strings or booleans. Coordinates range from 0 through 2^63−1. Labels are printable, nonblank and case sensitive. Paths inside payloads are labels, never inputs to open.

| Profile | Meaning and handoff |
|---|---|
| [re-ranges/v1](ranges.json) | `size` in bytes, named `[start,end)` rows in file coordinates. Nonempty and in bounds; overlap is intentional. The visualizer accepts this document directly. Its **legacy** unwrapped input accepts only 26 ranges and 64 KiB. For large maps the renderer also limits displayed owner references. |
| [re-layout/v1](layout.json) | Positive record `stride` in bytes, fields with record-relative `offset` and positive `size`, wholly inside one stride. To place record *i*, add `section_start + i * stride` to each offset, then add the field size for the exclusive end. Check the section extent separately. Both span profiles require unique ASCII names starting with a letter followed by at most 47 letters, digits, `_` or `-`. |
| [re-timeline/v1](timeline.json) | One clock and one `unit` (`tick`, `ns`, `us`, `ms`, `s`); events have a `label` and nondecreasing integer `time`. Equal times preserve input order; that order is not evidence of causality. Never align unrelated clocks without a reference. |
| [re-graph/v1](graph.json) | Unique node labels and directed edges with declared `from` and `to` endpoints plus a `kind`. Repeated edges and cycles are allowed. A dependency is not proof of installation. |
| [re-metrics/v1](metrics.json) | One observation per unique metric `name`, each with `unit` and numeric `value`. Omit unavailable metrics instead of reporting zero. Fractions use binary64; compare like units and measurement populations only. |
| [re-inventory/v1](inventory.json) | Build label and artifacts with relative slash paths, size in bytes, supplied SHA-256, mode and mtime. Feed two checked payloads to [reproducible-build-diff](../skills/reproducible-build-diff/SKILL.md); it also checks consistency across the pair. An inventory is not a verification of local file contents. |
| [re-evidence/v1](evidence.json) | Wrap the [existing 1.0 report](../skills/re-evidence-report/SKILL.md) without changing `schema_version`. The same auditor checks finding IDs, states, source references, independent checks and next steps. |

Keep the measurement origin, build, controls and unknowns with the report. For instance, the two declared fields in `layout.json` cover only six of eight bytes. Do not label the last two as padding without independent evidence. Unknown schema versions are rejected rather than silently interpreted as version 1.
