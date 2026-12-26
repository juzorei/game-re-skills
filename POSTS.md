# game-re-skills 1.3.0 — announcement drafts

Drafts only. Before posting, check the version, examples and repository links against the release. These drafts don't assume a hosted catalog or a published ZIP.

## Show HN

**Show HN: An offline catalog of 110 agent skills for game modding**

https://github.com/juzorei/game-re-skills

I wanted a way to tell when an agent had picked the wrong tool for a perfectly reasonable question. “Which bytes changed?” is a good example. If you have two binary exports, compare positions. If you have two JSON saves, compare paths. If you have only one file, you might need a second export before either approach makes sense.

The English and Russian catalog lets you search by task and compare the inputs, results and limits of each skill. You can open `docs/index.html` locally. Search runs in the browser, and the byte comparison uses built-in sample data.

The repository includes 68 standalone Python helpers. You can run their examples without a game or a model. There are also separate checks for which skill an agent selects and whether its answer holds up against the evidence. I'd be interested in examples of two skills that are still hard to tell apart.

## Modding forum

**Four bytes changed. Why are only three candidates?**

I made a small example for `game-re-skills` using three invented exports: a baseline, one after an action and another with no action. The first comparison finds four changed positions. Offset 2 also changes when nothing happens, so that leaves three candidates. The two extra bytes at the end have no baseline to compare against.

You can toggle the control in the catalog or reproduce the result with Python 3.11+ from a checkout:

```bash
python -I -B skills/binary-change-map/scripts/binary_change_map.py skills/binary-change-map/assets/before.dat skills/binary-change-map/assets/after.dat --control skills/binary-change-map/assets/idle.dat
```

The map shows where bytes differ, not what a field means. What control would you try next? Please use invented examples rather than sharing game files, dumps or private logs.

https://github.com/juzorei/game-re-skills/tree/main/skills/binary-change-map

## Short community post

A mod won't load. Should you check the startup log, dependency order or competing files? The `game-re-skills` catalog walks through that decision and 15 other task paths in English and Russian. You can install just the skill you need. The examples focus on offline modding, interoperability and authorized local exports.

https://github.com/juzorei/game-re-skills
