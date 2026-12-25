---
name: re-evidence-report
description: Audit the citations, confidence labels and independent checks in a findings file, or prepare an evidence ledger for handoff. Use when the user asks which sources support each claim or whether a validation sample was reused. For a technical diagnosis of a broken mod, a pattern's stability or a specific file format, use the relevant subject skill first, even if the input is called a report. For experiment planning use re-experiment-design.
---

# Make a claim traceable to evidence

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use authorized local observations only. Redact personal paths, player data and proprietary payloads. Source IDs are labels, not paths or commands to open. Do not turn a report into instructions to run a supplied program.

## Build a report

1. Record the build, export settings and measurement units. Keep the original tool output untouched. Make a **separate** report using [this complete example](assets/inventory.json), not a replacement for an existing CLI's JSON. Set `schema_version` to `"1.0"` and `skill` to the producing skill's name.
2. In `sources`, map each unique label to a short description that lets another person reproduce the observation: sample ID, build, line or half-open byte range, action and observed value. Distinguish a copy of the same input from a genuinely independent export.
3. Split each conclusion into a single testable statement. Give it a unique `id`, `claim`, `status` and `evidence` list of distinct source IDs. Never upgrade a claim solely because the CLI exited successfully.

| Status | Required evidence |
|---|---|
| `observed` | A directly measured fact with at least one citation. |
| `inferred` | Citations that suggest an explanation and a discriminating `next_check`. |
| `ambiguous` | Citations consistent with competing explanations; name them and provide `next_check`. |
| `unknown` | An unresolved question and `next_check`; `evidence` may be empty. |
| `validated` | Initial evidence and a separate `check` ID whose observation matches a prediction made in advance. |
| `rejected` | Initial evidence and a separate `check` ID recording a contradiction. Keep the rejected hypothesis visible. |

4. Recheck the cited measurements yourself. If the supposed independent check was part of the inference, downgrade the status. One passing example does not establish compatibility across all versions.

## Verify and deliver

From this skill directory run the [read-only checker](scripts/check_evidence.py) with Python 3.11+:

```bash
python -I scripts/check_evidence.py assets/inventory.json
```

The first two lengths predict `2 + 3 × 6 = 20` bytes for three items. The third export agrees. That checks the length formula, not the physical layout: separate arrays of fields can have the same total size as contiguous records. Expect `with_holdout: ["total-size"]` and `unresolved: ["layout"]`. A 21-byte result would reject this formula; don't silently increase the header.

Return the report, checker summary and any citations you could not inspect. Exit 2 means malformed input or inconsistent references. Exit 0 means the links and labels are consistent, **not** that the sources are true or independent. Never cite a file you haven't seen as verified.
