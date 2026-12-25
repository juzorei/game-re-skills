---
name: compiler-artifact-analysis
description: Design and interpret controlled builds of one small source file owned by the user. Use for “did switching optimization presets change my object size?”, “why are my baseline builds noisy?” or “how do I isolate a compiler setting?” Compare compile reports and artifact measurements, not two full package inventories or the internals of existing programs.
---

# Measure a compiler setting with matched controls

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use the owner's single reviewed source or the synthetic compile-only fixture below. Prefer existing compiler reports when available. Limit observations to documented options, diagnostic status, test outcomes and output sizes. Do not run supplied binaries, inspect instructions or use artifact features to identify an unknown program's toolchain.

## Control the compilation

1. Define a measurable question, such as “How many bytes does the object file gain or lose when only the optimization preset changes?” Name the artifact stage. Do not mix object size with the final linked file, package size, runtime memory or elapsed time.
2. Pin source bytes and line endings, includes, compiler executable and version, target, language mode, working directory, filenames, effective flags and environment overrides. Record build-cache and generated-input policy. Treat a preset as a **bundle** of settings. See the compiler author's [MSVC /Od reference](https://learn.microsoft.com/en-us/cpp/build/reference/od-disable-debug?view=msvc-170) and [MSVC /O1 and /O2 reference](https://learn.microsoft.com/en-us/cpp/build/reference/o1-o2-minimize-size-maximize-speed?view=msvc-170). `/O2` targets speed, not a promised size reduction.
3. Choose one baseline A and one alternative B. Compile fresh in order A, B, B, A to bracket the trial with the baseline. Record each exit status, diagnostics and byte length before retiring that trial's disposable output. Never measure a stale file after a failed compile. Reject a block if inputs drift, a compile fails or a functional control disagrees. Keep rejected observations visible.
4. Within each matched block, compute `range = max - min` per preset and `delta = median(B) - median(A)`. If the observed ranges overlap, show all values and request more clean repetitions before attributing an effect. Even a stable difference does not identify a particular optimization pass.

## Reproduce the teaching example

Use [reward.cpp](assets/reward.cpp) and the recorded [trial measurements](assets/trials.csv). The source is a synthetic offline board-game scoring example with four compile-time checks. For eight occupied slots the score is 40 at chain 2 and 52 at chain 3. These checks validate constant expressions, not execution of the compiled object.

The sample used MSVC 19.51.36248 for x64 with no `CL` or `_CL_` additions. The LF source was 421 bytes, SHA-256 `2ed0a60b434f5a8b69115b2bf2fa6ee9951903f9c50b646908f9b5a8c1ccfef9`. If reproducing locally, copy only this reviewed fixture as `reward.cpp` into a fresh trusted scratch folder. Use a configured x64 developer environment, one output name and no linking. The two command variants are:

```text
cl /std:c++17 /c /W4 /Foresult.obj /Od reward.cpp
cl /std:c++17 /c /W4 /Foresult.obj /O2 reward.cpp
```

Use the same folder throughout a block. Between trials record the length and move only your newly generated `result.obj` out of the working folder. To exercise a separate control, repeat the block in a second scratch folder, holding the source, names and options constant. Do not build from a downloaded directory or reuse unrelated projects. With another toolchain, use its documentation and a new baseline, not these flag names.

## Read the evidence

In the CSV, `block` identifies the workspace, **not** the preset. The two paths contained 55 and 60 characters respectively. All eight compiles exited successfully. The observed lengths are measurements, not expected constants across machines.

| Block | `/Od` bytes | `/O2` bytes | Within-preset ranges | `/O2` minus `/Od` |
|---|---|---|---|---:|
| A | 1463, 1463 | 783, 783 | 0 and 0 | −680 |
| B | 1467, 1467 | 787, 787 | 0 and 0 | −680 |

A cross-block comparison of A1 to B2 gives `787 - 1463 = -676`, mixing the preset with a changed workspace. Use the matched differences instead. Both baselines and both alternatives shift by four bytes between blocks. The path changed, but this observation does not prove which part of the environment accounts for those four bytes.

## Recheck and deliver

Hide block B first. Predict the direction of its matched difference from block A; then check B1 against B2 and B4 against B3 separately. Both differences are −680 bytes. For a new project, ask for a fresh block in reversed order if drift is plausible. Distinguish a repeated size from byte identity: equal lengths alone cannot establish reproducibility.

Return the controlled question, source identity, build context, trial rows, invalid runs, within-preset spread, matched deltas and limits. Do not infer faster execution, different behavior or a particular compiler transformation from size alone. If the original comparison also changed compiler versions or source, request a matched pair before assigning the difference to the preset.
