"""Test the offline routing check separately from model or client execution."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).with_name("evaluate_routing.py")


def run_cli(cwd, *args):
    return subprocess.run(
        [sys.executable, "-I", "-B", SCRIPT, *args], cwd=cwd,
        capture_output=True, timeout=15,
    )


def test_blind_deck_is_stable_and_hides_labels(tmp_path):
    assert SCRIPT.exists()
    first = run_cli(tmp_path)
    second = run_cli(tmp_path)
    assert first.returncode == 0 and not first.stderr
    assert first.stdout == second.stdout
    assert any("а" <= c <= "я" for c in first.stdout.decode("utf-8"))
    deck = json.loads(first.stdout)
    assert all(set(case) == {"id", "query", "choice"} and case["choice"] == "" for case in deck)
    assert len({case["id"] for case in deck}) == len(deck) >= 3
    assert list(tmp_path.iterdir()) == []
    empty = tmp_path / "blank.json"
    empty.write_bytes(first.stdout)
    result = run_cli(tmp_path, empty)
    assert result.returncode == 2 and not result.stdout


def test_string_label_is_not_a_boolean(tmp_path):
    tool = tmp_path / "scripts" / SCRIPT.name
    tool.parent.mkdir()
    tool.write_bytes(SCRIPT.read_bytes())
    validator = SCRIPT.with_name('validate_skills.py')
    tool.with_name(validator.name).write_bytes(validator.read_bytes())
    path = tmp_path / "skills" / "example" / "evals" / "queries.json"
    path.parent.mkdir(parents=True)
    (path.parents[1] / "SKILL.md").touch()
    path.write_text('[{"query":"Q", "should_trigger":"false"}]', encoding="utf-8")
    result = subprocess.run([sys.executable, "-I", "-B", tool], capture_output=True, timeout=10)
    assert result.returncode == 2 and not result.stdout
    assert b"Traceback" not in result.stderr


def test_choice_field_cannot_be_repeated(tmp_path):
    first = json.loads(run_cli(tmp_path).stdout)[0]
    path = tmp_path / "ambiguous.json"
    payload = json.dumps([dict(first, choice=None)])
    path.write_text(payload.replace('"choice":', '"choice":"replay-desync","choice":'), encoding="utf-8")
    result = run_cli(tmp_path, path)
    assert result.returncode == 2 and not result.stdout


@pytest.mark.parametrize("choice, avoided", [("replay-desync", 0), ("frame-time-regression", 1), (None, 1)])
def test_subset_scores_false_triggers_separately_from_missed_targets(tmp_path, choice, avoided):
    deck = json.loads(run_cli(tmp_path).stdout)
    labels = json.loads((SCRIPT.parents[1] / "skills/replay-desync/evals/queries.json").read_bytes())
    positives = [case["query"] for case in labels if case["should_trigger"]]
    negative = next(case["query"] for case in labels if not case["should_trigger"])
    cases = [next(row for row in deck if row["query"] == query) for query in [*positives[:2], negative]]
    cases[0]["choice"] = "replay-desync"
    cases[1]["choice"] = None
    cases[2]["choice"] = choice
    path = tmp_path / "choices.json"
    path.write_text(json.dumps(cases), encoding="utf-8")
    result = run_cli(tmp_path, path)
    assert result.returncode == 0 and not result.stderr
    report = json.loads(result.stdout)
    assert report["targets"] == {"correct": 1, "total": 2}
    assert report["near_misses"] == {"avoided": avoided, "total": 1}
    assert report["unscored"] == len(deck) - 3
    errors = [cases[1]["id"]] if avoided else [cases[1]["id"], cases[2]["id"]]
    assert [x["id"] for x in report["errors"]] == errors


@pytest.mark.parametrize("bad", ["unknown", "stale", "missing", "repeated", "empty", "nonstring"])
def test_invalid_choice_sets_produce_no_partial_score(tmp_path, bad):
    case = json.loads(run_cli(tmp_path).stdout)[0]
    case["choice"] = None
    answers = [case]
    if bad == "unknown":
        case["choice"] = "no-such-skill"
    elif bad == "stale":
        case["query"] += "?"
    elif bad == "missing":
        del case["choice"]
    elif bad == "repeated":
        answers.append(case)
    elif bad == "nonstring":
        case["choice"] = []
    else:
        answers = []
    path = tmp_path / "answer.json"
    path.write_text(json.dumps(answers), encoding="utf-8")
    result = run_cli(tmp_path, path)
    assert result.returncode == 2 and not result.stdout
    assert b"Traceback" not in result.stderr
