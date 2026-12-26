---
name: dotnet-api-diff
description: Compare two public .NET API exports from your own local builds, using canonical JSON or simple PublicAPI.Shipped.txt baselines. Use for "did our SDK drop a public overload?", "which public signatures were added or removed?" or "did the return type change between releases?" Keep exact signatures and target frameworks distinct. Not for extracting assemblies, comparing method bodies, resolving references or certifying binary compatibility.
---

# Compare public .NET signature sets

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Use only text reports from the user's own local builds. Never load, execute or decompile an assembly, inspect a process or work around protections, DRM or licensing. The helper reads only the two supplied files. It does not run analyzers or resolve names on disk. JSON is the default; use the explicit text mode below for shipped baselines.

## Decide whether the exports are comparable

Identify `before` as the release consumed by existing clients and `after` as its proposed replacement. Compare one assembly and one target framework at a time. Use the same build flavor, reference-vs-implementation choice, visibility rules, exporter and canonicalization profile. If any differ, ask for comparable exports rather than interpreting mass removals.

Use two UTF-8 JSON objects shaped like [before.json](assets/before.json) and [after.json](assets/after.json). Each has exactly:

- `assembly`: stable logical assembly name, not a release filename or version.
- `target`: framework and, where relevant, platform qualifier.
- `profile`: the producer's versioned contract for both visibility and rendering. `public-v1` here is a synthetic convention, not a standard .NET format.
- `signatures`: a complete list of unique, nonempty, single-line printable strings with no outer whitespace. A confirmed empty surface is `[]`; a failed export is not.

Have the producer include externally visible declaring types, member kind and name, generic arity, static/instance distinction, ordered parameter types and modes, return type and accessor visibility. Specify whether constraints, defaults, attributes and nullability are represented. Never collapse overloads by name. The helper checks the envelope and compares strings **exactly**, including case and internal spaces; it cannot validate a signature grammar, infer visibility or restore omitted details.

## Run the read-only comparison

Use [dotnet_api_diff.py](scripts/dotnet_api_diff.py) with Python 3.11+ (standard library only) from the installed skill folder. Otherwise supply absolute paths from a trusted working directory. Both exports and their sets must fit in memory.

```bash
python -I -B scripts/dotnet_api_diff.py assets/before.json assets/after.json
```

On exit `0`, read one JSON object on stdout. Differences are successful observations. Invalid JSON, duplicate keys or signatures, mismatched assembly, target or profile, or unreadable files give exit `2` and a diagnostic on stderr, never a partial diff.

## Optional: `PublicAPI.Shipped.txt` snapshots

Use two complete shipped baselines from [Microsoft.CodeAnalysis.PublicApiAnalyzers](https://www.nuget.org/packages/Microsoft.CodeAnalysis.PublicApiAnalyzers) (see [Roslyn's shipped file](https://github.com/dotnet/roslyn/blob/main/src/Compilers/Core/Portable/PublicAPI.Shipped.txt) for the upstream convention). These are declared contracts, not proof of what an assembly exports. Confirm assembly, framework, visibility and analyzer version separately; they are not encoded in these lists. Do not combine an unshipped delta with a shipped snapshot.

```bash
python -I -B scripts/dotnet_api_diff.py --format publicapi assets/before.PublicAPI.Shipped.txt assets/after.PublicAPI.Shipped.txt
```

The [old](assets/before.PublicAPI.Shipped.txt) and [new](assets/after.PublicAPI.Shipped.txt) synthetic files use this limited subset:

- UTF-8 (optional BOM), ignoring empty lines. Only `#nullable enable` is allowed, once as the first nonempty line. Both files must agree on its presence; `nullable` is `enable` or `unspecified`, never an inferred setting.
- Require at least one unique printable, unpadded declaration. Accept dotted ASCII identifiers such as `N.C`, or a dotted member with optional `(parameters)` followed by ` -> ` and a result. A member can start with one of `static `, `abstract `, `virtual ` or `override `. Parameter and result text are opaque. Compare entire lines exactly, including names, spaces and nullability marks.
- No generic declaration names, comments, `*REMOVED*`, leading `~`, other directives or multiline declarations. This checks line shape, not C# syntax. For unsupported rows, use complete canonical JSON exports instead of deleting rows.

Expect `Trail.Grid.Tile.Cost(int steps) -> int` removed, the `long` form and `Trail.Grid.Tile.Name.get -> string!` added, and two unchanged lines. Check that the nullable directive is not counted as a declaration. Invalid text gives exit `2` on stderr only.

## Worked JSON release check

Expect these fields alongside the assembly, target and profile:

```json
{
  "removed": ["method instance System.Int32 Trail.Grid.Tile::Cost(System.Int32)"],
  "added": [
    "method instance System.Int64 Trail.Grid.Tile::Cost(System.Int32)",
    "property instance System.String Trail.Grid.Tile::Name {get;}"
  ],
  "unchanged_count": 2
}
```

Verify the rows by hand. The type and zero-argument `Cost()` remain. The former one-argument contract is gone; the new signature returns `Int64`, not `Int32`. Report the possible pairing separately from the observed removal and addition. A previously compiled client expecting the old signature needs review. The property is another addition, not evidence of a rename.

Check `3 = 1 + 2` old rows and `4 = 2 + 2` new rows. Reverse the input order: `removed` and `added` must swap. Compare an export with itself: expect two empty lists and its complete row count unchanged.

## Deliverable and limits

Return the command and direction, export profile, target, exact removed and added rows, stable count and any likely caller impact. Flag removals for contract review. Additions can also affect overload resolution; do not automatically declare them safe.

**When you cannot tell:** if both exports omit optional parameter defaults, equal signatures cannot rule out a changed default. Request a profile including the defaults and a separate same-target compatibility report. An empty diff proves only set equality, not behavioral, source or binary compatibility.

Check [Microsoft's .NET library change rules](https://learn.microsoft.com/en-us/dotnet/core/compatibility/library-change-rules) for impact and [ECMA-335, Partition II](https://ecma-international.org/publications-and-standards/standards/ecma-335/) for metadata signatures. Do not treat the sample string syntax as ECMA encoding.
