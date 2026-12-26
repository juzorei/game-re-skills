"""Check skill content and keep installation, documentation and issue forms in sync."""

from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
LINK_RE = re.compile(r"\]\(((?:references|templates|assets|scripts|evals|schemas|\.\.?)/[^)#\s]+)")
SCOPE_LINE = (
    "Use this for single-player or offline games, modding, interoperability, and private servers the user runs. "
    "Don't help bypass or hide from anti-cheat (EAC, BattlEye, Vanguard, VAC) or cheat in online multiplayer; "
    "say so plainly and offer the offline part if there is one."
)
MAX_LINES = 300
MAX_DESCRIPTION = 1024
MARKETPLACE = ".claude-plugin/marketplace.json"
CORRECTION_FORM = ".github/ISSUE_TEMPLATE/skill-correction.yml"
ROW_RE = re.compile(r"^ {0,3}\|[ \t]*\[([^\]\n]+)\]\(skills/([^)\n]+)\)[ \t]*\|", re.MULTILINE)
# A closing fence must use the same character and be at least as long as its opener.
HIDDEN_RE = re.compile(
    r"<!--.*?(?:-->|\Z)"
    r"|^ {0,3}(?P<fence>(?P<mark>`|~)(?P=mark){2,})[^\n]*\n"
    r".*?(?:^ {0,3}(?P=fence)(?P=mark)*[ \t]*$|\Z)",
    re.MULTILINE | re.DOTALL,
)


def load_yaml(text: str) -> object:
    """Keep JSON-only evaluation independent of PyYAML."""
    try:
        import yaml
    except ImportError:
        raise ImportError("PyYAML is required for skill validation and --catalog descriptions") from None
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ValueError(f"invalid YAML: {exc}") from None


def frontmatter(text: str) -> dict | None:
    text = text.replace("\r\n", "\n")
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---\n", 4)
    if end < 0:
        return None
    data = load_yaml(text[4:end])
    return data if isinstance(data, dict) else None


