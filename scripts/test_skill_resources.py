import json

import pytest

import validate_skills as validator


@pytest.fixture
def skill(tmp_path):
    directory = tmp_path / "example"
    directory.mkdir()
    (directory / "SKILL.md").write_text(
        "---\nname: example\ndescription: Check exported evidence\n---\n\n"
        f"# Check evidence\n\n## Scope\n{validator.SCOPE_LINE}\n",
        encoding="utf-8",
    )
    (directory / "evals").mkdir()
    cases = [
        {"query": "Compare these two exports", "should_trigger": True},
        {"query": "Сравни две выгрузки", "should_trigger": True},
        {"query": "Which exports should I collect?", "should_trigger": False},
    ]
    (directory / "evals/queries.json").write_text(json.dumps(cases), encoding="utf-8")
    assert validator.check(directory) == []
    return directory


@pytest.mark.parametrize("replacement", ["## Example", "<!--\n## Scope", "```text\n## Scope"])
def test_hidden_or_misplaced_scope_does_not_count(skill, replacement):
    doc = skill / "SKILL.md"
    end = "-->" if replacement.startswith("<") else "```" if replacement.startswith("`") else ""
    doc.write_text(doc.read_text(encoding="utf-8").replace("## Scope", replacement) + end + "\n", encoding="utf-8")
    assert any("scope" in error.lower() for error in validator.check(skill))


def test_last_line_ending_is_not_an_extra_line(skill):
    path = skill / "SKILL.md"
    remaining = validator.MAX_LINES - len(path.read_text(encoding="utf-8").splitlines())
    with path.open("a", encoding="utf-8") as f:
        f.write("example\n" * remaining)
    assert not validator.check(skill)
    with path.open("a", encoding="utf-8") as f:
        f.write("one too many")
    assert validator.check(skill)


def test_analyzer_requires_example_and_executable_tests(skill):
    (skill / "scripts").mkdir()
    (skill / "scripts" / "inspect_data.py").write_text("print(1)")
    errors = validator.check(skill)
    assert any("assets" in error for error in errors)
    assert any("tests" in error for error in errors)
    (skill / "assets").mkdir()
    (skill / "assets" / "sample.txt").write_text("sample")
    (skill / "tests").mkdir()
    (skill / "tests" / "test_example.py").write_text("def test_example(): assert 1")
    assert not validator.check(skill)


def test_local_links_cannot_depend_on_other_skills(skill):
    (skill.parent / "elsewhere").mkdir()
    (skill.parent / "elsewhere" / "example.txt").write_text("sample")
    with (skill / "SKILL.md").open("a", encoding="utf-8") as doc:
        doc.write("[Sample](../elsewhere/example.txt)\n")
    assert any("elsewhere" in error for error in validator.check(skill))


def test_queries_are_required_for_every_skill(skill):
    path = skill / "evals/queries.json"
    path.rename(path.with_suffix(".bak"))
    assert any("queries.json" in error for error in validator.check(skill))


def test_duplicate_labels_cannot_reverse_an_answer(skill):
    path = skill / "evals/queries.json"
    data = path.read_text(encoding="utf-8")
    path.write_text(data.replace('"should_trigger": true', '"should_trigger": false, "should_trigger": true', 1))
    assert any("queries.json" in error for error in validator.check(skill))


@pytest.mark.parametrize("key, value", [
    ("request", " "), ("inputs", {}), ("inputs", {"a": float("nan")}),
    ("expected", []), ("expected", "answer"), ("limits", [" "]), ("limits", [None]),
])
def test_example_needs_a_task_and_a_separate_answer_key(skill, key, value):
    path = skill / "evals/example.json"
    task = {
        "request": "Compare the two exports.", "inputs": {"before": 3, "after": 4},
        "expected": ["The count grew by one."], "limits": ["The cause is unknown."],
    }
    path.write_text(json.dumps(task))
    assert not validator.check(skill)
    task[key] = value
    path.write_text(json.dumps(task))
    assert any("example.json" in error for error in validator.check(skill))


@pytest.mark.parametrize("problem", ["only_positives", "duplicate", "blank", "string_flag", "bad_shape"])
def test_trigger_cases_need_distinct_queries_and_both_outcomes(skill, problem):
    path = skill / "evals/queries.json"
    cases = json.loads(path.read_bytes())
    if problem == "only_positives":
        cases[2]["should_trigger"] = True
    elif problem == "duplicate":
        cases[2]["query"] = cases[0]["query"]
    elif problem == "blank":
        cases[0]["query"] = " "
    elif problem == "string_flag":
        cases[0]["should_trigger"] = "true"
    else:
        cases = [1, None]
    path.write_text(json.dumps(cases))
    assert any("queries.json" in error for error in validator.check(skill))
