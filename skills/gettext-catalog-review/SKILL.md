---
name: gettext-catalog-review
description: "Review a local GNU gettext PO file for duplicate context and msgid pairs, fuzzy or obsolete blocks, multiline translations and missing, empty or extra plural indexes. Use for a catalog readiness count without compiling it. Not for MO binaries or formatting arguments."
---

# Count structurally complete GNU gettext PO entries

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only a permitted local text catalog. Never run gettext tools on it, evaluate its `Plural-Forms` expression, open source references, follow URLs or execute comments. Ask for the producer version, locale, domain and encoding. Review each domain separately. Use `localization-placeholders` for a paired substitution check, not as a PO parser.

## Distinguish PO semantics from this reader

Consult the [GNU gettext manual, PO Files](https://www.gnu.org/software/gettext/manual/html_node/PO-Files.html) and [Plural forms](https://www.gnu.org/software/gettext/manual/html_node/Plural-forms.html) (GNU gettext 0.22 series as the reference baseline). Use the real `msgctxt`, `msgid`, `msgid_plural`, `msgstr` and `msgstr[n]` directives. The **review profile** is not a compiler or a complete PO grammar.

- Read up to 4 MiB of UTF-8 without BOM or NUL, LF or CRLF. Require blank lines between entries. Place comments and flags directly above their directives; use `#, fuzzy` for a fuzzy entry. Treat `#|` as previous text, not current identity. Count each comment-only block containing `#~` as one obsolete block; do not parse its translations. Reject mixed obsolete and active blocks.
- Require the first active block to be non-fuzzy with no context, `msgid ""` and a singular header translation. Require unique colon-separated header fields, `Content-Type: text/plain; charset=UTF-8` and `Plural-Forms: nplurals=N; plural=EXPRESSION;` with N from 1 to 16. Read N only. Do not validate, interpret or execute the expression. These header requirements also apply to singular-only samples here.
- Read optional `msgctxt`, nonempty `msgid`, then either `msgstr` or a nonempty `msgid_plural` followed by one or more indexed translations. Allow indexes 0–9999 without leading zeroes. Reject repeated fields or indexes and mixed singular/indexed syntax. Join quoted continuations **without** adding a newline. Support escaped double quote, backslash and `\a \b \f \n \r \t \v`; reject other escapes. Ask for an owner's compatible text export when outside this subset.

## Reproduce the count

From this folder, use Python 3.11+ and the standard library with [menu.po](assets/menu.po).

```sh
python -I -B scripts/inspect_po_entries.py assets/menu.po
```

The helper only reads the named file. A completed review produces one JSON report on stdout (exit 0), including any findings. Malformed or unsupported input yields only stderr (exit 2), not a partial count.

1. Exclude the header and obsolete blocks. Group active entries by **(context, msgid)** using decoded strings. Absent context is JSON `null`, distinct from `""`. Keep every row of a duplicate and list all one-based `msgid` lines; do not choose a winner.
2. For singular entries use review slot 0. For plurals compare the actual index set with `0..N−1`. Distinguish an absent index (`missing`), a supplied zero-length translation (`empty`) and an out-of-range index (`extra`). Whitespace is not empty. Report fuzzy independently.
3. Count `ready` only for unique, non-fuzzy entries with all expected forms, no extra indexes and no empty forms. This conservative definition belongs to the review, not to GNU gettext.

Expect N=2, four active entries, one obsolete block, no duplicates and **two ready**. `Open` at line 8 is a button; the state at line 13 is fuzzy, not a duplicate. `coin` at 16 supplies index 1 but leaves it empty. `Quit` at 21 has a translated continuation even though the first `msgstr` fragment is empty.

## Independent check and limits

Count the four active non-header `msgid` directives by hand, then join the two continuation fragments for `Quit` to get `Quitter "ici"`. For a second control use [fork.po](assets/fork.po). Context-free `Save` collides at lines 6 and 13; explicit empty context at line 10 stays distinct. `gem` has indexes 0 and 2, so 1 is missing and 2 is extra. Only line 10 is ready.

Return domain and locale if known, counts with denominators, duplicate lines, fuzzy states and per-index findings. Compare N against an independent locale specification supplied by the owner. Without that control, N describes the header, not language correctness. No result proves the plural rule, compilation success, runtime selection or translation quality.