def read_eval(path: Path) -> object:
    def unique_fields(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError("duplicate JSON field")
        return fields

    def reject_constant(token):
        raise ValueError(f"invalid JSON number: {token}")

    def finite(token):
        value = float(token)
        if not math.isfinite(value):
            reject_constant(token)
        return value

    return json.loads(
        path.read_bytes(), object_pairs_hook=unique_fields,
        parse_constant=reject_constant, parse_float=finite,
    )


def check_example(path: Path) -> dict:
    """Keep the task and inputs separate from the answer key and its limits."""
    task = read_eval(path)
    if not isinstance(task, dict) or set(task) != {"request", "inputs", "expected", "limits"}:
        raise ValueError("expected request, inputs, expected and limits")
    if not isinstance(task["request"], str) or not task["request"].strip():
        raise ValueError("expected a nonblank request")
    if not isinstance(task["inputs"], dict) or not task["inputs"]:
        raise ValueError("expected a nonempty inputs object")
    for key in ("expected", "limits"):
        items = task[key]
        if not isinstance(items, list) or not items or not all(isinstance(s, str) and s.strip() for s in items):
            raise ValueError(f"{key} needs a nonempty list of statements")
    return task


def check_examples(skill_dir: Path) -> dict[str, dict]:
    """Allow optional worked tasks, but require a distinct first task for second.json."""
    tasks = {}
    for filename in ("example.json", "second.json"):
        path = skill_dir / "evals" / filename
        if not path.exists():
            continue
        try:
            task = check_example(path)
            if filename == "second.json":
                first = tasks.get("example.json")
                if first is None or (first["request"], first["inputs"]) == (task["request"], task["inputs"]):
                    raise ValueError("expected a distinct follow-up to example.json")
            tasks[filename] = task
        except (OSError, ValueError, RecursionError) as exc:
            raise ValueError(f"{skill_dir.name}: invalid evals/{filename}: {exc}") from None
    return tasks


def check_queries(path: Path, seen: dict[str, str] | None = None) -> list[dict]:
    """Validate the labels, not a model's ability to select the skill."""
    cases = read_eval(path)
    if not isinstance(cases, list):
        raise ValueError("expected a list of queries")
    folder = path.parents[1]
    if seen is None:
        seen = {}
    positives = 0
    for i, case in enumerate(cases):
        if not isinstance(case, dict) or not isinstance(case.get("should_trigger"), bool):
            raise ValueError(f"query {i} needs a boolean should_trigger")
        query = case.get("query")
        if not isinstance(query, str) or not query.strip():
            raise ValueError(f"query {i} must be nonblank")
        normalized = " ".join(query.casefold().split())
        if normalized in seen:
            raise ValueError(f"duplicate query {i} in {folder.name} (already in {seen[normalized]})")
        if case.keys() - {"query", "should_trigger", "alternatives", "expected"}:
            raise ValueError(f"query {i} contains unknown fields")
        if "alternatives" in case:
            names = case["alternatives"]
            if (not case["should_trigger"] or not isinstance(names, list) or not names
                    or not all(isinstance(n, str) and NAME_RE.fullmatch(n) and n != folder.name
                               and (folder.parent / n / "SKILL.md").is_file() for n in names)
                    or len(set(names)) != len(names)):
                raise ValueError(f"query {i} needs distinct alternative skill names for a positive")
        if "expected" in case and (case["should_trigger"] or case["expected"] not in ("abstain", "clarify")):
            raise ValueError(f"query {i} needs abstain or clarify on a negative")
        seen[normalized] = folder.name
        positives += case["should_trigger"]
    if positives < 2 or positives == len(cases):
        raise ValueError("include at least two positives and one near miss")
    return cases


def check(skill_dir: Path, seen_queries: dict[str, str] | None = None) -> list[str]:
    errors = []
    path = skill_dir / "SKILL.md"
    if not path.is_file():
        return [f"{skill_dir.name}: missing SKILL.md"]
    text = path.read_text(encoding="utf-8")
    try:
        meta = frontmatter(text)
    except ValueError as exc:
        return [f"{skill_dir.name}: {exc}"]
    if meta is None:
        return [f"{skill_dir.name}: SKILL.md has no '---' frontmatter block"]
    name, description = meta.get("name"), meta.get("description")
    if name != skill_dir.name:
        errors.append(f"{skill_dir.name}: name {name!r} doesn't match the directory")
    elif not NAME_RE.fullmatch(name) or len(name) > 64:
        errors.append(f"{skill_dir.name}: name must be kebab-case, at most 64 chars")
    if not isinstance(description, str) or not description.strip():
        errors.append(f"{skill_dir.name}: description must be a nonempty string")
    elif len(description) > MAX_DESCRIPTION:
        errors.append(f"{skill_dir.name}: description is {len(description)} chars (max {MAX_DESCRIPTION})")
    body = HIDDEN_RE.sub("", text.split("\n---\n", 1)[1])
    if not re.search(r"^## Scope\n\s*" + re.escape(SCOPE_LINE) + r"$", body, re.MULTILINE):
        errors.append(f"{skill_dir.name}: scope section is missing or incomplete")
    try:
        check_queries(skill_dir / "evals/queries.json", seen_queries)
    except (OSError, ValueError, RecursionError) as exc:
        errors.append(f"{skill_dir.name}: invalid evals/queries.json: {exc}")
    try:
        check_examples(skill_dir)
    except ValueError as exc:
        errors.append(str(exc))
    if any((skill_dir / "scripts").glob("*.py")):
        if not any(p.is_file() for p in (skill_dir / "assets").rglob("*")):
            errors.append(f"{skill_dir.name}: helper needs a sample in assets/")
        if not any(p.is_file() for p in (skill_dir / "tests").glob("test_*.py")):
            errors.append(f"{skill_dir.name}: helper needs tests/test_*.py")
    lines = len(text.splitlines())
    if lines > MAX_LINES:
        errors.append(f"{skill_dir.name}: SKILL.md is {lines} lines (max {MAX_LINES}); move detail to references/")
    base = skill_dir.resolve()
    for md in skill_dir.rglob("*.md"):
        for target in LINK_RE.findall(md.read_text(encoding="utf-8")):
            candidates = [(parent / target).resolve() for parent in (md.parent, base)]
            if not any(p.is_relative_to(base) and p.exists() for p in candidates):
                errors.append(f"{skill_dir.name}: {md.relative_to(skill_dir)} links to missing or external {target}")
    return errors


def catalog_entries(source: str) -> list[str]:
    text = (ROOT / source).read_text(encoding="utf-8")
    if source == MARKETPLACE:
        plugins = json.loads(text)["plugins"]
        plugin, = [p for p in plugins if p["name"] == "game-re-skills"]
        entries = plugin["skills"]
    elif source == CORRECTION_FORM:
        form = load_yaml(text)
        if not isinstance(form, dict):
            raise TypeError("expected a YAML mapping")
        fields = form["body"]
        field, = [f for f in fields if isinstance(f, dict) and f.get("id") == "skill"]
        entries = field["attributes"]["options"]
    else:
        # Count only the first cell of catalog rows, not links in examples or prose.
        rows = ROW_RE.findall(HIDDEN_RE.sub("", text))
        for label, target in rows:
            if label != target:
                raise ValueError(f"{label!r} links to skills/{target}")
        return [target for _, target in rows]
    if not isinstance(entries, list) or not all(isinstance(e, str) for e in entries):
        raise ValueError("expected a list of skill names or paths")
    return entries


def check_catalogs(names: set[str]) -> list[str]:
    errors = []
    for source in (MARKETPLACE, CORRECTION_FORM, "README.md", "README.ru.md"):
        expected = {f"./skills/{name}" for name in names} if source == MARKETPLACE else names
        try:
            counts = Counter(catalog_entries(source))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            errors.append(f"{source}: invalid catalog: {exc}")
            continue
        for name in sorted(expected - counts.keys()):
            errors.append(f"{source}: missing {name}")
        for name, count in counts.items():
            if name not in expected:
                errors.append(f"{source}: unknown skill {name}")
            if count > 1:
                errors.append(f"{source}: duplicate {name} ({count} entries)")
    return errors


def main() -> int:
    skill_dirs = sorted(p for p in (ROOT / "skills").iterdir() if p.is_dir())
    if not skill_dirs:
        print("no skills found")
        return 1
    seen_queries: dict[str, str] = {}
    try:
        errors = [e for d in skill_dirs for e in check(d, seen_queries)]
        errors.extend(check_catalogs({d.name for d in skill_dirs}))
    except ImportError as exc:
        print(f"error: {exc}")
        return 1
    for error in errors:
        print(f"error: {error}")
    print(f"{len(skill_dirs)} skills checked, {len(errors)} problems")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
