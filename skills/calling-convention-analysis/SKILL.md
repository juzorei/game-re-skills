---
name: calling-convention-analysis
description: Compare a supplied fixed-arity scalar signature, target ABI documentation and normalized compiler reports for both sides of the user's own teaching library. Use for “do my caller and library agree on parameter widths?”, “which argument slot applies?” or “is this the default Windows x64 convention?” Not for discovering a signature from a program or analyzing object padding.
---

# Review a documented library call boundary

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Limit this review to the owner's simple library, public header and supplied compiler summaries. Use source-level types and documented position labels only. Do not obtain program locations, inspect executable instructions, construct calls or modify any program. The task ends with an interface compatibility report.

## Choose the right contract

1. Require the exact shared declaration, both header revisions, target platform, compiler versions, effective calling-convention settings and the direction of the reports (client versus library). Record argument count, order, return type, linkage and whether the declaration is variadic. `extern "C"` alone does not establish the target ABI.
2. Select the documented convention for **that platform**, not just a CPU family. For this exercise use Microsoft's [x64 calling convention](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170), especially parameter passing and return values, and its [x64 scalar type sizes](https://learn.microsoft.com/en-us/cpp/build/x64-software-conventions?view=msvc-170). Do not reuse this table for other platforms, special conventions, variadic functions, methods, aggregates or vector types.
3. Before reading the summaries, derive a row per source position: `ordinal / declared type / value width / class / expected location`. Add a separate result row. Distinguish the width of a value from the capacity of its location. A report showing a location but not a value type cannot establish width agreement.
4. Compare each side to the documented expectation, then to each other. Mark `consistent`, `contradiction` or `not comparable` per row. Agreement between two clients using the same old header is not confirmation of the current contract. Use an owner-generated boundary summary, not an optimized internal helper with a different interface.

## Worked example: mixed scalar positions

Use [score_reports.json](assets/score_reports.json). It contains invented normalized reports, not output syntax to expect from a compiler. The owner's example is a free function with five fixed parameters, C linkage and the default Windows x64 convention:

```cpp
extern "C" int score(int area, double factor, int streak, float bonus, int cap);
```

For this convention the **position** selects a slot among the first four arguments. The scalar class selects the integer or floating-point location in that slot. Do not count floating-point arguments in a separate sequence. The fifth parameter is stack-passed; no location calculation is needed.

| Position | Declared value | Expected report label | Explanation |
|---|---|---|---|
| 1 | `int area` | `RCX:i32` | First integer-position slot |
| 2 | `double factor` | `XMM1:f64` | Second position, even though this is the first floating-point value |
| 3 | `int streak` | `R8:i32` | Third position, not the second integer slot |
| 4 | `float bonus` | `XMM3:f32` | Fourth position, single precision |
| 5 | `int cap` | `stack:i32` | Fifth position; 32 meaningful value bits |
| Result | `int` | `RAX:i32` | Only the declared 32 value bits matter |

`library` agrees with all six rows. `client-a` puts the second value in the expected location but describes `f32`, not `f64`. That is an interface contradiction even though the other five rows agree. Ask the owner for the exact declaration used to generate each report. A stale header is one explanation, not an established cause. Do not treat compatible-looking numerical examples as resolving a width mismatch.

## Verify and report

Hold `client-b` aside and predict its six labels directly from the declaration. Compare in order, including the result: expect six agreements. As a negative control, `unlabeled` reproduces the same labels but lacks a known target and convention. Report it as **not comparable**, not a second confirmation. If a client summary omits parameter 5, request a complete summary rather than assuming the parameter was dropped.

Return the ABI source and target, declaration revision, two-sided ledger, first contradictory position and any missing evidence. Ask for a new pair of reports from clean builds using the same reviewed header to recheck a discrepancy. Matching summaries support this limited ABI comparison; they cannot establish semantic equivalence, library behavior or compatibility under another convention.
