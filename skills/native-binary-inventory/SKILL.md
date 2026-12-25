---
name: native-binary-inventory
description: Inventory PE, ELF and Mach-O library headers in your own local builds. Use for "did we ship a 32-bit DLL in the x64 package?", "is our Linux library AArch64?" or "does this universal dylib include an arm64 slice?" Report image kind, header class, architecture and evidence per slice. Not for dependency resolution, finding addresses, disassembly, vulnerability research or runtime inspection.
---

# Check native library targets before packaging

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Restrict the inventory to the user's own local build outputs or exported header fields. Do not run or load the libraries, examine code or addresses, look for vulnerabilities, access a process or work around DRM or licensing. Keep names and build paths private.

## Establish the expected target

Collect the build ID or release label, artifact label, intended role and consuming **process** target, not just the host OS. A 64-bit host can run a 32-bit process. Record the package claim separately from the header evidence. For managed or hybrid images, do not equate native header class with the runtime's final process width.

Prefer a build-system header export. If a trusted offline reader is already available, use only its file-header view on local copies, for example `llvm-readobj --file-headers <library>`; retain only the identification fields below. For a universal file, require the outer architecture list and a verified inner header for each slice. Never use a filename, suffix or a successful launch as the test.

## Decode the identification fields

Treat fields as decoded numbers unless explicitly marked as raw bytes. Report each architecture separately; do not force contradictory evidence into a single target.

| Format | Kind and class | Architecture check |
| --- | --- | --- |
| PE image | Require the NT signature `50 45 00 00`, not just `MZ`. The COFF `0x2000` characteristics bit denotes a DLL. Optional-header magic `0x10b` is PE32; `0x20b` is PE32+. | Little-endian `Machine`: `0x014c` x86, `0x8664` x86-64, `0xaa64` ARM64. For ordinary native builds cross-check machine and class. A missing DLL bit alone does not prove a normal application. |
| ELF | Require `7f 45 4c 46`. `EI_CLASS` 1/2 means 32/64-bit class; `EI_DATA` 1/2 means little/big endian. Interpret `e_type` and `e_machine` in that order of bytes. | `e_machine` 3 x86, 62 x86-64, 183 AArch64. `ET_DYN` (3) also occurs for position-independent executables. Confirm the intended library role independently, or leave it ambiguous. |
| Mach-O | `ca fe ba be` marks a common universal wrapper, not the width of any contained image. For each thin header, raw `ce fa ed fe` / `cf fa ed fe` mean little-endian 32/64-bit; reversed bytes indicate big-endian. `filetype` 6 is `MH_DYLIB`, 8 is `MH_BUNDLE`. | Decoded `cputype` 7 x86, `0x01000007` x86-64, `0x0100000c` arm64. Verify the number of slices and consistency with the wrapper. A matching CPU alone does not establish a compatible platform or minimum OS version. |

Only these common cases are illustrated. Keep unfamiliar machine/subtype combinations, unsupported magic values and truncated records as unresolved. Check the relevant format definition before extending the table.

## Worked vectors and output

Use the synthetic [header projections](assets/headers.json), not executable files. Fill [one CSV row per slice or unresolved artifact](templates/inventory.csv).

- `tile-win`: `0x2102 & 0x2000` is nonzero. `0x010b` and `0x014c` agree on PE32 x86 DLL. This conflicts with `win-x64`; changing the filename would not fix the mismatch.
- `tile-linux`: `(class, data, type, machine) = (2, 1, 3, 183)` gives ELF64 little-endian AArch64 `ET_DYN`. The manifest supplies the library role, not the type code alone.
- `tile-mac`: expect **two** little-endian 64-bit dylib rows, x86-64 and arm64. The requested CPU is present in the second slice. Verify `nfat_arch == 2` and compare each entry of `outer_cputypes` with the corresponding thin header's `cputype` in wrapper order. If only the second outer entry changed to `0x01000007`, report conflicting evidence rather than two x86-64 slices. A list containing only the first header would not establish absence of arm64.
- `cut-win`: `4d 5a` alone cannot establish PE, DLL status, width or architecture. Ask for the full COFF and optional header fields, not a guess from `win-x64`.

Return five rows for these four artifacts. Include the exact identifying fields, target comparison and unresolved evidence. Cross-check a known good artifact from the same build matrix; flag only a CPU/class mismatch, not a proven runtime load failure or ABI verdict.

## Primary references

Use [Microsoft PE format](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format), the [ELF gABI header](https://gabi.xinuos.com/elf/02-eheader.html), Apple's [Mach-O loader definitions](https://github.com/apple-oss-distributions/xnu/blob/main/EXTERNAL_HEADERS/mach-o/loader.h) and [CPU constants](https://github.com/apple-oss-distributions/xnu/blob/main/osfmk/mach/machine.h). See the [LLVM file reader manual](https://llvm.org/docs/CommandGuide/llvm-readobj.html) for the header view.
