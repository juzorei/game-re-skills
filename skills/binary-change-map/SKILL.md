---
name: binary-change-map
description: Map contiguous byte differences at the same offsets in two local binary exports. Use for "which byte ranges changed?", "compare these two .dat files against an idle capture" or "did the files differ before the extra tail?" Separate control overlap and unpaired bytes. Not for comparing JSON paths, aligning shifted records, finding field meanings or making patches.
---

# Map changes by byte position

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Work on authorized, local, stationary data copies only. Never run the inputs, modify originals, attach to processes or work around protections, DRM or licensing. Keep potentially identifying bytes out of the report.

## Establish a comparable pair

1. Label the baseline `before` and the second export `after`. Record the build, exporter settings and single intended change. If settings differ, describe byte positions only.
2. Ask for a no-action `control` exported again from the same baseline after a similar delay. Do not use a repeat taken after the change. A missing control and a zero-byte control mean different things.
3. Confirm that file offsets, not logical records or JSON paths, answer the question. An exporter may reorder or resize records. A positional map never realigns them.

## Compare the files

Run [binary_change_map.py](scripts/binary_change_map.py) with Python 3.11+ and its standard library. This command is relative to the installed skill directory. From another trusted directory, supply full paths to the script and copies. Omit `--control` and its path for a plain pair.

```bash
python -I -B scripts/binary_change_map.py assets/before.dat assets/after.dat --control assets/idle.dat
```

Read one JSON object on stdout (exit `0`, even for differences). On exit `2`, report the stderr diagnostic instead. The helper reads in blocks and rejects more than 100,000 ranges in any list rather than silently dropping differences. For smaller aligned exports, note their original starting offsets separately.

## Interpret the map

Treat every `[start, end)` as zero-based file offsets in bytes. The length is `end - start`; `end` itself is excluded. The JSON pair `[1,4]` means offsets 1, 2 and 3.

- Check `comparison` (`same_offset`) and `before_size`, `after_size`, `control_size` in bytes. A null control size means no control was supplied.
- Read `changed` as maximal unequal runs *within the common length* of before and after. `tail` is null for equal lengths, otherwise `only_in` names the longer file and `range` covers just its unmatched suffix. A tail is never a replacement run.
- Read `control_changes` and `control_tail` independently, comparing **before to control**, not after to control. Idle-only changes remain visible here.
- Split `changed` at control boundaries. `ambiguous` means the control also differed there, even if the new byte values disagree. `candidates` means the control matched the baseline there. `uncontrolled` means the supplied control ended too soon. With no control, all changed runs are provisional candidates. None of these groups includes a tail.

## Example and independent checks

For the [baseline](assets/before.dat), [second copy](assets/after.dat) and [idle copy](assets/idle.dat), expect these report fields:

```json
{
  "changed": [[1,4],[7,8]],
  "tail": {"only_in":"after","range":[8,10]},
  "control_changes": [[2,3],[5,6]],
  "candidates": [[1,2],[3,4],[7,8]],
  "ambiguous": [[2,3]],
  "uncontrolled": []
}
```

Check offset 2 manually: `20` became `22` after the action and `23` at idle (hex). Offset 5 changed only at idle. The four paired differences split into three candidate bytes and one ambiguous byte. The additional `fe ed` are outside the baseline. Rerun without the control: `candidates` should equal `changed`. Compare the baseline with itself: expect `[]` and a null tail.

**When you cannot tell:** `ABCD` versus `AXBCD` gives a changed run `[1,4)` and an after-only suffix `[4,5)`. The suffix contains `D`, not `X`. This map cannot tell where an insertion happened or even whether an insertion caused the differences. Ask for aligned records or a fixed-length re-export before making that inference.

## Deliverable

Return the command, roles and lengths, the paired ranges by group, idle-only evidence and each separate tail. State whether the control was missing or short. Verify that group lengths sum to the changed byte count. For any proposed association, request an independent action/control pair and report whether the positions recur; do not claim causality or a safe edit.
