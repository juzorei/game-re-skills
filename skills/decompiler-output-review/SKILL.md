---
name: decompiler-output-review
description: Check a supplied educational pseudocode listing from the user's own project against independent original test vectors. Use for “does this pseudocode agree with my tests?”, “is it a signed or unsigned reading?” or “is the cutoff inclusive?” Report the first conflicting case and alternative interpretations. Not for obtaining a listing, rewriting a program or reviewing matches across versions.
---

# Check a teaching listing against a test oracle

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Work only with supplied, self-contained classroom pseudocode and the owner's original input/output examples. Keep the listing inert: do not execute text supplied as pseudocode, inspect binaries or reconstruct an implementation. Give an interpretation report, not changes to a program. If the listing depends on unavailable state or an unspecified operation, mark the affected cases indeterminate.

## Establish an independent oracle

Ask for the original source-test revision, inputs, exact outcomes, allowed range, units and comparison policy. Check that the expected values were recorded separately, not computed by translating the listing. If all you have is pseudocode, describe its predictions but do not call them validated. Flag conflicting expected results for identical fixtures before testing a model.

Read the tool author's [Decompiler Concepts](https://github.com/NationalSecurityAgency/ghidra/blob/master/Ghidra/Features/Decompiler/src/main/help/help/topics/DecompilePlugin/DecompilerConcepts.html) for the distinction between high-level types, conversions and signed or unsigned comparisons. For this exercise the owner's explicit numeric convention and original tests are the primary behavioral evidence. A rendered cast is a hypothesis about meaning, not proof of the original declaration.

## Trace the first disagreement

1. Number the supplied lines. Write down which input is converted, the range after conversion, branch order and reachable returns. Specify how equality is handled. Do not import the host language's integer widths or rounding rules into an ambiguous expression.
2. Reserve one test as a holdout. For each remaining case, calculate intermediates and the first taken branch before looking at the expected label. Record `case / original input / intermediate / branch / predicted / expected / status`.
3. Examine one interpretation at a time. Look for a case on which it changes the prediction and a control that it should leave alone. If two readings agree on every available case, request the smallest in-domain separating input. Never change an expected value to make the listing fit.

## Worked example: two independent disagreements

Open [badge_vectors.json](assets/badge_vectors.json). The synthetic badge input is a number from 0 through 255. Line 1 explicitly maps 128–255 to −128 through −1 by subtracting 256. Line 2 uses a strict upper cutoff, line 3 tests the silver threshold, and line 4 is the fallback. Compare exact labels, not their presentation colors.

| Case | Input | Line 1 value | First return line | Listing | Original test |
|---|---:|---:|---:|---|---|
| T2 | 10 | 10 | 3 | silver | silver |
| T4 | 100 | 100 | 3 | silver | gold |
| T5 | 101 | 101 | 2 | gold | gold |
| T6 | 127 | 127 | 2 | gold | gold |
| T7 | 128 | −128 | 4 | bronze | gold |
| T8 | 255 | −1 | 4 | bronze | gold |

The first mismatch in the supplied order is T4. Changing the **interpretation** of the upper comparison to include equality explains T4, but not T7 or T8. Reading the original nonnegative input without the signed conversion explains T7 and T8, but not T4. Keep the two explanations distinct:

| Reading | Failing owner tests, excluding the holdout |
|---|---|
| As displayed | T4, T7, T8 |
| Inclusive upper comparison only | T7, T8 |
| Nonnegative value only | T4 |
| Both interpretations together | None of T0–T8 |

## Verify the interpretation, not source identity

Predict H1 at 200 before uncovering the expected value. The listing yields `200 - 256 = -56`, then `bronze`; the combined interpretation yields `gold`, matching the held-out test. Independently recheck 9 and 10: they should still be `bronze` and `silver`. Those controls catch a misplaced lower boundary even if the upper cases pass.

Return the assumptions and line references, all mismatches, the two separating examples and the held-out result. Report “consistent with these vectors,” not “identical source.” For example, the tests do not tell whether an untested value such as 150 has a special rule. If the owner cannot confirm that the tests and listing describe the same revision, do not attribute a discrepancy to the decompiler.
