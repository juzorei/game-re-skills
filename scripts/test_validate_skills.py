from pathlib import Path

import pytest

import validate_skills as validator


PLUGIN = ".claude-plugin/marketplace.json"
FORM = ".github/ISSUE_TEMPLATE/skill-correction.yml"
CATALOGS = [PLUGIN, FORM, "README.md", "README.ru.md"]


def write_skill(root: Path, name: str, description: str = "Compare two saves") -> None:
    directory = root / "skills" / name
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: {description}\n---\n\n"
        f"# Example\n\n## Scope\n{validator.SCOPE_LINE}\n",
        encoding="utf-8",
    )
    (directory / "evals").mkdir(exist_ok=True)
    (directory / "evals/queries.json").write_text(
        '[{"query":"Compare two saves","should_trigger":true},'
        '{"query":"Сравни сохранения","should_trigger":true},'
        '{"query":"Compare two replays","should_trigger":false}]',
        encoding="utf-8",
    )


@pytest.fixture
def catalog(tmp_path, monkeypatch):
    monkeypatch.setattr(validator, "ROOT", tmp_path)
    write_skill(tmp_path, "example")
    files = {
        PLUGIN: '{"plugins": [{"name": "game-re-skills", "skills": ["./skills/example"]}]}',
        FORM: 'body:\n  - id: other\n  - id: skill\n    attributes:\n      options: [example]\n',
        "README.md": "| [example](skills/example) | English |\n",
        "README.ru.md": "| [example](skills/example) | Пример |\n",
    }
    for path, text in files.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(text, encoding="utf-8")
    return tmp_path


def test_extra_readme_mention_is_not_a_second_catalog_entry(catalog):
    with (catalog / "README.md").open("a", encoding="utf-8") as f:
        f.write("Start with [example](skills/example).\n")
    assert validator.main() == 0


@pytest.mark.parametrize("field", ["null", "true", "12", "[example]", "'  '"])
def test_description_must_be_nonblank_text(catalog, field):
    write_skill(catalog, "example", description=field)
    assert validator.main() == 1


def test_number_does_not_count_as_string_name(catalog):
    write_skill(catalog, "123")
    assert validator.check(catalog / "skills/123")


def test_new_folder_must_be_registered_everywhere(catalog, capsys):
    write_skill(catalog, "another-skill")
    assert validator.main() == 1
    output = capsys.readouterr().out
    for path in CATALOGS:
        assert any(path in line and "another-skill" in line for line in output.splitlines())


@pytest.mark.parametrize("file", CATALOGS)
def test_stale_registration_names_its_source(catalog, file, capsys):
    path = catalog / file
    path.write_text(path.read_text(encoding="utf-8").replace("example", "old-skill"), encoding="utf-8")
    assert validator.main() == 1
    output = capsys.readouterr().out
    assert file in output and "old-skill" in output and "example" in output


@pytest.mark.parametrize("file", CATALOGS)
def test_duplicate_registrations_are_not_hidden_by_sets(catalog, file, capsys):
    path = catalog / file
    text = path.read_text(encoding="utf-8")
    if file == PLUGIN:
        text = text.replace('"./skills/example"', '"./skills/example", "./skills/example"')
    elif file == FORM:
        text = text.replace("[example]", "[example, example]")
    else:
        text += text
    path.write_text(text, encoding="utf-8")
    assert validator.main() == 1
    output = capsys.readouterr().out
    assert file in output and "duplicate" in output and "example" in output


@pytest.mark.parametrize("file", [PLUGIN, FORM])
def test_invalid_catalog_fails_with_its_path(catalog, file, capsys):
    (catalog / file).write_text("[", encoding="utf-8")
    assert validator.main() == 1
    assert file in capsys.readouterr().out


@pytest.mark.parametrize("start, end", [("<!--", "-->"), ("```md", "```"), ("~~~", "~~~~")])
def test_hidden_readme_rows_do_not_register_a_skill(catalog, start, end, capsys):
    path = catalog / "README.md"
    row = path.read_text(encoding="utf-8")
    path.write_text(f"{start}\n{row}{end}\n", encoding="utf-8")
    assert validator.main() == 1
    assert "README.md: missing example" in capsys.readouterr().out


def test_readme_example_does_not_duplicate_a_visible_row(catalog):
    path = catalog / "README.ru.md"
    row = path.read_text(encoding="utf-8")
    path.write_text(f"````markdown\n```\n{row}`````\n\n{row}", encoding="utf-8")
    assert validator.main() == 0


def test_readme_label_cannot_point_to_a_different_skill(catalog):
    (catalog / "README.md").write_text("| [other](skills/example) | Wrong label |\n", encoding="utf-8")
    assert validator.main() == 1
