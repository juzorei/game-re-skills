# game-re-skills

[![CI](https://github.com/juzorei/game-re-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/juzorei/game-re-skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/github/license/juzorei/game-re-skills)](LICENSE)
[![Release](https://img.shields.io/github/v/release/juzorei/game-re-skills)](https://github.com/juzorei/game-re-skills/releases)

**[Open the catalog](https://juzorei.github.io/game-re-skills/)** · [Workbench](https://juzorei.github.io/game-re-skills/#view=workbench) · [My toolkit](https://juzorei.github.io/game-re-skills/#view=toolkit) · [Benchmarks](https://juzorei.github.io/game-re-skills/#view=benchmarks) · [Install](#install)

Compare saves, investigate uneven frame times or check translations. Choose from **110 agent skills**, **68 standalone Python tools** and **16 task paths** for offline game data, file formats, software compatibility and measurements.

### Try one coin, no game required

[Open the save comparison](https://juzorei.github.io/game-re-skills/#view=workbench&tool=saves). The example runs in your browser without an agent or Python. `/player/coins` goes from **7 to 8** and stays at 7 in the control. `/elapsed` changes in both runs, so the pickup alone cannot explain it.

[![Workbench compares two saves and a no-action control, separating the coin pickup from elapsed time](catalog/workbench-preview.png)](https://juzorei.github.io/game-re-skills/#view=workbench&tool=saves)

To reproduce the same report with [savegame-diff](skills/savegame-diff), run this from a checkout or the extracted [skills ZIP](https://github.com/juzorei/game-re-skills/releases/latest) with Python 3.11+. Omit `--control` and its file to compare just two saves:

```bash
python -I skills/savegame-diff/scripts/savegame_diff.py skills/savegame-diff/assets/before.json skills/savegame-diff/assets/after.json --control skills/savegame-diff/assets/idle.json
```

To install only this skill, use `npx skills add juzorei/game-re-skills --skill savegame-diff`. For Claude Code, Codex, Cursor, ZCode and other compatible agents, see [installation methods](#install) and [scope](#scope).

### Use it offline

[Download the standalone HTML](https://github.com/juzorei/game-re-skills/raw/refs/heads/main/docs/index.html) and open it in a modern browser. No server is required. The catalog starts in English and also supports Russian, Spanish, Brazilian Portuguese, German, French, Simplified Chinese and Japanese. Search spans all eight languages. [Catalog JSON](docs/catalog.json) is available separately in English and Russian.

- **Workbench:** compare JSON saves (safe integers, positional arrays), [compare frame times](https://juzorei.github.io/game-re-skills/#view=workbench&tool=frames) from normalized `scene,profile,frame_ms` CSVs or [check translation placeholders](https://juzorei.github.io/game-re-skills/#view=workbench&tool=strings) in `named` and `printf` pairs. For raw PresentMon captures, use the [Python tool](skills/frame-time-regression). Inputs stay in page memory, up to 1 MiB of UTF-8 per field. Download reports before closing the page. Reports can contain your data.
- **[My toolkit](https://juzorei.github.io/game-re-skills/#view=toolkit):** save one card or a full path, copy an installation command or export JSON and Markdown. Named lists use local browser storage when available. Shared links include only skill IDs and language, not list names or files. Preview a selection before adding it. No command runs automatically.
- **[Benchmarks](https://juzorei.github.io/game-re-skills/#view=benchmarks):** compare search rankings on public examples and check whether Workbench reports match Python. See [how to reproduce the checks](CONTRIBUTING.md#catalog-benchmarks).

## Where to start

- **“The mod won't load.”** Start with `game-log-triage`. If a dependency is missing, use `mod-load-order`. If the game loads the wrong texture instead, compare the paths with `mod-file-conflicts`.
- **“I have three exports and no format spec.”** Map section boundaries with `chunked-file-map`, infer row widths with `binary-record-layout`, then check names with `string-table-analysis`. Keep one export for testing the prediction.
- **“This patch feels worse.”** Compare like-for-like frame captures with `frame-time-regression`. If the simulation itself diverges, compare recorded ticks with `replay-desync` instead.
- **“Which bytes changed when I picked up an item?”** Check for a known header with `binary-format-identification`. Compare the action and an idle export with `binary-change-map`. In its [example](skills/binary-change-map/SKILL.md), offset 2 also changes at idle. Treat the remaining three changed bytes as candidates, not proof. Test a proposed layout on another export and record what it actually confirms with `re-evidence-report`.
- **“The library is in the package. Why did the upgrade break it?”** Check the target architecture with `native-binary-inventory` and the package contents with `native-dependency-analysis`. If the names still match, compare type layouts with `abi-compatibility-diff` or public .NET signatures with `dotnet-api-diff`. A matching name is not a compatibility test.
- **“Memory rises every time I reload this scene.”** Use comparable checkpoints after warm-up. Choose `unity-memory-retention` for counts and bytes, `unreal-memory-insights` for allocation lifetimes or `godot-resource-lifetime` for weak references and cached resources. Compare against an idle run before attributing growth to a leak.
- **“The new build loads my save. Did it keep everything?”** Check which reader accepts which schema in `schema-evolution-analysis`, then verify the migrated data with `savegame-migration-validation`. A successful load can still drop an item or leave a reference pointing nowhere.
- **“My sensor readings look wrong.”** Check the timebase with `logic-analyzer-traces`, the decoded transactions with `serial-bus-analysis` and the documented fields with `hardware-register-map`. Use `sensor-data-calibration` for physical units, keeping an independent measurement for verification.

## Skills

<details>
<summary>Browse all 110 skills by category</summary>

### Saves and data formats

| Skill | Use it when |
|---|---|
| [savegame-diff](skills/savegame-diff) | Compare two JSON saves. An optional no-action control helps identify background updates. |
| [binary-record-layout](skills/binary-record-layout) | Infer the stride, byte order and fields of a repeated table, then test a held-out row. |
| [chunked-file-map](skills/chunked-file-map) | Account for block headers, payload ranges, alignment and gaps in a plain file. |
| [string-table-analysis](skills/string-table-analysis) | Trace IDs to text, test length units and distinguish bad offsets from missing IDs. |

### Engine assets and localization

| Skill | Use it when |
|---|---|
| [unity-yaml-references](skills/unity-yaml-references) | Follow a missing Unity script, material or sprite from its serialized field to a GUID and local file ID. |
| [unreal-asset-dependencies](skills/unreal-asset-dependencies) | Trace a package through exported Unreal dependencies, cook lists and staging manifests. |
| [godot-scene-references](skills/godot-scene-references) | Diagnose broken `.tscn` and `.tres` links, case mismatches and stale UIDs. |
| [localization-audit](skills/localization-audit) | Check translations for missing keys, invalid placeholders, broken plurals and unintended fallback. |

### Mod profiles and startup

| Skill | Use it when |
|---|---|
| [mod-file-conflicts](skills/mod-file-conflicts) | Find two mods providing the same path and tell whether the winner is known. |
| [mod-load-order](skills/mod-load-order) | Separate missing requirements from actual dependency cycles and verify a feasible order. |
| [game-log-triage](skills/game-log-triage) | Find the earliest supported blocker in a noisy log and cite the lines that connect it to the symptom. |

### Replays, performance and maps

| Skill | Use it when |
|---|---|
| [replay-desync](skills/replay-desync) | Find the earliest observed mismatch on shared ticks without treating a gap as a desync. |
| [frame-time-regression](skills/frame-time-regression) | Compare median, p95, p99 and over-budget frames across two comparable CSV captures. |
| [coordinate-system-calibration](skills/coordinate-system-calibration) | Fit a world-to-map transform and measure error on landmarks not used in the fit. |

### Runtime state and memory

| Skill | Use it when |
|---|---|
| [unity-runtime-memory](skills/unity-runtime-memory) | Sample a known GameObject in C# and separate Unity allocations from reserved memory. |
| [unreal-runtime-memory](skills/unreal-runtime-memory) | Read a tracked UE5 Actor in C++ and distinguish its state from process-wide physical memory. |
| [godot-runtime-memory](skills/godot-runtime-memory) | Inspect a Node3D and track static memory, node counts and orphans across a scene change. |
| [runtime-snapshot-diff](skills/runtime-snapshot-diff) | Compare two JSON checkpoints from one run by stable object ID, field and byte counter. |

**Did the object disappear, or did the allocator keep its pool?** Use the matching engine template in your own development build, then compare two checkpoints with `runtime-snapshot-diff`. The templates accept references your project already owns. A missing counter is not zero, and a process-wide increase is not the size of an object.

### Offline binary formats

| Skill | Use it when |
|---|---|
| [binary-format-identification](skills/binary-format-identification) | Check PNG, GIF, WAVE and SQLite headers against structural fields and file bounds without relying on extensions. |
| [binary-change-map](skills/binary-change-map) | Map changed byte ranges at matching file offsets and separate idle-control overlap from unpaired tails. |
| [binary-bitfield-layout](skills/binary-bitfield-layout) | Read packed integer fields in a known byte span and check byte order, bit numbering and possible padding against hand-worked examples. |
| [kaitai-schema-contract](skills/kaitai-schema-contract) | Express variable-length records in a bounded Kaitai Struct schema and check it against valid and malformed exports. |
| [binary-roundtrip-validation](skills/binary-roundtrip-validation) | Check a binary export after reserialization for semantic drift, byte differences and loss of opaque data. |

### Structured data and relationships

| Skill | Use it when |
|---|---|
| [sqlite-save-inspector](skills/sqlite-save-inspector) | List tables in an offline SQLite save and check structural integrity separately from declared foreign keys. |
| [protobuf-wire-analysis](skills/protobuf-wire-analysis) | Map field numbers, wire types and byte ranges in a local Protobuf sample without guessing what length-delimited fields contain. |
| [data-relationship-mapping](skills/data-relationship-mapping) | Test a proposed link between CSV tables by counting duplicate keys, ambiguous matches and orphaned references. |

### Experiments and specifications

| Skill | Use it when |
|---|---|
| [re-experiment-design](skills/re-experiment-design) | Design controlled offline experiments that separate competing explanations and test a prediction on a fresh run. |
| [re-evidence-report](skills/re-evidence-report) | Audit the evidence behind each claim, separating held-out checks from open questions. |
| [behavior-state-machine](skills/behavior-state-machine) | Count observed state transitions in an offline CSV and flag conflicting outcomes without bridging missing ticks. |
| [clean-room-behavior-spec](skills/clean-room-behavior-spec) | Write a functional interoperability contract from public documentation and synthetic observations, with independent roles and acceptance cases. |

### Builds and compatibility

| Skill | Use it when |
|---|---|
| [native-binary-inventory](skills/native-binary-inventory) | Inventory the image kind, bitness and architecture of PE, ELF and Mach-O libraries in local build packages. |
| [native-dependency-analysis](skills/native-dependency-analysis) | Compare exported native imports with package contents and separate missing bundled names from unverified system dependencies. |
| [abi-compatibility-diff](skills/abi-compatibility-diff) | Review native ELF ABI changes with abidiff and a public type control that exposes gaps in symbol-only comparisons. |
| [debug-symbol-resolution](skills/debug-symbol-resolution) | Verify build IDs and resolve a saved ELF stack against local symbols while preserving inline and unresolved frames. |
| [ghidra-version-review](skills/ghidra-version-review) | Review supplied Ghidra version matches against owner tests and hold ambiguous or conflicting annotations for manual review. |
| [decompiler-output-review](skills/decompiler-output-review) | Check supplied teaching pseudocode against original test vectors and isolate competing interpretations of types and boundaries. |
| [cpp-object-layout](skills/cpp-object-layout) | Read padding and stride from your compiler's C++ layout report and compare them with an independently specified file record. |
| [calling-convention-analysis](skills/calling-convention-analysis) | Check a simple library signature and supplied caller and callee compiler reports against the documented target ABI. |
| [compiler-artifact-analysis](skills/compiler-artifact-analysis) | Compare controlled builds of a single owned source file to separate a compiler preset's measured effect from baseline variation. |
| [reproducible-build-diff](skills/reproducible-build-diff) | Compare two build inventories by path, content digest and metadata to distinguish missing outputs from byte or timestamp changes. |

### Managed libraries

| Skill | Use it when |
|---|---|
| [dotnet-assembly-analysis](skills/dotnet-assembly-analysis) | Trace declared .NET base types through metadata and check referenced assembly identities against a local package. |
| [dotnet-api-diff](skills/dotnet-api-diff) | Compare canonical public .NET signature exports and distinguish removed overloads, additions and unchanged contracts. |

### Memory and asset lifetimes

| Skill | Use it when |
|---|---|
| [unity-memory-retention](skills/unity-memory-retention) | Compare live Unity object counts and bytes across repeated post-warm-up returns and an idle control to distinguish continued growth from a plateau. |
| [unity-addressables-analysis](skills/unity-addressables-analysis) | Find implicit dependencies packed into multiple Unity Addressables bundles and verify their serialized sizes against a single build export. |
| [unreal-memory-insights](skills/unreal-memory-insights) | Compare UE5 Memory Insights allocation lifetimes at settled map returns to separate surviving blocks, short-lived churn and control drift. |
| [godot-resource-lifetime](skills/godot-resource-lifetime) | Compare exported Godot weak references and cache observations across scene returns to distinguish surviving Resource copies from a cached source. |

### Rendering and models

| Skill | Use it when |
|---|---|
| [renderdoc-frame-analysis](skills/renderdoc-frame-analysis) | Relate a pixel's observed color changes to exported RenderDoc pipeline state in a frame from your own application. |
| [shader-interface-analysis](skills/shader-interface-analysis) | Compare Vulkan vertex outputs and fragment inputs by location, component and type in a published shader reflection table. |
| [mesh-format-analysis](skills/mesh-format-analysis) | Check position stride, offsets and indices in exported mesh buffers and compare full and indexed bounds. |
| [gltf-animation-analysis](skills/gltf-animation-analysis) | Validate decoded glTF animation key times and output counts, including cubic tangents and morph weights. |

### Platforms and bytecode

| Skill | Use it when |
|---|---|
| [java-classfile-analysis](skills/java-classfile-analysis) | Use javap listings to identify the selected class in a multi-release JAR and check caller descriptors and behavior across Java releases. |
| [android-apk-comparison](skills/android-apk-comparison) | Compare APK file inventories by path and ABI, keeping packaged byte changes separate from estimated download size. |
| [android-stacktrace-analysis](skills/android-stacktrace-analysis) | Check an Android release stack against its own R8 mapping and distinguish the failing application frame from wrappers and ambiguous matches. |
| [python-bytecode-analysis](skills/python-bytecode-analysis) | Compare version-pinned Python dis listings to trace branches, stack effects and boundary cases without loading bytecode. |
| [wasm-module-analysis](skills/wasm-module-analysis) | Resolve WebAssembly function indices and compare typed imports and exports across two builds using normalized tables only. |

### Serialization and migration

| Skill | Use it when |
|---|---|
| [serialization-format-analysis](skills/serialization-format-analysis) | Distinguish JSON, CBOR, MessagePack and fixed-field encodings using known values, byte boundaries and independent unit checks. |
| [schema-evolution-analysis](skills/schema-evolution-analysis) | Check schema compatibility in both writer-to-reader directions with counterexamples for unknown fields, ranges, enum changes and units. |
| [savegame-migration-validation](skills/savegame-migration-validation) | Audit a migrated inventory export against its ID map, slot references, per-stack quantities and totals by item kind. |
| [variable-length-records](skills/variable-length-records) | Walk bounded length-prefixed records to check header inclusion, byte counts, UTF-8 code points and the final table boundary. |

### Legacy data and layout

| Skill | Use it when |
|---|---|
| [binary-endianness-analysis](skills/binary-endianness-analysis) | Test integer byte order against known values and independent controls, retaining ambiguous or conflicting results. |
| [binary-structure-visualizer](skills/binary-structure-visualizer) | Draw a passive text map of declared byte ranges with exact gaps, overlap owners and coverage counts. |
| [compression-format-analysis](skills/compression-format-analysis) | Verify a small local gzip or zlib stream under fixed input and output limits without extracting its payload to disk. |
| [legacy-format-migration](skills/legacy-format-migration) | Check legacy text and record migrations against independent byte vectors and flag encoding loss or length overflow. |

### Devices and recorded signals

| Skill | Use it when |
|---|---|
| [usb-hid-report-analysis](skills/usb-hid-report-analysis) | Check report length, ID prefixes and required padding in saved examples from your own teaching gamepad. |
| [logic-analyzer-traces](skills/logic-analyzer-traces) | Measure complete pulses and rising-edge periods in saved digital traces and flag sampling limits. |
| [serial-bus-analysis](skills/serial-bus-analysis) | Check decoded I2C and SPI sensor exports against documented frame boundaries, acknowledgments and byte order. |
| [sensor-data-calibration](skills/sensor-data-calibration) | Fit sensor gain and offset from saved measurements and compare independent control errors with a stated tolerance. |
| [hardware-register-map](skills/hardware-register-map) | Verify documented sensor register masks, status flags and signed readings against saved examples. |

### Binary containers and addressing

| Skill | Use it when |
|---|---|
| [riff-wave-chunks](skills/riff-wave-chunks) | Map PCM WAVE chunks, distinguish odd-byte padding from audio and reconcile frame counts with RIFF bounds. |
| [png-chunk-layout](skills/png-chunk-layout) | Check static PNG chunk ranges, palette constraints, consecutive IDAT data and CRCs without decoding pixels. |
| [ogg-opus-timing](skills/ogg-opus-timing) | Reconcile Ogg Opus page granules with packet durations, pre-skip and final trimming on the 48 kHz clock. |
| [zip-entry-inventory](skills/zip-entry-inventory) | Inventory ZIP members by directory index and reconcile names, declared sizes and local ranges without extraction. |
| [binary-offset-tables](skills/binary-offset-tables) | Resolve relative offset slots and a terminal word into physical spans while retaining aliases and logical order. |
| [binary-alignment-inference](skills/binary-alignment-inference) | Test file-relative and section-relative alignment hypotheses against measured gaps and held-out header starts. |
| [fixed-point-calibration](skills/fixed-point-calibration) | Calibrate fixed-point signedness and fractional bits from exported words, then score independent readings exactly. |
| [binary-string-pools](skills/binary-string-pools) | Distinguish byte-identical records, repeated references and shared UTF-8 suffixes while counting unique pool coverage. |

### Engine builds and scene data

| Skill | Use it when |
|---|---|
| [unity-build-report](skills/unity-build-report) | Reconcile Unity player build growth by output file, reported role and the gap to each build summary. |
| [unity-prefab-overrides](skills/unity-prefab-overrides) | Trace Unity prefab property writes across variants and a scene instance, including restored values and cleared references. |
| [unity-asset-import-settings](skills/unity-asset-import-settings) | Compare Unity texture import requests by GUID and platform, separating active overrides from dormant settings. |
| [unreal-cook-comparison](skills/unreal-cook-comparison) | Compare Unreal cooks by package bytes and chunk assignments without double-counting packages in several chunks. |
| [unreal-data-table-migration](skills/unreal-data-table-migration) | Audit Unreal DataTable CSV migrations for missing rows, ambiguous renames and exact cell changes. |
| [godot-export-remaps](skills/godot-export-remaps) | Check Godot export sidecars and their remapped targets against exact-case preset file lists. |
| [godot-signal-connections](skills/godot-signal-connections) | Audit saved Godot scene connections for stale node paths, missing API names and repeated signal wiring. |
| [tiled-gid-mapping](skills/tiled-gid-mapping) | Decode Tiled map GIDs into transform flags and local tile IDs, including sparse image collections. |

### Textures, animation and rendering

| Skill | Use it when |
|---|---|
| [dds-mip-layout](skills/dds-mip-layout) | Map block-compressed DDS mip ranges by array slice and check tight packing against the file length. |
| [ktx2-level-index](skills/ktx2-level-index) | Verify KTX 2 RGBA8 level offsets, physical order and compressed versus raw byte counts without inflating payloads. |
| [sprite-atlas-bounds](skills/sprite-atlas-bounds) | Distinguish sheet overflow, source trim errors and positive-area overlaps in exported sprite rectangles. |
| [texture-color-space](skills/texture-color-space) | Compare glTF texture roles with sampled RGBA8 view formats and recorded manual sRGB conversions. |
| [skin-weight-validation](skills/skin-weight-validation) | Check paired glTF joint and weight sets for palette errors, repeated influences and incorrect vertex totals. |
| [skeleton-retarget-map](skills/skeleton-retarget-map) | Check proposed bone pairs against both rigs’ mapped ancestors, including skipped helpers and unused joints. |
| [render-pass-dependencies](skills/render-pass-dependencies) | Trace RAW, WAR and WAW dependencies between exported render passes and compare them with declared graph paths. |
| [gpu-timestamp-intervals](skills/gpu-timestamp-intervals) | Bound Vulkan GPU timestamp intervals across counter wrap and report ambiguous or unavailable query pairs. |

### Profiling and diagnostics

| Skill | Use it when |
|---|---|
| [speedscope-profile-analysis](skills/speedscope-profile-analysis) | Separate leaf and inclusive weights in speedscope exports without double-counting recursion or merging names. |
| [chrome-trace-spans](skills/chrome-trace-spans) | Pair synchronous Chrome trace events by lane and distinguish nested span sums from elapsed coverage. |
| [dotnet-gc-pauses](skills/dotnet-gc-pauses) | Check individual .NET GC pause slots against a budget and reconcile totals by collection and generation. |
| [frame-pacing-analysis](skills/frame-pacing-analysis) | Measure alternating long and short display intervals and cumulative drift against one fixed schedule. |
| [async-load-waterfall](skills/async-load-waterfall) | Trace a load milestone through prerequisite waits, ready delays and overlapping tasks without summing parallel time. |
| [crash-bucket-comparison](skills/crash-bucket-comparison) | Compare crash events per 10,000 sessions across two builds with matched grouping and complete bucket totals. |

### Game data interchange

| Skill | Use it when |
|---|---|
| [json-lines-events](skills/json-lines-events) | Separate counter jumps, late arrivals and repeated numbers in JSON Lines event streams, with original line and byte positions. |
| [csv-dialect-check](skills/csv-dialect-check) | Test CSV delimiters across quoted, multiline records and expose ambiguous parses or the first inconsistent row. |
| [localization-placeholders](skills/localization-placeholders) | Compare source and translated printf slots or named brace tokens, including dynamic widths, precision and repeated uses. |
| [gettext-catalog-review](skills/gettext-catalog-review) | Check GNU gettext PO contexts, fuzzy entries, obsolete blocks and plural indexes before counting complete translations. |
| [ini-precedence-analysis](skills/ini-precedence-analysis) | Trace each winning INI value through ordered files, retaining duplicate assignments, case differences and explicit empty overrides. |
| [tmj-layer-decoding](skills/tmj-layer-decoding) | Lay out raw Tiled TMJ tile arrays and bounded base64 zlib or gzip layers, preserving sparse chunk origins. |

### Memory and patch recovery

| Skill | Use it when |
|---|---|
| [cheat-engine-pointer-chains](skills/cheat-engine-pointer-chains) | You can see a value (health, gold, position) and need a pointer chain that survives restarts. |
| [aob-signatures](skills/aob-signatures) | An address changes every update and you need a pattern that doesn't, or you need to resolve `[rip+x]` and field offsets from code. |
| [unreal-sdk-offsets](skills/unreal-sdk-offsets) | UE4/UE5 game: find GObjects, GNames and GWorld, dump the SDK with Dumper-7 or UE4SS, and walk to the local player. |
| [unity-il2cpp-offsets](skills/unity-il2cpp-offsets) | Unity IL2CPP game: dump `GameAssembly.dll` + `global-metadata.dat`, read `dump.cs`, and find static instances. |
| [external-memory-reader](skills/external-memory-reader) | You have offsets and want a read-only Python reader that is fast, testable without the game, and doesn't return silent zeros. |
| [game-patch-recovery](skills/game-patch-recovery) | The game updated and your mod, reader or trainer broke. Find what moved and fix it. |

</details>

## Try it without a game

The catalog includes **68 standalone Python helpers** with synthetic inputs and tests. They read local files using Python 3.11+ and the standard library. No packages or game installation required. From a checkout or an unpacked [skills release ZIP](https://github.com/juzorei/game-re-skills/releases), try the replay and runtime examples:

```bash
python -I skills/replay-desync/scripts/replay_desync.py skills/replay-desync/assets/left.csv skills/replay-desync/assets/right.csv
python -I skills/runtime-snapshot-diff/scripts/runtime_snapshot_diff.py skills/runtime-snapshot-diff/assets/before.json skills/runtime-snapshot-diff/assets/after.json
```

Both traces agree at tick **40**. The first observed difference is **42** (`A2` vs `B2`). The right trace is missing tick **41**, so the report says `earlier_gap: true`. It cannot tell you whether the simulations first diverged at 41 or 42.

In the snapshot pair, `crate-1.world_y` changes from `1.5` to `2.5` and `allocated` rises by 4,096 bytes. There is no delta for `reserved`: the second reading is unavailable. The report does not attribute the allocation to the crate.

Try the other examples: [one coin vs an idle save](skills/savegame-diff/SKILL.md), [overlapping mod files](skills/mod-file-conflicts/SKILL.md), [frame-time comparison](skills/frame-time-regression/SKILL.md). Each command prints JSON on success (exit `0`, even if differences exist) or a diagnostic on stderr for invalid input (exit `2`).

### Working with existing exports

Use the adapter matching your exporter, not just its file extension. Each linked guide documents a supported subset, a runnable example and what the export leaves unknown.

- Compare a specific [PresentMon stream](skills/frame-time-regression/SKILL.md) or measure complete pulses in a [Saleae digital CSV](skills/logic-analyzer-traces/SKILL.md).
- Check [Unity Build Layout](skills/unity-addressables-analysis/SKILL.md) placements or read one animation channel from [self-contained glTF and GLB](skills/gltf-animation-analysis/SKILL.md).
- Compare [APK Analyzer file lists](skills/android-apk-comparison/SKILL.md), [LLVM needed libraries](skills/native-dependency-analysis/SKILL.md), [.NET PublicAPI declarations](skills/dotnet-api-diff/SKILL.md) or [sha256sum inventories](skills/reproducible-build-diff/SKILL.md).
- Inspect [SQLite storage](skills/sqlite-save-inspector/SKILL.md) with `--storage` or `--compare`. Draw [byte ranges](skills/binary-structure-visualizer/SKILL.md) directly from change maps, variable-length records and Protobuf wire reports. See the [seven optional interchange profiles](contracts/README.md) for checked handoffs.

### When the first comparison isn't enough

- **Inventory sorted itself?** Add `--match-by-id /bag id` to `savegame-diff` when that key is stable and unique in all exports. Without it arrays remain positional. Export identifiers as strings or exact integers: the save and snapshot tools reject decimal inputs that would silently change value on a JSON float round trip.
- **One long freeze, unchanged p99?** Add `--details` to `frame-time-regression` for the worst frame, time over budget and consecutive stalls. The same flag in `replay-desync` shows mismatch intervals and the next observed match of that field, not proof of full recovery.
- **A mod supplies a file where another needs a directory?** Use `--hierarchical` in `mod-file-conflicts` if the loader treats paths as a tree. This does not assume a winner.

## sigtool

[`tools/sigtool`](tools/sigtool) is the separate offline CLI for the memory and patch-recovery skills (Python 3.11+, no runtime dependencies). Its demo uses two synthetic builds:

```console
$ sigtool demo && cd sigtool-demo
$ sigtool check signatures.toml game-1.0.exe game-1.1.exe
== game-1.0.exe
  ok   GWorld           matches 1  rva 0x1100  rel -> rva 0x3040 (va 0x140003040, offset 0xc40)
  ok   HealthOffset     matches 1  rva 0x1200  read = 0x1a8 (424)
  ok   OldHealthOffset  matches 1  rva 0x1200
== game-1.1.exe
  ok   GWorld           matches 1  rva 0x1180  rel -> rva 0x3040 (va 0x140003040, offset 0xc40)
  ok   HealthOffset     matches 1  rva 0x1200  read = 0x1b0 (432)
  FAIL OldHealthOffset  matches 0
5/6 passed
```

The one failure is intentional: the health field moved from `0x1A8` to `0x1B0`, and the signature that hardcoded the previous offset no longer matches. The check exits `1`.

It scans patterns (IDA/CE syntax, nibble wildcards), resolves RIP-relative targets, generates the shortest unique signature with relocatable operands wildcarded, regression-tests a signatures file across builds and walks Cheat Engine style pointer chains (Windows, read-only). Run `sigtool demo` to try it on synthetic builds.

## Install

With the [skills CLI](https://github.com/vercel-labs/skills), for any supported agent:

```bash
npx skills add juzorei/game-re-skills
```

As a Claude Code plugin:

```text
/plugin marketplace add juzorei/game-re-skills
/plugin install game-re-skills@game-re-skills
```

Manually: copy the **whole folder** of each skill you want from `skills/` into your agent's skills directory (`~/.claude/skills/`, `~/.agents/skills/`, `.codex/skills/` and so on). Keep its assets, scripts and references alongside `SKILL.md`. You don't need the other skill folders.

Install the separate CLI only for skills that call `sigtool`:

```bash
pip install game-re-sigtool
```

## Check skill selection and answers

The checkout contains **2,200 English and Russian routing prompts** and **220 worked tasks**. Each skill has 12 positive prompts, eight related requests that should not trigger it, and two tasks with answer keys. The evaluator doesn't call a model. Keep names-only selection, selection from descriptions (requires PyYAML) and actual client behavior separate.

```bash
python -I scripts/evaluate_routing.py --catalog names > names.json
python -I scripts/evaluate_routing.py --catalog descriptions > descriptions.json
python -I scripts/evaluate_routing.py --split validation --runs 3 > prompts.json
```

Tune on `--split train` (1,320 prompts). Reserve the other 880 for validation. For the three runs above, record independent decisions in a copy called `decisions.json`. Set `choice` to a skill name, `"clarify"` for a question or `null` for an explicit abstention. Omit untested rows. Score with the same flags:

```bash
python -I scripts/evaluate_routing.py --split validation --runs 3 decisions.json
```

`targets` counts exact matches; `accepted` also allows labeled alternatives. `near_misses.avoided` counts avoiding one specific wrong skill, not finding the right one. Check `clarifications`, `abstentions` and `unscored` separately.

For answer quality, give the agent only the requests and inputs from `--tasks`. Keep `--rubric` with the reviewer. Use `--review marks.json` to count the reviewer's boolean marks, not to judge free text. See the [map calibration example](skills/coordinate-system-calibration/evals/example.json) and [evaluation guide](CONTRIBUTING.md#evaluating-skills). These repository tools are not included in the skills ZIP.

## More from this portfolio

Part of a series of focused skill+CLI tools by the same author:

- [uitree](https://github.com/juzorei/uitree) — the UIA-automation side of the same desktop work
- [harrecon](https://github.com/juzorei/harrecon) — network-facing reverse engineering
- [skilldoctor](https://github.com/juzorei/skilldoctor) — keep installed skills clean

Browse the rest at the [juzorei profile](https://github.com/juzorei?tab=repositories).

## Scope

These skills are for single-player and offline games, modding, interoperability, research and private servers you run yourself. They don't help bypass anti-cheat, hide from detection, or cheat in online multiplayer, and the agent will say so. See [SCOPE.md](SCOPE.md).

## Contributing

Corrections from people who have hit these problems on real games are the most valuable thing you can send: a struct layout that differs on some engine version, a tool flag that changed, a step that didn't work. See [CONTRIBUTING.md](CONTRIBUTING.md).

MIT licensed.
