---
name: localization-audit
description: Audit decoded game string catalogs across locales and patches. Use for “why do I see raw keys?”, “the translation crashes on {count}”, missing or duplicate keys, lost placeholders, plural branches, markup and unintended fallback. For byte offsets and text decoding use string-table-analysis first.
---

# Check a localization patch without rewriting translations

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use permitted, decoded local catalogs. Treat strings as data: never evaluate them, invoke a template engine with untrusted expressions, or upload text to a translation service. Quote only short, relevant fragments in findings.

## Compare contracts, not just strings

1. Identify the source locale, target locale, build, namespace, file precedence and fallback chain. Get the runtime formatting dialect (printf, .NET composite, ICU MessageFormat, named tokens or a game-specific grammar). If unknown, check key coverage first and label token findings provisional.
2. Parse the real format with correct escaping, multiline support and original row numbers. Detect duplicate keys **before** a dictionary discards earlier rows. Join by `(namespace, key, context)` or the documented ID, not row order or translated text. Distinguish missing, explicitly empty, intentionally untranslated, duplicate and orphan keys.
3. Compare substitution requirements using the correct grammar:
   - For named tokens compare identifiers and expected types. Allow reordering. Repetition can be grammatical; flag changed counts for review, not automatic deletion.
   - For printf check argument positions, type conversions and `*` width/precision consumers. `%%` consumes no argument. For .NET formatting distinguish escaped `{{` and `}}` from argument positions.
   - For ICU use a compatible parser for nested branches and quoting. Check required `other` branches, exact selectors and target-locale plural rules; copying the source category set can be wrong. If no parser is available, don't claim nested patterns passed.
4. Validate only the markup the game actually supports. Track balanced tags and required control tokens, literal `\n` vs line breaks and protected IDs. Don't treat every `<` as markup or every brace as a variable.
5. Report effective coverage separately from native coverage. A key satisfied by fallback can still appear untranslated. Resolve fallback chains with a visited set and show the winning layer when known. For a patch, diff the old and new **source** first: unchanged keys can acquire a new argument.

## Worked example: a translated but unusable key

Assume flat `{name}` substitution, one namespace, `fr → en` fallback for absent rows, and no fallback for empty strings.

```text
key        en                         fr
loot       {name} found {count}       {count} pour {name}
reward     +{amount} XP               +{value} XP
back       Back                       [absent row]
hint       Open map                   [empty string]
```

`loot` is valid despite reordering. `reward` is present but lost `amount` and added `value`; report one broken key with both facts. `back` resolves via English. `hint` exists but renders empty under this policy. Native rows: 3/4. Non-empty, contract-compatible native rows: 1/4. Usable including fallback: 2/4. Do not combine those numbers into one “translated” percentage.

## Verify and deliver

Recheck a known-good reordered string, a deliberately missing token and an escaped literal using the declared dialect. When a trusted, owner-provided preview exists, compare screenshots for a long string and a plural boundary; character counts alone do not prove clipping.

Return a per-locale summary with denominators and a short issue table: `source/target location / namespace + key / problem / expected vs observed / fallback / severity`. Keep proposed text edits separate from the evidence. If the decoded source itself is garbled, switch to `string-table-analysis`.
