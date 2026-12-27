# Contributing

Start with a question someone can reproduce using invented data. For a correction, give the exact skills release or commit, the step that failed and the smallest synthetic example that shows the difference between the expected and actual result. Use the [skill correction form](.github/ISSUE_TEMPLATE/skill-correction.yml) for a workflow or helper and the [catalog form](.github/ISSUE_TEMPLATE/catalog.yml) for search, cards, task paths or installation. Never share game files, dumps, private logs, personal data or secrets.

## Skill layout

```text
skills/<name>/
├── SKILL.md            instructions and a worked example, at most 300 lines
├── references/         optional detail the agent reads on demand
├── scripts/            optional standalone helpers
├── assets/             small synthetic inputs for the examples
├── evals/
│   ├── queries.json    20 labeled routing prompts
│   ├── example.json    practical task and answer key
│   └── second.json     a distinct task and its own key
└── tests/              test_<unique_name>.py for each helper
```

- In YAML frontmatter, set `name` to the directory name (lowercase kebab-case, at most 64 characters). In `description` (at most 1,024 characters), say when to use the skill and when a neighboring skill fits better. Use real phrasing such as “which bytes changed?” rather than a list of keywords.
- Copy the visible `## Scope` section verbatim from an existing skill. Write the workflow as instructions to the agent. Describe the required inputs, units and assumptions. Show how to reproduce the result, check it against a control and recognize when the evidence is insufficient.
- Keep the folder independently installable. Link to files inside it or to public documentation; name related skills in backticks. Do not depend on a sibling skill or a repository tool. Use only synthetic fixtures you can redistribute.
- For a calculation, provide a read-only helper using Python 3.11+ and the standard library. Include a one-line `python -I scripts/<name>.py assets/...` command relative to the installed folder and the expected JSON fields. Test the example, a control or boundary case and invalid input.
- Give every helper a unique script stem and register it in `EXAMPLES` in [test_installed_skills.py](scripts/test_installed_skills.py). For example, `("first_observed_difference.tick", 42)` checks a distinguishing value. The test copies just that skill, runs the first documented command without site packages and checks that no files changed.

## Register a skill

Keep the folder and its registrations together. Use the same name exactly once in each source:

- `.claude-plugin/marketplace.json`: add `"./skills/<name>"` to the `game-re-skills` plugin's `skills` list.
- `.github/ISSUE_TEMPLATE/skill-correction.yml`: add `<name>` under `attributes.options` for the dropdown with `id: skill`.
- `README.md`: under the appropriate `###` category, start a visible table row with `| [<name>](skills/<name>) |` and give a short English description in the next cell. This is the only project README.
- `catalog/locales/ru.json`: add the Russian description under `descriptions` by skill name. Register new categories under `categories` using the English heading as the key.
- `catalog/details.json`: key the card by `<name>`. Each of `input`, `result` and `limit` needs nonblank `en` and `ru` strings. Name the evidence to bring, the concrete output to expect and one conclusion it cannot support. The builder selects a short positive training prompt in each language from `evals/queries.json` and detects Python helpers automatically. Keep both languages represented in the positive `train` split. Validation prompts must not appear in the cards.

Edit `catalog/packs.json` only when a skill belongs in a task path. A pack has a unique kebab-case `id`, a bilingual `title` and an ordered, nonempty `steps` list. Each step names an existing skill in `name` and explains **when to take that step** in `why`. Both `title` and `why` use `en` and `ru`. Don't repeat a skill within a pack. For example, check load order before investigating a file conflict if a mod won't load.

For the other display languages (`es`, `pt-BR`, `de`, `fr`, `zh-CN`, `ja`), update `catalog/locales/<locale>.json`. Translate the five card fields under `skills` by ID, using the selected public English training example for `query`. Keep identifiers, code literals and placeholders intact. Translate new category headings and any changed pack titles or step explanations by ID. Interface labels are in `ui` for these languages and `catalog/locales/messages.json` for English and Russian. Use `{n}` in count and offset messages.

