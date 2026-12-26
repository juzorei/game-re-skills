"""Verify blind splits, acceptable alternatives, and human-reviewed answers."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).with_name('evaluate_routing.py')


def run_cli(*args: str | Path) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run([sys.executable, '-I', '-B', *args], check=False, capture_output=True, timeout=25)


def invoke(*args, invalid=False):
    result = run_cli(*args)
    if invalid:
        assert result.returncode == 2 and not result.stdout and b'Traceback' not in result.stderr
        return result.stderr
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
    assert len(result['errors']) == 2 and all('run' not in error for error in result['errors'])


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


@pytest.mark.parametrize('mode', ['--tasks', '--rubric', '--review'])
@pytest.mark.parametrize('missing_first', [True, False])
def test_second_requires_a_distinct_first_task(catalog, mode, missing_first):
    first = catalog.parents[1] / 'skills/first/evals/example.json'
    second = dict(json.loads(first.read_bytes()), expected=['Different answer key'])
    if missing_first:
        first.unlink()
    args = [mode]
    if mode == '--review':
        task = invoke(catalog, '--tasks')[0]
        marks = catalog.parent / 'marks.json'
        marks.write_text(json.dumps([{'id': task['id'], 'expected': [True], 'limits': [True]}]))
        args.append(marks)
    first.with_name('second.json').write_text(json.dumps(second))
    assert b'second.json' in invoke(catalog, *args, invalid=True)


def test_partial_runs_report_all_metrics_and_identify_errors(catalog):
    args = ('--runs', '3')
    deck = {(q['run'], q['query']): q for q in invoke(catalog, *args)}
    choices = [(1, 'first1', 'other'), (1, 'first8', 'clarify'), (1, 'first9', 'first'),
               (2, 'first8', None), (2, 'other9', None)]
    answers = [dict(deck[run, query], choice=choice) for run, query, choice in choices]
    path = catalog.parent / 'answers.json'
    path.write_text(json.dumps(answers))
    report = invoke(catalog, path, *args)
    runs = report['runs']
    assert [r['unscored'] for r in runs] == [17, 18, 20]
    assert [r['near_misses'] for r in runs] == [
        {'avoided': 1, 'total': 2}, {'avoided': 2, 'total': 2}, {'avoided': 0, 'total': 0}]
    assert [r['clarifications'] for r in runs] == [
        {'correct': 1, 'total': 1}, {'correct': 0, 'total': 1}, {'correct': 0, 'total': 0}]
    assert [r['abstentions'] for r in runs] == [
        {'correct': 0, 'total': 1}, {'correct': 1, 'total': 1}, {'correct': 0, 'total': 0}]
    assert [(e['id'], e['run']) for e in report['errors']] == [(answers[2]['id'], 1), (answers[3]['id'], 2)]
    assert report['near_misses'] == {'avoided': 3, 'total': 4} and report['unscored'] == 55


@pytest.fixture
def duplicate_catalog(catalog):
    for name, query in [('first', 'Straße prüfen'), ('other', '  STRASSE\t  PRÜFEN ')]:
        path = catalog.parents[1] / 'skills' / name / 'evals/queries.json'
        rows = json.loads(path.read_bytes())
        rows[0]['query'] = query
        path.write_text(json.dumps(rows))
    return catalog


@pytest.mark.parametrize('split', ['train', 'validation'])
def test_duplicate_queries_across_skills_fail_before_splitting(duplicate_catalog, split):
    assert b'duplicate' in invoke(duplicate_catalog, '--split', split, invalid=True)


def test_validator_flags_duplicate_queries_across_skills(duplicate_catalog):
    result = run_cli(duplicate_catalog.with_name('validate_skills.py'))
    assert result.returncode == 1 and not result.stderr
    assert any(b'queries.json' in line and b'duplicate' in line for line in result.stdout.splitlines())


def test_only_descriptions_need_pyyaml_for_evaluation(catalog):
    assert len(invoke('-S', catalog)) == 20
    assert len(invoke('-S', catalog, '--tasks')) == 2
    assert invoke('-S', catalog, '--catalog', 'names') == ['first', 'other']
    assert b'PyYAML' in invoke('-S', catalog, '--catalog', 'descriptions', invalid=True)


def test_validator_reports_missing_pyyaml_without_traceback(catalog):
    result = run_cli('-S', catalog.with_name('validate_skills.py'))
    assert result.returncode == 1 and b'PyYAML' in result.stdout + result.stderr
    assert b'Traceback' not in result.stderr


@pytest.mark.parametrize('encoding', ['utf-8-sig', 'utf-16'])
def test_decisions_with_bom(catalog, encoding):
    case = next(q for q in invoke(catalog) if q['query'] == 'first0')
    path = catalog.parent / 'answers.json'
    path.write_text(json.dumps([dict(case, choice='first')]), encoding=encoding)
    assert invoke(catalog, path)['targets'] == {'correct': 1, 'total': 1}


@pytest.mark.parametrize('payload, reason', [
    ('[{"choice": null, "choice": null}]', b'duplicate JSON field'),
    ('[{"choice": NaN}]', b'invalid JSON number'),
    ('[{"choice": 1e999}]', b'invalid JSON number'),
])
def test_bom_does_not_relax_json_checks(catalog, payload, reason):
    path = catalog.parent / 'answers.json'
    path.write_text(payload, encoding='utf-16')
    assert reason in invoke(catalog, path, invalid=True)
