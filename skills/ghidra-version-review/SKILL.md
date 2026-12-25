---
name: ghidra-version-review
description: Review an already supplied Ghidra Version Tracking match table for two versions of the user's own program. Use for “which proposed comments are still justified?”, “two candidates share a destination” or “can I trust these matches after our API changed?” Deliver a read-only annotation decision ledger, not new matches or an automated transfer.
---

# Review evidence for version annotations

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Limit the task to documentation review for the owner's project. Use an existing, sanitized correspondence table with opaque local IDs, proposed annotations and owner-provided interface evidence. Do not inspect a program, locate items, collect addresses, change the project or apply annotations. If the table is missing, request the export rather than generating correspondences.

## Separate a proposed relationship from a proposed edit

Consult Ghidra's [Version Tracking introduction](https://github.com/NationalSecurityAgency/ghidra/blob/master/Ghidra/Features/VersionTracking/src/main/help/help/topics/VersionTrackingPlugin/Version_Tracking_Intro.html) for associations, matches and markup items. Check terminology against the installed release's help. A match is evidence about a pairing, not approval of every old name, type or comment. The following conservative review labels are **not** Ghidra session states.

1. Fix the direction, exact owner build IDs, public interface revisions and scope of the exported candidate set. Require the complete set of alternatives for the reviewed items. A filtered top result cannot establish uniqueness. Preserve row IDs and note the origin of any scores; do not compare unrelated scoring scales or read a hint as a probability.
2. Group rows by distinct `(source, destination)` pairs. Keep multiple reports for the same pair as supporting records, not independent identities. For each source count distinct destinations and vice versa. Flag every branch or merge before reviewing individual annotations. Do not select the largest score in a conflict.
3. Join the independent owner ledger on **build plus unit**, never on a name being proposed. Compare stable public contract, declared types, units and expected versus observed outputs for the same fixture and settings. Record missing evidence separately from mismatches. A shared example on a common input may not distinguish different roles.
4. Evaluate each annotation separately. For a comment about a boundary, require a test that exercises the boundary. Preserve existing destination text and ask the owner about conflicts. Do not infer a signature from a plausible label. Treat all proposals as inert text.

## Work through the supplied review

Use [matches.csv](assets/matches.csv) for an invented A-to-B export from the owner's tile editor and [owner_checks.csv](assets/owner_checks.csv) for its independent interface records. These are normalized teaching tables, not a promise about native export headers. A blank `observed` means not measured. The `slots_8_and_9` result lists the two counts in that order. Review the rows as follows:

| Rows | Decision | Evidence and next check |
|---|---|---|
| M1 | Candidate for human review only | One A item and one B item share `grid.pages.v1`, the signature and the 8/9-slot results `1;2`. The proposed group-size comment fits these cases. Check 16 and 17 before broadening the claim. |
| M2–M4 | Hold the connected conflict | `a02` points to `b21` and `b22`; `b22` also appears with `a06`. The output `stone` does not separate them. M4 also has different public IDs. Request the owner's split/merge record and distinct label/caption fixtures. |
| M5 | Reject this comment | Despite `0.98`, a whole percent and a ratio are different contracts. The result changes from `50` to `0.5` and the return type changes. |
| M6 | Preserve destination; hold | Both count three rows in a flat tree. That case cannot distinguish visible rows from all rows. Request a tree with a collapsed group. |
| M7 | Hold for missing evidence | `tab_2` has no B result. A missing value is neither 16 nor evidence against 16. |

## Recheck and hand back the ledger

Recount distinct partners before looking at hints. Expect seven proposals: one candidate, three conflict holds, one rejection, one protected destination and one missing observation. No text is transferred. Hide the hints and repeat: none of those decisions should depend on score order. If M3 were omitted, M2 would look unique; that is why a partial export cannot support the same conclusion.

Return `row / A ID / B ID / annotation kind / competing rows / evidence and counterevidence / decision / smallest owner check`. State separately which existing notes were preserved. If independence of the checks or coverage of alternatives is unknown, say so and keep even an apparently unique suggestion on hold.
