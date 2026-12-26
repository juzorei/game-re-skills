# Contributing

Thanks for helping. This file is both the contributor guide and the spec every skill in this repo follows.

## Skill layout

```text
skills/<name>/
├── SKILL.md            workflow, under ~300 lines
├── references/         optional detail the agent reads on demand
├── scripts/            optional standalone helpers
├── assets/             small synthetic example inputs
├── evals/
│   ├── queries.json    routing prompts and labels
│   └── example.json    optional task and answer key
└── tests/              test_<unique_name>.py collected by pytest
```

- `name` in frontmatter is kebab-case and matches the directory name.
- `description` says what the skill does and when to use it, including the phrasings a user would actually type ("my pointer broke after the update", "find GWorld", "dump il2cpp"). Keep it under 1024 characters.
- The body is written to the agent, in the imperative. Explain why a step matters when it isn't obvious.
- End with evidence someone can reproduce. For example, predict a field in a held-out export, explain a dependency cycle by manifest line, or check a signature with `sigtool`. Include at least one case where the agent should say it cannot tell. Use `sigtool` only for data it understands.
- If you ship a helper, keep it read-only and standalone (Python 3.11+, standard library). Show a command relative to the installed skill folder, give its expected result, and test the example and an invalid input. Use invented data, not game files or actual player logs.
- Keep each folder independently installable. Name related skills in backticks rather than linking to sibling folders. Link only to resources inside the skill or to public documentation. Do not bundle real user data, binaries from a game or proprietary assets.
- Include `evals/queries.json`: a list of `{ "query": "…", "should_trigger": true }` entries with at least two distinct target requests (one English and one Russian) and one plausible near miss marked `false`. Don't name the target in the query. See [Evaluating skills](#evaluating-skills) for how to run a comparison.
- Give tool versions and UI names only when you're confident they're current. Otherwise describe the concept and tell the agent to check the tool's README.

## Register a skill

Adding a folder is not enough. Include it exactly once in each of these places:

- `.claude-plugin/marketplace.json` → `game-re-skills` plugin's `skills`, as `"./skills/<name>"`.
- `.github/ISSUE_TEMPLATE/skill-correction.yml` → options for `id: skill`, as `<name>`.
- `README.md` and `README.ru.md` → first cell of a catalog row, as `[<name>](skills/<name>)`. Put examples and extra links outside the first column.

`python scripts/validate_skills.py` checks each list against the actual folders. Try two realistic requests for the new skill and one near miss that belongs to a neighboring skill; adjust the description if they are hard to distinguish.

## Evaluating skills

Run these checks from a checkout, not the catalog ZIP. The top-level `scripts/` directory contains development tools, separate from the helpers inside each skill.

### Files and standalone commands

`python scripts/validate_skills.py` checks registrations, required query files and the shape of any `evals/example.json`. It cannot tell whether a label is right. Review the languages and intent by hand; the tests check character sets and accidental use of the skill name.

For each Python helper, include a one-line `python -I scripts/<name>.py assets/...` example in `SKILL.md`. Add a distinguishing result to `EXAMPLES` in [test_installed_skills.py](scripts/test_installed_skills.py), keyed by the unique script stem. For example, `("first_observed_difference.tick", 42)` checks both a field and its value. The test copies just that skill, runs the first documented command without site packages and checks that the files are unchanged. Keep full output and error tests in the skill itself.

### Skill selection

1. Run `python -I scripts/evaluate_routing.py > prompts.json` in Bash. Keep the source revision and client/model version with your results. The script prints prompts, not labels, and never calls a model.
2. For a description-only check, show a fresh agent just the names, descriptions and one prompt at a time. For an automatic selection check, install the skills and record what the client actually loads without naming a skill. Report these experiments separately. Don't expose `evals/` or the answer key to the agent.
3. Copy tested rows to `decisions.json`, preserving `id` and `query`. Replace `choice: ""` with one catalog name or JSON `null` for an explicit abstention. Omit untested rows. Don't reduce an unobserved decision to `null`.
4. Run `python -I scripts/evaluate_routing.py decisions.json` at the same revision. `targets.correct` counts exact selections on target prompts. `near_misses.avoided` counts cases where the particular wrong skill was **not** selected, including abstentions. It does not certify the alternative. Report both denominators and `unscored` separately. Inspect `errors` before changing a description; keep fresh prompts for a follow-up test.

