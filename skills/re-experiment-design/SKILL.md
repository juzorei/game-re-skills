---
name: re-experiment-design
description: Design an offline reverse-engineering experiment when several explanations fit the same observation. Use for “what should I vary next?”, “is this a timer or an action counter?” or “how do I control for background changes?” Deliver controls, separating predictions, an observation log and a held-out check, not just a diff of existing files.
---

# Design an experiment that can disprove a guess

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use permitted offline editor operations, synthetic fixtures or observations from the user's own development build. Keep originals unchanged. If no repeatable reset or reliable observation is available, give a proposed experiment and its limits, not invented results.

## Make a run card before looking at outcomes

- **Question:** choose one observable outcome, its unit, measurement channel and sampling instant. Replace “does the puzzle remember?” with “is the indicator lit immediately after simulation tick 4?” Record the starting value.
- **Reset:** identify the checkpoint, build, settings, mods, seed, simulation rate and input schedule. Restore the same starting conditions for every run. Record accepted inputs, not just attempted presses. Treat one complete reset run as the experimental unit; frames from that run are not independent replicates.
- **Alternatives:** state at least two falsifiable rules. For each, write what would refute it. Add a joint-condition alternative if two factors have always varied together. Pick a schedule where their predicted outputs differ. If every column in the prediction table is identical, redesign the test.
- **Controls:** use a no-action run of the same duration to measure background changes. Separately exercise known negative and positive references through the same measurement channel. A no-action run is not a known negative when time itself is a candidate cause.
- **Decision rule:** specify the comparisons, repeat budget, invalid-run conditions, and a fresh holdout schedule. Alternate or counterbalance ordering to reveal drift. For noisy outcomes, plan independent seed blocks, a meaningful effect size and a precision target in advance; two matching runs are not a probability estimate.

Keep the prediction sheet separate from the observation log. Use one row per run with a unique ID, block, role, reset reference, input sequence and raw readings. Keep failed controls, dropped samples and deviations visible. If a reference fails, set its block aside and repair the measurement before testing the hypotheses. Do not recode an unavailable observation as zero.

## Worked design: what turns on the beacon?

Use the invented `bench-1` scene, default rules, fixed seed 17, one accepted action per simulation tick. The `reset` fixture starts unlit at tick 0 with no queued input. `P` is an accepted pulse; `W` advances one tick without a pulse. Observe the lamp after each step (`0` dark, `1` lit). The separate `dark_reference` and `lit_reference` scenes have known fixed outputs; they test the recorder, not the beacon logic.

Compare three candidate rules for the observed window: **T** lights at tick 4 or later, **P3** lights after at least three pulses, **Both** requires both conditions. Predict before opening [beacon_runs.csv](assets/beacon_runs.csv). Read the final digit of the indicated prefix, counting ticks from 1.

| Schedule and instant | T | P3 | Both | Why observe it? |
|---|---|---|---|---|
| `WWWW` at 4 | 1 | 0 | 0 | Time alone, no input |
| `PPWW` at 4 | 1 | 0 | 0 | Same clock, one pulse below threshold |
| `PPPW` at 3 | 0 | 1 | 0 | Enough pulses before the time boundary |
| `PPPW` at 4 | 1 | 1 | 1 | All agree; not a separating observation |
| `PPWP` at 4 | 1 | 1 | 1 | Delayed third pulse; compare with `PPWW` |

Run the first block, then reverse the test order in the second block with a fresh reset per row. Keep block 3 hidden. Preserve leading zeros when reading `lit_after_each_tick` as text. Check that every input has one reading. Compare `PPWW` with `PPPW` at tick 4: only action 3 differs. Within `PPPW`, compare ticks 3 and 4: the pulse count stays fixed, but elapsed time and the last action differ. Do not use that pair alone to infer the cause.

## Separate evidence from interpretation

- **Observed:** r03 and r12 end dark. r05 and r10 are dark at 3, lit at 4. r04 and r11 end dark; r06 and r09 end lit. The reference rows show their expected outputs in both blocks.
- **Inferred:** the idle results contradict T; the third-tick readings contradict P3. Both fits these trials. The shared positive endpoint alone could not select a rule. Record a mismatch even if a majority of runs fit.
- **Unknown:** these samples cannot distinguish a threshold at tick 4 from a threshold at tick 4 combined with an untested scene condition. They do not reveal an internal counter, reset semantics in another scene or persistence after a later action.

## Recheck and deliver

Freeze the surviving rule and predict `WWWPPP` before revealing block 3. Both predicts `000001`: only the sixth step qualifies. Confirm r13 and r14 first, then compare all six characters of r15. A miss reopens the hypothesis set; do not reuse that run as independent confirmation of a revised rule. If two rules still agree, propose the smallest new schedule where they diverge, or say the present observation channel cannot separate them.

Return the run card, prediction matrix, raw observations by run and tick, control results, rejected rules with counterexamples, surviving alternatives, held-out result and next discriminating trial. For a design-only request, leave outcomes explicitly unmeasured and supply the same recording fields.
