---
name: ini-precedence-analysis
description: "Trace which INI assignment wins across explicitly ordered local configuration files. Use for duplicate keys, repeated sections, case variants, empty overrides or values that appear unchanged. Preserve line evidence under a literal last-wins profile, not mod dependency order."
---

# Reconstruct an INI override chain from supplied files

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use authorized, sanitized local files only: the report includes literal values. Never read another file named by a value or directive, expand environment variables, evaluate interpolation, run scripts, launch the game or change configurations. Whole-file conflicts and mod dependency ordering are separate questions.

## Pin the resolver before claiming a winner

Ask for the loader name/version, enabled layers in read order, and policies for sections, case, duplicates, defaults, blank assignments and comments. Record which settings are only assumed. Do not sort by filename or modification date. If precedence is unknown, compare explicit candidate orders and label them hypotheses.

There is no single INI standard. [Python 3.11 ConfigParser](https://docs.python.org/3.11/library/configparser.html#configparser-objects) documents later-file priority, lowercased option names and strict duplicate checks within one source by default. It is a comparison point, **not** this parser or evidence of the game's behavior. This skill's literal profile deliberately keeps duplicates, treats `DEFAULT` as an ordinary section and has no interpolation or inheritance.

- Supply 1–32 paths explicitly in low-to-high priority order, up to 1 MiB per file and 50,000 assignments overall. Read UTF-8 with optional BOM, LF or CRLF, no NUL or bare CR. Require at least one assignment per file and start each file outside any section.
- Skip blank lines and whole-line `;` or `#` comments after trimming ASCII spaces and tabs. Accept `[section]` with a nonempty printable, case-sensitive label up to 128 characters, no brackets, trimming edge spaces and tabs. Repeated sections resume the same identity.
- Require `key=value` within a section. Keys contain ASCII letters, digits, `_`, `.` or `-` and are compared lowercase. Trim spaces and tabs around the key and value. Split only at the first equals sign. Preserve quotes, further equals signs, inline comment markers and substitution text. No colon separator, valueless key, continuation, special array operators or include directives.
- Last assignment wins **both within and across files**, even when its trimmed value is empty. An omitted key contributes nothing. Keep earlier values and spellings instead of flattening the files into a dictionary first.

## Trace one setting

From this skill folder use Python 3.11+ (standard library only) on [base.ini](assets/base.ini), [profile.ini](assets/profile.ini) and [session.ini](assets/session.ini).

```sh
python -I -B scripts/trace_ini_overrides.py assets/base.ini assets/profile.ini assets/session.ini
```

The command reads only the listed files. Success returns one JSON report on stdout (exit 0); an invalid layer fails the run with stderr only (exit 2). `layer` identifies the one-based command-line position, `line` the one-based physical line. `keys` follows first appearance, not winning priority.

Check ten assignments across five distinct keys. For `[Video] scale`, reconstruct this history before inspecting `winner`:

| Layer and line | Spelling | Literal value |
|---|---|---|
| 1:3 | Scale | `1` |
| 2:2 | scale | `2` |
| 2:3 | SCALE | `3` |
| 3:2 | Scale | empty string |

Expect three adjacent value changes. `[Video] mode` is assigned `window` twice but has zero changes. `[video] scale` is a separate `9`; `[Audio] rate` ends as `44100 ; preset`, not a parsed integer. The `include` value is just text.

## Independent control and limits

Scan backward from the last layer to the first occurrence of each normalized identity; verify the winner without relying on the forward history. Now hold out the session file and reverse the other two:

```sh
python -I -B scripts/trace_ini_overrides.py assets/profile.ini assets/base.ini
```

Predict seven assignments, `[Video] scale` moving through `2`, `3`, `1` and ending at layer 2 line 3. If order is the only variable, `mode` still ends at `window`. Compare with an independent, already exported effective-settings snapshot from the same build if available.

Return the ordered filenames, resolver assumptions, normalized identity, complete source chain, actual change count and conditional winner. Without matching loader evidence, do not claim runtime settings, type coercion, command-line precedence or that an empty string resets a default.
