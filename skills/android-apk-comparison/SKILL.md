---
name: android-apk-comparison
description: Compare two inventories from your own Android APK builds, separating changes to DEX files, ABI libraries, assets and resources from APK size and estimated download size. Accept apkanalyzer files list for paths only. Use for "why did the release APK grow?", "which split gained a native library?" or "why did raw size rise while download fell?" Not for crash retracing, installed storage measurements, reading APK binaries or estimating an update patch.
---

# Compare APK inventories and size readings

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only sanitized text exports of the user's own builds or the synthetic pair below. Do not open, extract, install, execute or modify packages, inspect device memory, seek vulnerabilities or bypass protections. Ask for an inventory instead of accepting a binary as input.

## 1. Pin the comparison unit

Ask which release changed, which size metric matters, and whether each artifact is a universal APK, base APK, configuration split or feature split. Match application ID, flavor/build type and the **same split and targeting**. Record build IDs, exporter version, compression and packaging settings. Do not compare an AAB, an installed directory or an APK set against one APK. For a device delivery question, request the complete matching split set and device configuration separately; a base-only result cannot answer it.

Use the user's [APK Analyzer file table](https://developer.android.com/studio/debug/apk-analyzer) and [apkanalyzer reports](https://developer.android.com/tools/apkanalyzer) as evidence. These are different measurements:

| Supplied reading | Use | Do not substitute |
| --- | --- | --- |
| `apk file-size` | Actual whole APK length in bytes | Extracted file sizes or installed footprint |
| Raw File Size of each file | Contribution to the APK as packaged, including the effect of ZIP compression | Uncompressed payload length, parent directory totals or an estimated patch |
| `apk download-size` | Estimated compressed download for the **whole artifact** | Sum of per-file estimates, measured network traffic, or an incremental update |

Require exact byte readings, not rounded labels such as `1.2 MB`. Keep the estimator and options fixed across builds; if estimates are unavailable or incompatible, set the affected reading to `null`. Never assign a file's raw delta to download traffic.

## 2. Normalize complete leaf inventories

Use one UTF-8 JSON object per APK (optional BOM). The bundled [before](assets/before.json) and [after](assets/after.json) are invented, not a native Android JSON format. Require exactly these fields:

- `application_id`, `variant`, `split`, `build`: nonblank strings. Include targeting in the split label where applicable. The first three must match literally. CLI argument order, not build label sorting, defines the baseline.
- `raw_bytes`, `download_bytes`: whole-APK readings as nonnegative integers below 2^63; only the second can be `null`.
- `entries`: one `{ "path": "classes.dex", "raw_bytes": 5000 }` per file, same byte bounds. Use the complete file list, including `AndroidManifest.xml`. Drop directory subtotal rows and remove the display-only leading `/` from analyzer paths. Preserve case and Unicode. Reject duplicate paths, backslashes, NULs and empty, `.` or `..` segments. Do not look up the paths on disk.

Check the export against the independent `files list` listing before comparing; a missing row is indistinguishable from a real removal. The CLI rejects raw entry sums larger than the APK length. A smaller sum may reflect archive metadata, alignment, signing blocks or incomplete attribution; the difference alone does not identify the cause.

## 3. Run the local comparison

From the installed skill folder, use [apk_comparison.py](scripts/apk_comparison.py) with Python 3.11+ and only the standard library. From another trusted directory, supply absolute paths for the script and both exports.

```bash
python -I -B scripts/apk_comparison.py assets/before.json assets/after.json
```

Exit `0` prints one JSON object, even with no changes. Exit `2` prints a diagnostic on stderr and no partial JSON. Request corrected exports on error; do not coerce unknown measurements. The helper loads both inventories into memory and reads only the two supplied reports. JSON is the default; there is no format detection.

### Optional: paths only from `apkanalyzer files list`

For a packaging question without byte readings, compare two saved [Android SDK `files list` reports](https://developer.android.com/tools/apkanalyzer). Use the same app, variant and split; the lists do not establish these facts. Do not run the analyzer or open any listed path. Try the synthetic [old list](assets/before.files.txt) and [new list](assets/after.files.txt):

```bash
python -I -B scripts/apk_comparison.py --format apkanalyzer assets/before.files.txt assets/after.files.txt
```

Accept only UTF-8 (optional BOM), one printable `/`-rooted path per line. Remove one leading slash and ignore the root and directory rows ending in `/` after validation. Require `/AndroidManifest.xml`; reject duplicate names, empty or dot components, `..`, backslashes, colons, blank lines and control characters. Preserve case and internal spaces. This is not a parser for CSV, tree views or size tables.

Expect `added` = `classes2.dex` and `lib/x86_64/libtrail.so`, `removed` = `assets/old theme.ogg`, and `common_count` = 3. `group_file_counts` counts files by the conventions below, **not bytes**. A shared name says nothing about size or content. No raw, download or resize observation is possible; use the JSON mode for the size analysis below.

## 4. Interpret and cross-check

1. Verify `builds`, `application_id`, `variant` and `split`. All deltas mean **after minus before**. `download_bytes` omits `delta` if either estimate is missing.
2. Read `added` and `removed` as path-to-raw-byte maps; `resized` contains both readings and the signed delta for shared paths. A rename can appear as removal plus addition. Equal byte counts do not establish equal content.
3. Reconcile `entry_raw_bytes` with `group_raw_bytes`: root `classes.dex`, `classes2.dex`, etc. count as `dex`; `lib/<abi>/*.so` as that ABI group; `res/` plus `resources.arsc` as `resources`; `assets/`, the root manifest and remaining paths contribute to `assets`, `manifest`, `other`. These are filename conventions, not verified code contents. A group absent from a complete inventory contributes zero.
4. Keep evidence about packaging separate from compatibility. A new DEX does not identify a dependency. A missing ABI directory may indicate changed split targeting rather than lost support. Request the matching dependency, targeting or merged-manifest reports before narrowing the cause. See [Android App Bundle format](https://developer.android.com/guide/app-bundle/app-bundle-format) for base, feature and configuration APKs.

For “Did our new universal build make downloads bigger?”, expect `trail-41` to `trail-42`: raw `12400 → 13400` (+1000), estimated download `9000 → 8700` (−300). The new x86_64 library contributes +2600 raw; the arm64 library's reported size is unchanged. Independently add the three additions (`2600 + 600 + 200`), subtract the removed asset (`2000`) and the shrinkage of `classes.dex` (`400`): +1000. The DEX group grows by only 200. Entry sums of 11400 and 12400 leave 1000 bytes unattributed on each side. This does not predict a user's patch size.

Return the command, scope, separate raw and estimated download changes, largest leaf contributors, reconciliation and unanswered questions. Verify the top contributor in the user's second independent file listing; if absent, report a coverage discrepancy rather than a packaging regression.
