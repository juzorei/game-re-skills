---
name: behavior-state-machine
description: Derive an observed state-transition table from an offline CSV of per-tick states and events. Use for “draw the door states from my trace”, “which actions leave this NPC idle?” or “why does the same input have two outcomes?” when adjacent observations are available. Not for finding the first differing tick between two replays or guessing hidden code.
---

# Derive a state machine from observations

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use a redacted copy of a permitted offline export. Describe what the observer could see at its sampling rate. A graph of sightings is neither a complete machine nor a controller for a running game.

## Fix the observation boundary

Ask what one tick means, which entity is tracked and whether the state is sampled **after** the event on that row. Keep build, settings, state vocabulary and sampling phase consistent. Split different entities and restarts into distinct run IDs. Compare separate cohorts if a version or rule differs.

Prepare a UTF-8 CSV (optional BOM) with exactly these four comma-separated columns in any order and at least one data row:

| Column | Meaning |
|---|---|
| `run` | One uninterrupted history of one entity. Runs may interleave. |
| `tick` | Nonnegative ASCII decimal integer, strictly increasing within that run. `02` and `2` are the same tick. |
| `state` | Visible label at the end of this tick, not a proposed internal state. |
| `event` | Event applied since the preceding tick. Use an explicit `wait` for a **known** no-action step. |

Keep nonblank labels exact, including case and spaces. Reject NULs, incomplete rows and duplicate ticks. Keep the first observation of each run as an anchor; its event has no observed source. If the source records pre-event states, establish the correct event-to-result alignment before converting. Do not label missing events as waits, interpolate ticks or sort out-of-order data into a plausible story. Split at uncertain intervals instead.

## Count edges, then challenge the model

Run the read-only [helper](scripts/behavior_state_machine.py) with Python 3.11+ (standard library only). These paths are relative to the installed skill folder; use absolute paths from another trusted directory. Do not execute anything from the input folder.

```bash
python -I scripts/behavior_state_machine.py assets/door.csv
```

Exit `0` emits one JSON object on stdout, including when contradictions exist. Invalid arguments, unreadable files or invalid CSV data produce a diagnostic on stderr, no report and exit `2`. Correct the input at its source rather than using a partial prefix.

1. For two successive observations of a run at `t-1` and `t`, read the edge as `state[t-1] --event[t]--> state[t]`. Keep self-loops. Each `transitions` entry gives its count and the **first in file order** destination witness (`run`, `tick`).
2. Inspect `gaps` as inclusive missing ranges. A gap removes the edge across it; the next observation is a new anchor. `states` includes isolated sightings. With no adjacent samples, report no observed transitions, not a machine with no possible moves.
3. For each `(from, event)` with multiple distinct targets, read `contradictions` and quote a witness for **each** target. This contradicts a deterministic rule based only on those two labels. It does not prove randomness, a bug, or any particular hidden guard. Two different events leaving the same state are not a contradiction.
4. Test a proposed guard on separate runs, not by renaming states after seeing their outcomes. Record its value **before** the input and check the partition on a held-out run. Do not turn frequencies from a selected trace into transition probabilities.

## Worked example and cross-check

For the [synthetic door](assets/door.csv), expect 10 observations, two runs, three states, and five distinct edges. `closed + use` gives `opening` twice (A:1 and A:5) and `closed` once (B:1). Report both. B:2 is missing: even though B:3 says `open,use`, it supplies no third target. A:3 is a real `open --wait--> open` self-loop.

Recount the seven one-step observations: `10 rows - 2 initial anchors - 1 gap boundary = 7`. Subtract **one per gap**, not the number of ticks inside it. Check that each first witness and its preceding per-run row agree with the reported edge. On a copy containing only A, expect five counted steps, no gap and no contradiction. Duplicate A:5 on a separate copy; expect exit `2`.

Return the sampling convention, run boundaries, gaps, counted edges with witnesses, and conflicting pairs. For the door, ask for a held-out pair of runs with the latch visibly engaged versus released before `use`, all else equal. Until then, say that the trace cannot tell whether latch position explains the split. Leave untested state/event pairs unspecified.
