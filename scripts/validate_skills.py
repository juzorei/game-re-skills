"""Check skill content and keep installation, documentation and issue forms in sync."""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
LINK_RE = re.compile(r"\]\(((?:references|templates|assets|scripts)/[^)#\s]+)")
SCOPE_LINE = "Don't help bypass or hide from anti-cheat"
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


def frontmatter(text: str) -> dict | None:
    text = text.replace("\r\n", "\n")
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---\n", 4)
    if end < 0:
        return None
    try:
        data = yaml.safe_load(text[4:end])
    except yaml.YAMLError as exc:
        raise ValueError(f"frontmatter isn't valid YAML: {exc}") from None
    return data if isinstance(data, dict) else None


def check(skill_dir: Path) -> list[str]:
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
    if SCOPE_LINE not in text:
        errors.append(f"{skill_dir.name}: scope section is missing")
    lines = text.count("\n") + 1
    if lines > MAX_LINES:
        errors.append(f"{skill_dir.name}: SKILL.md is {lines} lines (max {MAX_LINES}); move detail to references/")
    for md in skill_dir.rglob("*.md"):
        for target in LINK_RE.findall(md.read_text(encoding="utf-8")):
            if not (md.parent / target).exists() and not (skill_dir / target).exists():
                errors.append(f"{skill_dir.name}: {md.relative_to(skill_dir)} links to missing {target}")
    return errors


def catalog_entries(source: str) -> list[str]:
    text = (ROOT / source).read_text(encoding="utf-8")
    if source == MARKETPLACE:
        plugins = json.loads(text)["plugins"]
        plugin, = [p for p in plugins if p["name"] == "game-re-skills"]
        entries = plugin["skills"]
    elif source == CORRECTION_FORM:
        fields = yaml.safe_load(text)["body"]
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
        except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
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
    errors = [e for d in skill_dirs for e in check(d)]
    errors.extend(check_catalogs({d.name for d in skill_dirs}))
    for error in errors:
        print(f"error: {error}")
    print(f"{len(skill_dirs)} skills checked, {len(errors)} problems")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
