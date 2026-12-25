"""Find shared logical game paths in local JSON mod manifests, without opening assets."""

import argparse
import json
from bisect import bisect_left
from pathlib import Path


def unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Prevent a second files or priority field from silently replacing the first."""
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate JSON key in manifest")
    return data


def game_path(raw: str, ignore_case: bool) -> str:
    """Normalize a virtual file name independently of the host filesystem."""
    if any(marker in raw for marker in "*?["):
        raise ValueError(f"files must list literal paths, not glob patterns: {raw!r}")
    parts = raw.replace("\\", "/").split("/")
    if (
        not parts[0]
        or parts[-1] in ("", ".")
        or ".." in parts
        or ":" in raw
        or not raw.isprintable()
        or any(part != part.strip() for part in parts)
    ):
        raise ValueError(f"files must contain relative game file paths, got {raw!r}")
    name = "/".join(part for part in parts if part not in ("", "."))
    return name.casefold() if ignore_case else name


def read_manifest(
    path: Path, ignore_case: bool
) -> tuple[str, int | None, dict[str, set[str]]]:
    """Read one mod and keep the original spellings of each distinct path."""
    if not path.is_file():
        raise ValueError("expected a local manifest file")
    data = json.loads(
        path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys
    )
    if not isinstance(data, dict) or data.keys() - {"mod", "files", "priority"}:
        raise ValueError(
            "expected a manifest object with mod, files and optional priority"
        )
    mod, files, priority = data.get("mod"), data.get("files"), data.get("priority")
    if not isinstance(mod, str) or not mod.strip() or not mod.isprintable():
        raise ValueError("mod must be a non-blank string")
    if priority is not None and type(priority) is not int:
        raise ValueError("priority must be an integer or null")
    if (
        not isinstance(files, list)
        or not files
        or not all(isinstance(f, str) for f in files)
    ):
        raise ValueError("files must be a non-empty list of path strings")
    names: dict[str, set[str]] = {}
    for raw in files:
        names.setdefault(game_path(raw, ignore_case), set()).add(raw)
    return mod.strip(), priority, names


def resolve(ranks: dict[str, int | None], rule: str | None) -> tuple[str | None, str]:
    """Return a predicted winner only when the supplied rule is decisive."""
    if rule is None:
        return None, "rule_unknown"
    known = {mod: rank for mod, rank in ranks.items() if rank is not None}
    if len(known) != len(ranks):
        return None, "missing_priority"
    best = max(known.values()) if rule == "higher" else min(known.values())
    winners = [mod for mod, rank in known.items() if rank == best]
    if len(winners) > 1:
        return None, "tie"
    return winners[0], "unique_priority"


def structural_conflicts(
    index: dict[str, dict[str, list[str]]],
) -> list[dict[str, object]]:
    """A file can't also be a directory on a hierarchical mount."""
    names = sorted(index)
    conflicts = []
    for name in names:
        prefix = name + "/"
        pos = bisect_left(names, prefix)
        children = {}
        while pos < len(names) and names[pos].startswith(prefix):
            child = names[pos]
            children[child] = sorted(index[child])
            pos += 1
        if children:
            conflicts.append({
                "path": name,
                "file_providers": sorted(index[name]),
                "descendants": children,
            })
    return conflicts


def compare(
    paths: list[Path], ignore_case: bool, rule: str | None, hierarchical: bool = False
) -> dict[str, object]:
    """Index by virtual path, counting each mod at most once per path."""
    priorities: dict[str, int | None] = {}
    index: dict[str, dict[str, list[str]]] = {}
    for path in paths:
        try:
            mod, priority, names = read_manifest(path, ignore_case)
        except (ValueError, OSError, RecursionError) as exc:
            raise ValueError(f"{path}: {exc}") from exc
        if mod in priorities:
            raise ValueError(f"{path}: duplicate mod ID {mod!r}")
        priorities[mod] = priority
        for name, aliases in names.items():
            index.setdefault(name, {})[mod] = sorted(aliases)

    conflicts = []
    shared = sorted(name for name, mods in index.items() if len(mods) > 1)
    for name in shared:
        providers = index[name]
        winner, reason = resolve({m: priorities[m] for m in providers}, rule)
        conflicts.append(
            {"path": name, "providers": providers, "winner": winner, "reason": reason}
        )
    report: dict[str, object] = {
        "case_sensitive": not ignore_case,
        "priority_rule": rule,
        "priorities": priorities,
        "unique_paths": len(index),
        "conflicts": conflicts,
    }
    if hierarchical:
        report["structural_conflicts"] = structural_conflicts(index)
    return report


def main() -> None:
    """Print one JSON report, or fail before emitting a partial result."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("manifests", nargs="+", type=Path, help="one JSON file per mod")
    parser.add_argument(
        "--ignore-case", action="store_true", help="case-fold game paths"
    )
    parser.add_argument(
        "--priority", choices=("higher", "lower"), help="which rank wins"
    )
    parser.add_argument(
        "--hierarchical", action="store_true", help="report file/directory collisions"
    )
    args = parser.parse_args()
    if len(args.manifests) < 2:
        parser.error("provide at least two mod manifests")
    try:
        report = compare(args.manifests, args.ignore_case, args.priority, args.hierarchical)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
