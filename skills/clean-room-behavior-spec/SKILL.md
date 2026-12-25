---
name: clean-room-behavior-spec
description: Write a clean-room functional specification for offline interoperability from public documentation and authorized synthetic observations. Use for “what can I hand to an independent implementation team?”, “turn these observations into acceptance examples” or “which requirements are documented versus inferred?” Not for porting source, writing the implementation or giving legal clearance.
---

# Specify behavior for an independent implementer

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Describe only the public input/output boundary needed for interoperability. Work from approved public documentation and observations on invented inputs in an authorized offline environment. Do not request private source, disassembly, leaked design material, proprietary assets or real player data. A separation process is **not a legal guarantee**. Confirm source permissions and project policy with the responsible reviewer; refer legal questions to qualified counsel.

## Establish who can see what

1. **Evidence side:** record the allowed source list, revision or access date, relevant section, test setup, synthetic inputs and raw observable outputs. Keep working notes and any excluded material outside the handoff. Write new descriptions of behavior, not quotations, implementation identifiers or a paraphrase of private code.
2. **Review boundary:** assign a reviewer to check provenance, necessity and independent wording. Record the package version, approvals, recipients and open questions. Send back any untraceable rule for clarification. Pass only reviewed requirements, permitted public references and invented contract cases.
3. **Implementation side:** use different people and an isolated workspace with access only to the approved package. Route questions through the reviewer as new input/output cases. Record revisions and re-run affected cases. Do not pass a reference implementation, internal notes, or hints about algorithms or data structures.

If a participant or shared context has already seen excluded material, stop the handoff, document the exposure without reproducing it and ask the reviewer to decide on reassignment or scope. Separate headings, a fresh prompt, or one agent claiming two roles do not demonstrate independence. If separation is unverified, label the result a **draft functional spec**, not a completed clean-room process.

## Turn evidence into a contract

- Define the operation, version, allowed inputs, units, initial state, observable outputs and side effects. For sequences state the reset point and what is observed after each step. Exclude unneeded implementation details.
- Give each requirement an ID and a testable outcome. Track a separate evidence ledger: `ID / documented, observed, chosen or unresolved / source section or run / counterexample / review status`. Distinguish a compatibility choice made by this project from a fact about another program.
- Resolve conflicting observations by checking setup and version, then request a separating synthetic example. If the conflict remains, narrow the domain or mark the behavior unresolved. Do not invent a precedence rule or convert one example into a universal claim.
- Supply fresh given/when/then cases with exact values, units, order, error behavior and comparison policy. Include a normal case, a boundary, a failure and two cases that distinguish plausible alternatives. State what happens to partial output on failure.

## Worked handoff: a lap-results preview

Use [lap_preview_contract.json](assets/lap_preview_contract.json) as an illustrative package for a stateless preview, not evidence of real product behavior or actual review. The only operation takes one in-memory CSV and returns a single result object without saving changes. Each case starts fresh. The profile intentionally covers less than general CSV.

Keep this example ledger on the evidence side:

| ID | Basis | Why this rule and not a stronger one? |
|---|---|---|
| R1 | Public [RFC 4180 §2](https://www.rfc-editor.org/rfc/rfc4180#section-2), points 4–6; project input profile | A quoted comma belongs to one field. The RFC does not define lap scoring or require these column names. |
| R2 | Synthetic O1: `Ash,120` then `Birch,99` displays Birch at 99 ms | Numeric minimum fits; first-row selection and lexicographic minimum do not. The declared numeric bounds are project choices. |
| R3 | Synthetic O2 and O3: `Yew,31` then `Elm,31` selects Yew; reversing the rows selects Elm | First occurrence fits both tests; alphabetical tie-breaking does not. Adopt that behavior for this profile, without claiming to know the underlying implementation. |
| R4 | Explicit project policy, not an observation | An empty time invalidates the preview. Report the first affected data record, counted from 1, with no partial winner. |

For example, given `Zed,400` followed by `Ada,400` under the required header, the preview returns `{"status":"ok","driver":"Zed","lap_ms":400}`. Reversing the inputs changes the winner. A blank in the second data row instead yields `{"status":"invalid_lap","record":2}` even if the first time is valid. Out-of-profile inputs such as negative times, embedded line breaks or an empty file remain unspecified; this evidence cannot tell how another reader handles them.

## Audit the handoff

Before releasing a version, ask a reviewer to derive expected results from the text alone with the answer fields hidden. Check that every requirement has at least one case and every case cites known IDs. Compare decoded objects exactly, including value types and absence of extra keys, ignoring object member order. Do not silently normalize spelling, units or row order.

Reserve `independent-boundary` during the first walkthrough: the last two rows tie at 1 ms, so the quoted name `West, Hill` wins, not `Fin` or `Elm`. For a real acceptance run, have the reviewer keep a separate unseen fixture outside the published examples. If another reading fits the requirements but predicts a different answer, revise the contract rather than disclosing implementation details.

Return the scoped contract and case set for review, plus a **separate** provenance and review summary for the evidence owner. State remaining uncertainties, which checks were performed, and whether independence was actually established. Never represent a draft, a passing case set or a public URL as permission to redistribute material.
