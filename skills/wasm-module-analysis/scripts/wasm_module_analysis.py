"""Compare normalized core WebAssembly function tables without loading a module."""

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn, TypedDict

VALUE_TYPES = {"i32", "i64", "f32", "f64", "v128", "funcref", "externref"}


class TableError(ValueError):
    """The supplied text is not an unambiguous function table export."""


class Resolution(TypedDict):
    """Follow an export through the function and type index spaces."""

    func: int
    type: int
    signature: str


@dataclass(frozen=True)
class Interface:
    """Retain signatures and the original indices for audit."""

    imports: dict[tuple[str, str], list[str]]
    exports: dict[str, Resolution]


def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject repeated keys even in nested JSON records."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise TableError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def reject_constant(token: str) -> NoReturn:
    """Reject nonstandard JSON numeric constants."""
    raise TableError(f"non-finite JSON number {token!r}")


def record(value: object, fields: set[str], where: str) -> dict[str, object]:
    """Reject non-function or partial records rather than guessing the kind."""
    if not isinstance(value, dict) or value.keys() != fields:
        raise TableError(f"{where} needs exactly {', '.join(sorted(fields))}")
    return value


def array(value: object, where: str) -> list[object]:
    """Require an ordered array, not a string or object."""
    if not isinstance(value, list):
        raise TableError(f"{where} must be an array")
    return value


def vector(value: object, where: str) -> str:
    """Render a checked parameter or result vector without reordering it."""
    types: list[str] = []
    for item in array(value, where):
        if not isinstance(item, str) or item not in VALUE_TYPES:
            raise TableError(f"{where}: unsupported value type {item!r}")
        types.append(item)
    return f"({','.join(types)})"


def name(value: object, where: str) -> str:
    """Keep even empty names; only require valid Unicode strings."""
    if not isinstance(value, str):
        raise TableError(f"{where} must be a string")
    value.encode("utf-8")
    return value


def index(value: object, count: int, where: str) -> int:
    """Refuse negative indices, booleans and references outside the table."""
    if type(value) is not int or not 0 <= value < count:
        raise TableError(f"{where} must be an integer index in [0, {count})")
    return value


def resolve(doc: object) -> Interface:
    """Resolve types, imported functions, defined functions and finally exports."""
    data = record(doc, {"types", "imports", "functions", "exports"}, "document")
    signatures: list[str] = []
    for i, value in enumerate(array(data["types"], "types")):
        where = f"types[{i}]"
        row = record(value, {"params", "results"}, where)
        params = vector(row["params"], f"{where}.params")
        results = vector(row["results"], f"{where}.results")
        signatures.append(f"{params}->{results}")

    # The function section omits imported functions; exports index both groups.
    function_types: list[int] = []
    imports: dict[tuple[str, str], list[str]] = {}
    for i, value in enumerate(array(data["imports"], "imports")):
        where = f"imports[{i}]"
        row = record(value, {"module", "name", "type"}, where)
        module = name(row["module"], f"{where}.module")
        field = name(row["name"], f"{where}.name")
        slot = index(row["type"], len(signatures), f"{where}.type")
        function_types.append(slot)
        imports.setdefault((module, field), []).append(signatures[slot])
    for i, value in enumerate(array(data["functions"], "functions")):
        function_types.append(index(value, len(signatures), f"functions[{i}]"))

    exports: dict[str, Resolution] = {}
    for i, value in enumerate(array(data["exports"], "exports")):
        where = f"exports[{i}]"
        row = record(value, {"name", "func"}, where)
        field = name(row["name"], f"{where}.name")
        if field in exports:
            raise TableError(f"{where}: duplicate export name {field!r}")
        func = index(row["func"], len(function_types), f"{where}.func")
        slot = function_types[func]
        exports[field] = {"func": func, "type": slot, "signature": signatures[slot]}
    return Interface(imports, exports)


def load(path: Path) -> Interface:
    """Validate one UTF-8 JSON export with file-specific diagnostics."""
    try:
        with path.open(encoding="utf-8-sig") as source:
            data = json.load(
                source, object_pairs_hook=unique, parse_constant=reject_constant
            )
        return resolve(data)
    except (OSError, ValueError, RecursionError) as exc:
        raise TableError(f"{path}: {exc}") from exc


def compare(before: Interface, after: Interface) -> dict[str, object]:
    """Compare import signature multisets and named export signatures, not slots."""
    imports = []
    for key in sorted(before.imports.keys() | after.imports.keys()):
        old = sorted(before.imports.get(key, []))
        new = sorted(after.imports.get(key, []))
        if old != new:
            imports.append(
                {"module": key[0], "name": key[1], "before": old, "after": new}
            )
    exports = []
    for key_name in sorted(before.exports.keys() | after.exports.keys()):
        change = {"name": key_name}
        if key_name in before.exports:
            change["before"] = before.exports[key_name]["signature"]
        if key_name in after.exports:
            change["after"] = after.exports[key_name]["signature"]
        if change.get("before") != change.get("after"):
            exports.append(change)
    return {
        "imports": imports,
        "exports": exports,
        "resolved": {"before": before.exports, "after": after.exports},
    }


def main() -> None:
    """Emit one complete report or exit 2 without writing a partial diff."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    try:
        report = compare(load(args.before), load(args.after))
        print(json.dumps(report, indent=2, allow_nan=False, sort_keys=True))
    except TableError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
