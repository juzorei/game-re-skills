"""Verify blind splits, acceptable alternatives, and human-reviewed answers."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).with_name('evaluate_routing.py')


def invoke(script, *args, invalid=False):
    result = subprocess.run([sys.executable, '-I', '-B', script, *args], capture_output=True, timeout=25)
    if invalid:
        assert result.returncode == 2 and not result.stdout and b'Traceback' not in result.stderr
        return
    assert result.returncode == 0 and not result.stderr, result.stderr
    return json.loads(result.stdout)


@pytest.fixture
def catalog(tmp_path):
    script = tmp_path / 'scripts' / SCRIPT.name
    script.parent.mkdir()
    script.write_bytes(SCRIPT.read_bytes())
    validator = SCRIPT.with_name('validate_skills.py')
    script.with_name(validator.name).write_bytes(validator.read_bytes())
    for name in ['first', 'other']:
        path = tmp_path / 'skills' / name / 'evals'
        path.mkdir(parents=True)
        (path.parent / 'SKILL.md').write_text(f'---\nname: {name}\ndescription: Details about {name}\n---\n')
        queries = [{'query': name + str(i), 'should_trigger': i < 6} for i in range(10)]
        queries[1]['alternatives'] = ['other' if name == 'first' else 'first']
        queries[8]['expected'] = 'clarify'
        queries[9]['expected'] = 'abstain'
        (path / 'queries.json').write_text(json.dumps(queries))
        task = {'request': 'Measure.', 'inputs': {'x': 2}, 'expected': ['Result: 4'], 'limits': ['No extrapolation.']}
        (path / 'example.json').write_text(json.dumps(task))
    return script


def test_reproducible_stratified_holdout_and_repeated_runs(catalog):
    full = invoke(catalog)
    train = invoke(catalog, '--split', 'train')
    valid = invoke(catalog, '--split', 'validation')
    assert len(train) == 12 and len(valid) == 8
    assert sorted(train + valid, key=lambda q: q['id']) == full
    trials = invoke(catalog, '--split', 'validation', '--runs', '3')
    assert len(trials) == 24 and len({row['id'] for row in trials}) == 24
    assert {row['run'] for row in trials} == {1, 2, 3}
    assert all(set(q) == {'query', 'id', 'choice', 'run'} for q in trials)
    path = catalog.parent / 'trials.json'
    path.write_text(json.dumps([dict(q, choice=None) for q in trials]))
    score = invoke(catalog, path, '--split', 'validation', '--runs', '3')
    assert score['unscored'] == 0 and score['targets']['correct'] == 0
    assert [item['targets']['total'] for item in score['runs']] == [4, 4, 4]
    invoke(catalog, path, '--split', 'train', '--runs', '3', invalid=True)


def test_abstention_is_not_a_clarification_or_a_valid_alternative(catalog):
    cases = {q['query']: q for q in invoke(catalog)}
    decisions = [('first1', 'other'), ('first8', 'clarify'), ('first9', None),
                 ('other8', None), ('other9', 'first')]
    path = catalog.parent / 'answers.json'
    path.write_text(json.dumps([dict(cases[key], choice=choice) for key, choice in decisions]))
    result = invoke(catalog, path)
    assert result['targets'] == {'correct': 0, 'total': 1}
    assert result['accepted'] == {'correct': 1, 'total': 1}
    assert result['clarifications'] == {'correct': 1, 'total': 2}
    assert result['abstentions'] == {'correct': 1, 'total': 2}
    assert len(result['errors']) == 2


def test_catalog_visibility_is_separate_from_the_blind_deck(catalog):
    assert invoke(catalog, '--catalog', 'names') == ['first', 'other']
    assert invoke(catalog, '--catalog', 'descriptions')[1] == {'name': 'other', 'description': 'Details about other'}


def test_answer_review_requires_real_booleans_and_all_criteria(catalog):
    tasks = invoke(catalog, '--tasks')
    assert len(tasks) == 2 and set(tasks[0]) == {'id', 'request', 'inputs'}
    rubric = invoke(catalog, '--rubric')
    assert set(tasks[0]) < set(rubric[0])
    task = rubric[0]
    assert task['expected'] == ['Result: 4'] and task['limits'] == ['No extrapolation.']
    record = {'id': task['id'], 'expected': [True], 'limits': [False]}
    path = catalog.parent / 'marks.json'
    path.write_text(json.dumps([record]))
    report = invoke(catalog, '--review', path)
    assert report == {'passed': 0, 'reviewed': 1, 'unscored': 1, 'expected': {'correct': 1, 'total': 1},
                      'limits': {'correct': 0, 'total': 1}}
    for records in ([record, record], [dict(record, limits=[])], [dict(record, limits=[1])]):
        path.write_text(json.dumps(records))
        invoke(catalog, '--review', path, invalid=True)
