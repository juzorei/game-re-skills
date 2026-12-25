---
name: java-classfile-analysis
description: Interpret javap listings, classfile versions, JVM member descriptors and multi-release JAR selection for your own Java builds. Use for "which Bucket.class would Java 17 select?", "does my old caller still link?", "why did Java 11 reject major version 61?" or "the same method behaves differently on two JDKs". Not for Android DEX, running a JAR or reconstructing source.
---

# Diagnose a Java classfile across release targets

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Work from the user's own existing text listings, build records and QA observations. Do not load a class, launch Java tools, execute or alter an archive, inspect processes, seek vulnerabilities or circumvent protections. Request named text excerpts when an archive alone is offered.

## 1. Pin the artifact and the question

Separate three questions: *which class would be selected*, *could this caller link to that member*, and *what does a particular instruction path compute*? A yes to one is not a yes to the others.

Request the exact artifact/build ID, runtime **feature** release, class path or module path, binary class name, manifest main attributes, relevant archive entry list, and the producing JDK version for each listing. Record loader policy, earlier classpath copies, multi-release overrides and preview settings. A compiler's JDK version does not determine the emitted classfile version. If the artifact is shaded, ask for the final packaged inventory, not the dependency's original JAR.

Ask the build owner for matching `javap` text. Describe the required evidence using the [JDK javap reference](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javap.html): `-v` for the physical class header, version, flags, pool and attributes; `-s` for JVM descriptors; `-c` for code; `-l` for available line/local tables; `-p` only when necessary to resolve an internal call in their build. Do not treat `javap -classpath ... package.Name` alone as proof of version selection. `--multi-release N` describes a requested view, not the application's actual class loader. Prefer a separately identified physical entry for each candidate, e.g. `jar:file:///ci/lane-api-7.jar!/META-INF/versions/17/team/lane/Bucket.class`. Confirm the `Classfile` header or equivalent build provenance.

## 2. Select the physical class before interpreting it

1. Convert the binary name to a file path by replacing package dots with `/`, preserving `$` in nested names, then append `.class`.
2. For ordinary default lookup, use the root for Java 8 and earlier, or when the manifest main section does not opt in with `Multi-Release: true`. For an enabled multi-release JAR on feature `N >= 9`, consider directories `META-INF/versions/V/` with `9 <= V <= N` **containing that exact path**. Choose the highest eligible `V`; fall back to the root if none match. A version directory for another class is irrelevant.
3. Record the selected member or report it missing. Do not silently pick an older member after finding an incompatible selected header. For a custom loader, missing manifest, duplicate definitions or unverified overrides, present conditional alternatives and request an existing class-origin report. Do not claim what actually loaded.
4. Compare `major.minor` with the target's supported classfile range. Common non-preview examples are Java 8 = `52.0`, 11 = `55.0`, 17 = `61.0`, 21 = `65.0`. Treat minor `65535` for modern preview classes separately: require the corresponding release and preview support, not merely a higher major limit. A suitable header does not guarantee that referenced APIs exist.
5. Separately check each versioned class against its directory release `V`, even when testing on a newer JVM. Its classfile version must not exceed the version associated with `V`. For example, `versions/11/` with major `61` violates the packaging rule (maximum `55`), even if Java 17 selects that entry and accepts its header. Java 11 could select the same entry but cannot load that version.

Check the [JAR specification, multi-release JAR files](https://docs.oracle.com/en/java/javase/21/docs/specs/jar/jar.html#multi-release-jar-files) for versioned entry rules and API consistency, and [JVMS §4.1](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-4.html#jvms-4.1) for classfile versions. Flag a changed public API across variants rather than presenting it as ordinary release substitution.

## 3. Check the actual call, then follow only the relevant code

Read the caller's symbolic owner, member name, descriptor and opcode together. Resolve constant-pool indices **within that same listing**; `#7` in another class is unrelated. Compare the selected member's access flags, static/instance mode and class/interface context. Check inherited declarations, bridge methods and module accessibility before declaring a missing member. Distinguish a header incompatibility from a missing descriptor, an access problem and a static/instance mismatch. Never infer the exact failure solely from a changed source declaration.

Decode [JVMS §4.3 descriptors](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-4.html#jvms-4.3): parameters inside parentheses, return type after them. `(I)I` takes and returns an int; `([Ljava/lang/String;J)V` takes a string array and a long and returns void. The implicit receiver is not a descriptor parameter. A generic `Signature` attribute is additional metadata, not the linkage descriptor. Omitted debug line tables do not mean omitted code.

For a behavior question, record inputs and signedness, track stack operands through only the cited offsets, and check branches and handlers. Use [JVMS instruction semantics](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-6.html) rather than inventing Java source. Stop where calls, bootstrap methods or missing instructions affect the result.

## 4. Predict and verify on the supplied vectors

Read the synthetic [archive record](assets/archive.txt) and [three physical javap excerpts](assets/entries.javap.txt) first. Predict the selected member and `bucket(-1)` versus `bucket(5)` **before** opening the [caller and held-out QA notes](assets/caller-and-qa.txt).

| Runtime | Selected Bucket entry | Major | Offsets 1–2 | −1 | 5 |
| --- | --- | --- | --- | ---: | ---: |
| 8 | root | 52 | `iconst_4; irem` | −1 | 1 |
| 11, 16 | versions/11 | 55 | `iconst_4; irem` | −1 | 1 |
| 17, 21 | versions/17 | 61 | `iconst_3; iand` | 3 | 1 |

Java integer remainder keeps the dividend's sign here; masking the low two bits of −1 gives 3. Both computations agree on 5, so that observation alone cannot distinguish them. The Java 21 directory only supplies `Palette`. Independently confirm `Viewer` offset 1 calls `team/lane/Bucket.bucket:(I)I` with `invokestatic`, matching all three public static declarations. Check QA rows 16, 17 and 21; Java 8 and 11 remain predictions. The custom launcher lacks origin evidence.

Return artifact, target, selection assumptions, physical entry, version, caller/member comparison, cited offsets and a prediction-versus-observation table. If the user's results disagree, ask for the exact deployed class origin and a second distinguishing input; do not call this a JVM regression on listing evidence alone.
