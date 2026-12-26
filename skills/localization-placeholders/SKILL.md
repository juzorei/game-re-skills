---
name: localization-placeholders
description: "Compare paired source and translated format strings as argument slots. Use for printf positional reordering, star width or precision, escaped percent signs, or repeated named brace tokens. Report exact consumer differences, not whole-catalog coverage, PO status or ICU rules."
---

# Compare formatting arguments without rendering strings

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Inspect only permitted local string pairs. Never call a formatter, substitute data, evaluate expressions, follow embedded paths or load a game. Establish the actual formatter and version first. Use `localization-audit` for key coverage, fallback, markup or branch policy and `gettext-catalog-review` for native PO structure.

## Define the comparison

Use [POSIX.1-2017 fprintf](https://pubs.opengroup.org/onlinepubs/9699919799/functions/fprintf.html) for argument positions and dynamic width/precision. See [Python 3.11 format string syntax](https://docs.python.org/3.11/library/string.html#format-string-syntax) for doubled braces. The two **lexical profiles** below are not full implementations of either specification. Do not infer the dialect from punctuation.

Prepare a nonempty UTF-8 JSON array without BOM, at most 1 MiB. Each row has exactly four strings: unique nonblank `id`, `style`, `source`, `target`. Use at most 16,384 characters per string, no NUL or unpaired surrogate, no duplicate JSON members. This is an analysis worksheet, not an engine catalog. Pair the same message, context and plural branch before comparing.

- `named`: recognize only `{identifier}` with ASCII letters or underscore initially, then letters, digits or underscore. `{{` and `}}` are literal braces. Names are case-sensitive; reject unmatched braces, attributes, numbering, nested expressions and specifiers. Percent signs are ordinary text.
- `printf`: ignore `%%`. Recognize optional numbered `m$` positions (1–9999), simple flags `-+ #0`, decimal or `*` width, and decimal, empty or `*` precision after a dot. A numbered star is `*m$`. Reject mixed sequential and numbered consumers within a string, numbering gaps, `%n`, unknown conversions and incomplete tokens. Braces are ordinary text.
- Retain the exact conversion: `diouxX` with optional `hh`, `h`, `l`, `ll`, `j`, `z`, `t`; `aAeEfFgG` with optional `l` or `L`; `c` or `s` with optional `l`; or `p`. The scanner records lexical roles, not ABI types or the legality of every flag combination.

## Trace consumption

From this folder use Python 3.11+ (standard library only) with [offers.json](assets/offers.json).

```sh
python -I -B scripts/compare_format_slots.py assets/offers.json
```

This read-only check returns a single JSON report on stdout (exit 0), even when pairs differ. Invalid input or unsupported syntax fails the entire comparison with stderr only (exit 2).

1. Within each unnumbered printf conversion, consume dynamic width, then dynamic precision, then the value. Number from 1. Literal widths, fixed precision and `%%` consume nothing. For explicit positions use the stated argument numbers, not textual order.
2. Compare **multisets** of `slot:role:conversion` or exact names. Preserve token order on each side for inspection. Subtract target counts from source for `removed` and reverse for `added`. Repetition matters even if the set of names is unchanged.
3. Check `different: 2` out of three. `price` consumes `1:value:s`, `2:width:int`, `3:precision:int`, `4:value:f`. The numbered translation reads slots 2, 3, 4, 1, preserving all roles. In `count` the unnumbered translation swaps the conversions on slots 1 and 2. In `crate`, `{{box}}` is literal; one `n` disappears and `num` appears.

## Independent control and conclusion

Write the producer's declared argument list beside each string without rendering it. For `price`, a string, width integer, precision integer and floating value agree with the four consumers. For a control, run the same command on [hints.json](assets/hints.json). `meter` still names slots 1 and 2, but slot 1 changes from precision to a printed `d`; `gate` adds one `door`; reordering `x` and `y` in `sign` is neutral.

Return message ID, dialect, both ledgers, count differences and the independent argument declaration if supplied. A change warrants review, not an automatic edit: repetition can be grammatical and equivalent conversions can differ lexically. Equality does not validate display precision, runtime type safety, language quality or ICU branches. If the actual formatter is unknown, keep the result conditional.
