---
name: godot-signal-connections
description: "Check Godot 4 .tscn signal connections offline against the scene tree and an exported API list. Find stale sender or receiver paths, unlisted signals or methods and repeated wiring after a rename. Not a resource UID check or a runtime emission trace."
---

# Audit persisted Godot scene signal wiring

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Inspect only authorized offline exports from the user's own project. Do not execute scripts, instantiate scenes or launch Godot. A missing external script resource is a separate `godot-scene-references` question.

## Establish the scene and API snapshot

Use the Godot 4.3 [TSCN file format](https://docs.godotengine.org/en/4.3/contributing/development/file_formats/tscn.html), [Object signal API](https://docs.godotengine.org/en/4.3/classes/class_object.html) and [4.3-stable scene serialization source](https://github.com/godotengine/godot/blob/4.3-stable/scene/resources/packed_scene.cpp). Record scene revision, engine version and whether the API list includes inherited and script-defined members. Do not substitute a different instance's methods.

- [Panel](assets/panel.tscn) is an invented **TSCN format 3 subset**. Use one `gd_scene` header (optional `uid`, `load_steps`), one typed root, parent-before-child typed nodes, then single-line `[connection]` entries. A root is `.`, **not** its name. A direct child of `.` is `Play`; a child under `Bar` is `Bar/Play`. Compare exact case and whole paths.
- Use identifier segments made from ASCII letters, digits and underscores, not beginning with a digit. Node sections accept `name`, `type` and, except at root, `parent`. Simple scalar node properties, blank lines and whole-line semicolon comments may remain. Connection fields are quoted `signal`, `from`, `to`, `method` plus optional unsigned decimal `flags`. Use unescaped strings and no spaces around attribute equals signs.
- For resources, bindings, unbinds, inherited scenes, instance sections or multiline values, require a verified projection retaining the complete node tree and relevant plain connections. Report any omissions and original line mapping. Never silently discard unsupported connection semantics. Absent node claims require a complete tree.
- [api.json](assets/api.json) is a **synthetic companion index** keyed by root-relative path with unique `signals` and `methods` arrays of names. An absent path means unknown coverage, not an empty API. Treat listed members as evidence, not proof of compatible arguments.

## Check the three wires

From this skill folder, use Python 3.11+ (standard library only).

```sh
python -I -B scripts/inspect_scene_signals.py assets/api.json assets/panel.tscn
```

The helper only reads the named UTF-8 inputs. Success writes one JSON report to stdout (exit 0); malformed or unsupported input writes a diagnostic to stderr only (exit 2).

Resolve `from` and `to` independently. Check `signal` only against the sender and `method` only against the receiver. If the node is missing, stop that side's lookup. Absent API evidence yields `sender_api_unknown` or `receiver_api_unknown`; a missing name in a supplied list yields `signal_not_listed` or `method_not_listed`.

- Line 10: `Play.pressed → .::_play` has no reported issue. Use it as a control for the root path.
- Line 11: `Clock.timeout` is listed but `_tick` is not listed on `.`. Expect **`method_not_listed`**. Preserve `flags=3` as reported; absent flags are `null`, not an inferred default.
- Line 12: `OldPlay` is not a declared node. Report **`sender_missing`** even though the receiver has `_play`.

## Independent control and handoff

Compare the suspect wire against a separate saved editor connections list and the receiver's exported method declarations. On a copy, replace only `OldPlay` with `Play`: line 12 should now point back to line 10 via `duplicate_of`, and line 11 must remain unchanged. The duplicate key is the four endpoint fields regardless of flags; review flags separately.

Return scene and line, both paths and member names, issues, earlier identical endpoint line and missing API coverage. A repeated declaration does not prove multiple calls. No conclusion follows about signal emission, runtime `connect()` calls, callable arity, delivery order or whether an unlisted method truly does not exist.
