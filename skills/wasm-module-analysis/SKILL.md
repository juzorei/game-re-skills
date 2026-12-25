---
name: wasm-module-analysis
description: Compare core WebAssembly function imports, exports and type signatures from text tables of your own modules. Use for "did step change its parameters?", "which host imports changed?", "why does export func 4 refer to type 2?" or "is this just Wasm index renumbering?" Not for executing a module, inspecting instructions, Component Model bindings or runtime profiling.
---

# Resolve WebAssembly function interfaces from tables

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only the user's own sanitized compiler/linker listings, normalized JSON or the synthetic fixtures below. Do not load, instantiate, execute or modify a module, access a live process, probe for vulnerabilities or bypass protections. Request text tables instead of a `.wasm` file.

## 1. Establish which boundary matters

Identify the producing build, target, feature set, host and intended consumer. Ask for the **Type**, **Import**, **Function** and **Export** tables from each same-build listing. Ask separately for the host's expected signatures or generated bindings, kept aside as an independent check. An import is a demand on the host; an export is an offer to a consumer. Do not infer compatibility from matching names alone.

Use the [WebAssembly Core specification on modules and index spaces](https://www.w3.org/TR/wasm-core-2/#modules) and [binary module sections](https://www.w3.org/TR/wasm-core-2/#binary-modules) to interpret the columns. A type index, a function index and an offset into code are not interchangeable. Debug names and table element slots do not select function exports.

## 2. Normalize the function projection

Ask for one UTF-8 JSON object per build, with exactly four arrays as in [before](assets/before.json) and [after](assets/after.json). This is a manual interchange format, not a Wasm binary, WAT syntax or a universal tool output. Preserve source row order and make indices decimal JSON integers starting at zero. Convert hex labels explicitly; do not guess a base.

| Array | Required rows | Interpretation |
| --- | --- | --- |
| `types` | `{"params":["f32","i32"],"results":["i32"]}` | One per type index, including duplicate and unused signatures. Keep both vectors ordered. |
| `imports` | `{"module":"clock","name":"now","type":2}` | **Function imports only**, in declaration order; retain repetitions. `type` indexes `types`. |
| `functions` | `[1,0]` as the entire array | One type index per **locally defined** function in Function-section order, even if private. Do not repeat imported functions. |
| `exports` | `{"name":"step","func":2}` | Named **function** exports only. `func` indexes imported functions followed by local definitions. |

Accept `i32`, `i64`, `f32`, `f64`, `v128`, `funcref`, `externref`, empty vectors and multiple results. Preserve Unicode names (including empty names) without case folding. Distinct exports may alias a function; export names must be unique. An import's module and field are separate strings, not a concatenated key.

Exclude non-function imports and exports from this projection, including tables, globals and memories; they do not occupy function indices. Report those omissions. If type rows include GC types, recursive groups, typed references or other unsupported forms, **stop**: deleting rows would shift indices. Ask for compatible tables instead. If a listing already combines imports and locals, confirm the imported prefix before separating it. Do not infer a missing private function from the export list.

## 3. Compare locally

Run [wasm_module_analysis.py](scripts/wasm_module_analysis.py) from the installed skill folder with Python 3.11+ and the standard library. Use absolute paths when running from another trusted directory. The script reads both JSON exports into memory; it does not process executables.

```bash
python -I -B scripts/wasm_module_analysis.py assets/before.json assets/after.json
```

Exit `0` returns a complete JSON report even for unchanged interfaces. Exit `2` writes a diagnostic to stderr without partial results. Reject inconsistent input; never substitute zero for an unknown index. To inspect a single listing, pass the same path twice and use `resolved` for exported functions; the change lists should be empty.

- `resolved.before` and `resolved.after` map each export to its original `func`, `type` and ordered `signature` (`(parameters)->(results)`). A re-export can point into the imported prefix.
- `imports` lists differences by `(module, name)`. Compare sorted **multisets** of signatures, preserving repeated obligations. An empty side indicates absence. Reordering alone is not a named contract change; a position-based host API still needs its own order check.
- `exports` lists changed signatures by exact export name. An absent `before` means addition; an absent `after` means removal. Pure renumbering does not count. Changing which implementation or imported function is exposed under an unchanged signature cannot be diagnosed from signatures alone.

## 4. Verify the example without trusting the diff

For “Can my old host still call `step`?”, reconstruct one row by hand. Let `k` be the number of function imports. For `func < k`, take `imports[func].type`; otherwise take `functions[func - k]`. Read that row in `types`.

- Before: `k = 2`, `step → func 2 → functions[0] = 1 → (f32,i32)->(i32)`.
- After: `k = 3`, `step → func 4 → functions[1] = 2 → (i32,f32)->(i32)`. An old binding expecting the first parameter to be `f32` no longer matches. Neither parameter count nor result count changed.
- Negative control: `stamp` points to imported `clock.now` at `func 1` then `func 0`. Types `2` and `0` both mean `()->(i64)`. `stamp` must not appear in export changes.
- Also expect `reset` removed and `clear` added, not a proven rename. The host now needs `log.mark (i32)->()` and `ui.notify (i64)->()` instead of `ui.notify (i32)->()`.

Return build labels, command, resolved index chains, changed host obligations and affected consumer names. Check the changed row against an independently generated host declaration. If the host declaration is missing, report the interface change but not an actual link failure. This comparison does not validate bodies, feature support, memory limits, start behavior, signedness conventions or pointer ownership. Identical results are not proof of full ABI or behavioral compatibility.