### Answer quality

For a worked evaluation, supply a nonblank `request`, a nonempty `inputs` object, and two nonempty lists of statements: `expected` for checkable results and `limits` for conclusions the evidence does not justify. See the [calibration task](skills/coordinate-system-calibration/evals/example.json). Run the same task in separate contexts with and without the instructions. Share only `request` and `inputs`, then compare calculations, citations and unsupported claims against the withheld key. A correct selection alone earns no credit for the answer.

## Scope

Every skill opens with the same short scope section (see [SCOPE.md](SCOPE.md)): single-player and offline games, modding, interoperability, education, and private servers you run yourself. The skills don't help bypass anti-cheat, hide from detection, or cheat in online multiplayer. Keep that section intact when you edit a skill.

## sigtool

`tools/sigtool` is a small offline CLI (Python 3.11+, standard library only) that skills use to verify their output. Its interface:

```text
sigtool scan <file> <pattern> [--section .text] [--all] [--rel N] [--read N:type] [--json]
sigtool suggest <file> <address> [--rva] [--min 8] [--max 64] [--wildcard N,N] [--no-auto]
sigtool check <signatures.toml> <file> [<file> ...] [--json]
sigtool xref <file> <address> [--rva] [--json]
sigtool chain --process game.exe --module game.exe --base 0x1234 --offsets 0x10,0x20 [--type f32]
sigtool pe <file>
sigtool demo [directory]
sigtool practice [directory]
```

- Patterns use IDA/Cheat Engine syntax: `48 8B 05 ?? ?? ?? ?? 48 85 C0`. `?` and `??` are full wildcards, `4?` and `?F` are nibble wildcards. Compact `488B05????????` and code-style `\x48\x8B\x05\x00 xxx?` (bytes plus `x?` mask) are accepted too.
- On a PE file, `scan` searches `.text` by default and reports both file offset and RVA. On a raw dump it searches the whole file and reports file offsets.
- `--rel N` treats the 4 bytes at match+N as a rel32 displacement and resolves the target RVA (next instruction = end of those 4 bytes; use `--rel N:K` when the instruction ends K bytes after the displacement, e.g. `cmp [rip+x], imm8`).
- `--read N:type` reads a little-endian value at match+N. Types: `i8 u8 i16 u16 i32 u32 i64 u64 f32 f64`.
- `suggest` builds the shortest unique pattern starting at the address. It wildcards rel32 operands of `E8`, `E9`, `0F 8x` and RIP-relative `ModRM` displacements automatically (heuristic, disable with `--no-auto`).
- `check` reads a TOML file of signatures and reports how many times each one matches in every build. Exit code 1 if any signature doesn't match exactly once. Format:

```toml
[GWorld]
pattern = "48 8B 1D ?? ?? ?? ?? 48 85 DB 74 ?? 41 B0 01"
rel = 3            # optional: resolve rel32 at match+3 ("2:1" when 1 more byte follows the displacement)

[HealthOffset]
pattern = "F3 0F 10 81 ?? ?? ?? ?? 0F 2F C1"
read = "4:u32"     # optional: read a field offset embedded in the instruction
```

- `chain` is Windows-only and read-only. It walks `[[module+base]+o1]+o2...` the way Cheat Engine does and prints every hop.

## Release tags

Use `skills-vX.Y.Z` for catalog-only releases. Match the marketplace version, run the checks below, then build the archive from the verified commit (replace `HEAD` if needed):

```bash
git archive --format=zip -o game-re-skills-X.Y.Z.zip HEAD skills .claude-plugin/marketplace.json LICENSE SCOPE.md
```

Attach that ZIP to the GitHub release. Its `skills/` directory is ready for manual installation. The standard GitHub source archives include the entire repository. Only release tags beginning with `v` trigger the `sigtool` wheel and automatic PyPI publication; keep those for CLI releases. The manual PyPI dispatch is independent.

## Before opening a PR

```bash
pip install pytest pyyaml ./tools/sigtool
python scripts/validate_skills.py
python -m pytest -q
sigtool --version
```