The separate `workspace.json`, `workbench.json` and `toolkit.json` dictionaries in `catalog/locales/` each cover all eight languages. Build with `python -I scripts/build_catalog.py docs` from the checkout root. Commit the generated `docs/index.html` and any changes to `docs/catalog.json`; don't edit them by hand. The HTML includes all eight languages. The JSON manifest retains its English/Russian schema and original training prompts. Check navigation, examples, limitations and the installation command offline.

## Catalog benchmarks

Run from a checkout with Python 3.11+, PyYAML and Node.js 22+ (Bash examples). No browser, model, network calls or user files are needed.

```bash
node --test scripts/test_catalog_*.js
python -I scripts/measure_catalog.py --check
```

**Search.** [The public cases](scripts/search_cases.json) are regression examples, not held-out validation data or visitor logs. Many cover the same few tasks phrased in different languages. [The runner](scripts/benchmark_search.js) passes each query without filters to the original matcher from [6e75bd6](https://github.com/juzorei/game-re-skills/blob/6e75bd6/catalog/app.js) and to the [current browser code](catalog/search.js), using the same current cards in both runs. Each example has one expected skill. Top-1 counts first-place matches, top-3 includes first place, and empty counts searches returning no cards. All three use the full sample as denominator. These figures do not predict performance on new tasks or measure an agent's answers.

**Workbench.** [The parity check](scripts/benchmark_analyzers.py) runs the Python CLIs and the [browser analyzers](catalog/analyzers.js) on the bundled examples: the coin with and without a control, two frame captures with a 16 ms budget, and the `offers` and `hints` translation files. It compares complete parsed JSON reports, including array order. A mismatch fails the run. Agreement on these examples does not establish support for every CLI option or input.

To inspect a change, run `python -I scripts/measure_catalog.py` without `--check`. Review any regressions and changes to the sample separately. For an intentional update, replace [the snapshot](catalog/benchmarks.json) with the printed JSON, rebuild `docs` and rerun the checks. Only the aggregate counts go into the page. Keep validation prompts and answer keys out of it.

## Evaluating skills

Run the commands below from a checkout, not the skills ZIP. The top-level `scripts/` tools prepare JSON and score recorded results; they never invoke a model. Use UTF-8 for the files (the redirection examples use Bash). Record the revision, client and model versions, settings and trial count. Don't give the agent access to `evals/`, answer keys or prior runs.

### Write the cases first

For each skill, supply **20 distinct prompts: 12 positives and 8 negatives** in `evals/queries.json`. Include English and Russian in both groups. Use a JSON array of objects with a nonblank `query` and a boolean `should_trigger`. Don't put the target skill name in the prompt. Each query must be unique across the entire catalog, ignoring case and differences in whitespace.

- On a positive, optionally list other defensible choices in `alternatives`: a nonempty list of distinct existing skill names, excluding the target.
- On a negative, use a plausible neighboring task. If the correct response is specifically to ask for missing information or to select nothing, add `"expected": "clarify"` or `"expected": "abstain"`, respectively. Without `expected`, the case tests only whether this skill was avoided.

Write two practical tasks, `evals/example.json` and `evals/second.json`. Change the request or inputs for the second task; a different answer key alone doesn't count. Try a missing control or a boundary condition. Each file has exactly four fields: a nonblank `request`, a nonempty `inputs` object, and two nonempty lists of statements, `expected` for checkable results and `limits` for conclusions the evidence cannot justify. See the [first task](skills/binary-change-map/evals/example.json) and [follow-up](skills/binary-change-map/evals/second.json).

Run `python scripts/validate_skills.py` first to check registrations and fixture structure. Then run `python -m pytest -q scripts/test_shipped_evals.py scripts/test_installed_skills.py` to check prompt counts, language coverage, uniqueness, both tasks and standalone examples. Review the wording and labels by hand before measuring selection; a character-set check can't tell whether a request is natural or correctly labeled.

### Skill selection

1. Export two views of the catalog and the training prompts. Test names alone, names with descriptions, and automatic selection by an installed client **separately**. Give a fresh context one query at a time and only the intended view. For automatic selection, give just the query and record what the client actually loads.

   ```bash
   python -I scripts/evaluate_routing.py --catalog names > names.json
   python -I scripts/evaluate_routing.py --catalog descriptions > descriptions.json
   python -I scripts/evaluate_routing.py --split train > train.json
   ```

2. Copy only observed rows into a decisions array per experiment. Keep `id`, `query` and `run` (when present) unchanged. Replace the empty `choice` with a catalog name, `"clarify"` for a question or JSON `null` for an explicit abstention. Omit untested rows; neither `null` nor an empty string means “not observed”. Score with the same revision, split and run count used to export the prompts.

   ```bash
   python -I scripts/evaluate_routing.py --split train train-decisions.json
   ```

3. Refine descriptions on the training split only. Freeze the revision before exporting the held-out validation split. The split is deterministic and separates positives and negatives per skill. `--runs` accepts 1–20; repeated rows need independent observations, not copies of one decision. Without flags, the tool uses `--split all --runs 1`.

   ```bash
   python -I scripts/evaluate_routing.py --split validation --runs 3 > validation.json
   # Record fresh choices in validation-decisions.json.
   python -I scripts/evaluate_routing.py --split validation --runs 3 validation-decisions.json
   ```

Report the numerators and denominators for exact `targets`, `accepted` (including allowed alternatives), `clarifications` and `abstentions`. `near_misses.avoided` means only that the particular wrong skill was not selected; it doesn't validate the alternative. Inspect `errors`, per-run results and `unscored` separately.

### Answer quality

```bash
python -I scripts/evaluate_routing.py --tasks > tasks.json
python -I scripts/evaluate_routing.py --rubric > rubric.json
```

Keep the rubric with the reviewer. Give the agent only `request` and `inputs`. Compare answers with and without the instructions in fresh contexts. For each condition, create a separate JSON array of marks. Each row must contain only the task `id`, `expected` and `limits`. For each list, enter one boolean per rubric statement in order: `true` if the result was demonstrated or the limit respected. Omit unreviewed tasks.

```bash
python -I scripts/evaluate_routing.py --review marks.json
```

A task passes only if every mark is true. Report `passed`, `reviewed`, `unscored` and both criterion totals separately from selection scores. Don't combine answer modes with routing flags.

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

## Before opening a PR

Use a Python 3.11+ virtual environment in the checkout. For a fix, first reproduce the problem with a synthetic regression test. Run the affected tests, then check the full tree from the repository root:

```bash
python -m pip install pytest pyyaml ./tools/sigtool
python scripts/validate_skills.py
python scripts/build_catalog.py docs
python -m pytest -q
sigtool --version
git diff --check
git status --short
```

Review the generated changes as well as the source. On a clean checkout of the proposed revision, rebuilding the site should leave `git diff --exit-code -- docs` empty. Check both generated files are tracked. In the PR, give the commands, expected results and any checks you couldn't run.

## Release tags

Use `skills-vX.Y.Z` for catalog-only releases. Match `metadata.version` in `.claude-plugin/marketplace.json`. Only release tags beginning with `v` trigger the `sigtool` wheel and automatic PyPI publication; keep those for CLI releases. The manual PyPI dispatch is independent.

Build from a clean checkout of the verified **HEAD** with Git available. Replace `DEST` with a fresh output directory outside the checkout:

```bash
python scripts/build_bundle.py DEST
```

The builder reads the committed tree, **not** staged, unstaged or untracked changes. It verifies the revision, files and marketplace entries, then writes `game-re-skills-X.Y.Z.zip` and a separate `SHA256SUMS` next to it. It won't overwrite either file. The ZIP contains `skills/`, `.claude-plugin/marketplace.json`, `LICENSE`, `SCOPE.md` and `INSTALL`, not the site or top-level development tools.

From the output directory, run `sha256sum -c SHA256SUMS` or compare the SHA-256 as described in [INSTALL](INSTALL). Extract into an empty directory and try the documented example from a standalone copy of one skill. Keep the ZIP and checksum together as release assets; the automatic source archives have different contents.
