---
name: csv-dialect-check
description: "Check which CSV delimiter fits a local export with doubled quotes, multiline records or ragged rows. Compare comma, semicolon, tab and pipe across the whole file, or test one declared dialect. Report ties instead of guessing. Not for column joins or type inference."
---

# Test CSV delimiters against complete logical records

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use permitted local text exports only. Never open them in a spreadsheet, evaluate formulas, fetch URLs or follow filenames stored in cells. Keep the original bytes. Ask for producer version, expected header, encoding, delimiter, quoting and newline convention before explaining an import failure.

## Choose what to test

Use [RFC 4180 §2 (October 2005)](https://www.rfc-editor.org/rfc/rfc4180#section-2) for comma separation, quoting, escaped double quotes and embedded record breaks. It describes an optional header and CRLF. The following **diagnostic profile** is deliberately narrower in structure and broader in separators; it is not an RFC compliance test or a universal dialect detector.

- Read up to 4 MiB as UTF-8 with optional leading BOM. Accept LF and CRLF, with an optional final terminator; reject bare CR and NUL. Normalize CRLF for counting, not for a byte-offset claim.
- Test comma, semicolon, horizontal tab and vertical bar independently. A double quote can open only at field start. Inside quotes a doubled quote means one literal quote; a newline belongs to that field. After the closing quote require a separator, record end or EOF. Backslashes do not escape quotes. Do not trim spaces or ignore comments and blank records.
- Require a header with 2–4096 distinct, nonblank labels compared exactly, at least one data record and the same width throughout. An empty field, including after a trailing delimiter, counts as a cell. A single-column interpretation does not qualify. A headerless file may look rectangular: check provenance first.

## Work from a reproducible export

From the skill folder with Python 3.11+ and only the standard library, read [shop.csv](assets/shop.csv).

```sh
python -I -B scripts/probe_csv_dialects.py assets/shop.csv
```

Success returns one JSON report on stdout (exit 0). Invalid bytes, bad arguments or no viable dialect return stderr only (exit 2). The command writes no files. Append one of `comma`, `semicolon`, `tab` or `pipe` to check just that hypothesis. A forced match is conditional on the supplied choice.

1. Check `utf8_bom: true`, `selected: "semicolon"` and the ordered `id`, `caption`, `price` header. The other three candidates fail on a single-column header.
2. Count **four** logical records including the header, each three cells wide. Record 3 spans physical lines 3–4; quoted `""go""` stays in the caption. Commas in `2,50` and `3,00` are ordinary text under this delimiter. The last record contributes one empty price. Do not convert values or run `=note`.
3. For a rejected candidate, report the first failed constraint, not a hypothetical repaired table. For a ragged record use its one-based logical index and starting physical line. A quote error refers to the physical line or the start of the unclosed record.

## Cross-check an ambiguous file

Manually count only unquoted semicolons in the second shop record: two, despite the semicolon inside the caption. Independently compare the resulting header and three data rows to the owner's export manifest, not just another delimiter guesser.

```sh
python -I -B scripts/probe_csv_dialects.py assets/fork.csv
```

In [fork.csv](assets/fork.csv), both comma and semicolon give three two-cell records. Expect `selected: null`, **not** an error. Comma yields `id` and `name;price`; semicolon yields `id,name` and `price`. If the external schema requires three columns, neither match satisfies it.

Return candidates, rejections, widths, logical counts including the header, multiline spans and empty-cell counts. A unique match is only unique among tested dialects. Without an independent schema or producer setting, do not decide a tie, assign numeric types or claim the export is undamaged.
