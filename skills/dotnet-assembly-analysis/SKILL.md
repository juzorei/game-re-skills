---
name: dotnet-assembly-analysis
description: Trace declared base types and assembly references in metadata from one of your own local .NET builds. Use for "which class does this plugin type extend?", "which assembly defines the declared base?" or "is the requested managed dependency in our package?" Distinguish local definitions, external references and unresolved type specifications. Not for executing assemblies, reading IL bodies, native imports or diffing public API releases.
---

# Follow managed type references without loading an assembly

## Scope
Use this for single-player or offline games, modding, interoperability, and private servers the user runs. Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; say so plainly and offer the offline part if there is one.

Inspect only metadata from the user's own local .NET builds and their package manifests. Never execute a target, call `Assembly.Load`, instantiate attributes, invoke members, inspect method bodies or runtime memory, or work around protections, DRM or licensing. Do not fetch or install missing dependencies.

## Establish the metadata boundary

Prefer a table export from the build pipeline. For a trusted local artifact, an existing metadata-only reader can use `PEReader.HasMetadata`, then `GetMetadataReader()` and `MetadataReader.IsAssembly`. A PE extension does not establish CLI metadata, and a metadata-bearing module need not have an assembly manifest. If those checks fail, request an assembly metadata export. Do not switch to runtime reflection.

Record the release, target framework and module containing each row. Use `Assembly` and `AssemblyRef` identities from the manifests, not DLL names. Normalize each identity as `[simple name, assembly version, culture, public key token]` using the same exporter for both inventories. Use `neutral` for no culture and `null` for an absent token in this example. Do not compare a full public key blob directly to a token. Package and assembly versions are distinct.

## Trace one immediate base at a time

1. Within the selected module, find the target `TypeDef` by namespace, enclosing type chain, exact metadata name and generic arity. If the supplied projection cannot distinguish candidates, ask for the module-local row ID rather than picking the first match. Read its `Extends` handle (`TypeDefinition.BaseType`). A nil handle means no declared class base, not a missing dependency. Implemented interfaces live in `InterfaceImpl`, not `Extends`.
2. A `TypeDef` handle refers to a definition in the same module. Record that immediate base before following another hop. Row numbers are scoped to this module; never join rows from different builds by number.
3. A `TypeRef` has a `ResolutionScope`. Follow an enclosing `TypeRef` for nested types until the owning scope is known. Resolve `AssemblyRef` to the requested identity; distinguish `Module` and `ModuleRef` from external assemblies. Stop at missing or cyclic links. A reference is not proof of the final defining assembly: forwarding may require more metadata.
4. A `TypeSpec` requires its signature, for example for a constructed generic base. Use a supplied metadata signature projection or mark it unresolved. Do not substitute a type with a similar name.
5. Compare each **direct** `AssemblyRef` to the complete package inventory for that target. Separate exact identities, same-name identity conflicts, absent package requirements and framework-provided references awaiting independent confirmation. An assembly match does not verify that the referenced type still exists or that the runtime will bind it.

## Paper exercise and controls

Open the [synthetic metadata projection](assets/metadata.json) as JSON. It omits unrelated rows and uses table-local labels, not executable metadata. Assume the package must provide all non-framework references in this fixture. Fill the [base-type table](templates/base-types.csv) with one row per listed definition.

| Type | Immediate evidence | Conclusion |
| --- | --- | --- |
| `Editor.Project` | `TypeRef:1` via `AssemblyRef:1` | Declares `System.Object`; framework policy applies, target installation unverified. |
| `Editor.Level` | `TypeDef:2` | Immediate base is local `Editor.Project`, not its ancestor `System.Object`. |
| `Editor.Layer` | `TypeRef:2` via `AssemblyRef:2` | `Trail.Core.Node`; requested `Trail.Core` identity appears in the package. |
| `Editor.Polygon` | `TypeRef:3` via `AssemblyRef:3` | `Trail.Shapes.Shape`; requests `2.0.0.0`, but only `1.0.0.0` is listed. |
| `Editor.Pen` | `TypeRef:4` via `AssemblyRef:4` | `Trail.Brush.Stroke`; no `Trail.Brush` package entry. |
| `Editor.Palette` | `TypeSpec:1` | Signature omitted. Cannot determine the constructed base or its arguments. |

Check that six declared types yield six rows, while the **four** references classify as one exact match, one version conflict, one absent and one framework-unverified. On paper add the exact requested `Trail.Brush` identity: only the absent reference should move to matched. `TypeSpec:1` remains unresolved.

## Deliverable and primary sources

Return the assembly and target, the immediate-base table, separate dependency counts, exact conflicting identities and missing evidence. Ask for the omitted `TypeSpec` projection, a target framework reference inventory or a matching manifest as appropriate. Do not turn a package gap into a certain runtime exception.

Use [ECMA-335 Partition II, metadata tables and signatures](https://ecma-international.org/publications-and-standards/standards/ecma-335/), Microsoft's [MetadataReader](https://learn.microsoft.com/en-us/dotnet/api/system.reflection.metadata.metadatareader) and [TypeDefinition.BaseType](https://learn.microsoft.com/en-us/dotnet/api/system.reflection.metadata.typedefinition.basetype) for handle meanings.
