"""Validate optional routing labels and the second worked task."""

import json

import pytest

import validate_skills as validator


@pytest.fixture
def deck(tmp_path):
    for name in ('demo', 'other'):
        directory = tmp_path / name
        directory.mkdir()
        (directory / 'SKILL.md').write_text(
            f'---\nname: {name}\ndescription: Review a report\n---\n\n## Scope\n{validator.SCOPE_LINE}\n'
        )
    directory = tmp_path / 'demo' / 'evals'
    directory.mkdir()
    rows = [
        {'query': 'Check this report', 'should_trigger': True, 'alternatives': ['other']},
        {'query': 'Проверь отчёт', 'should_trigger': True},
        {'query': 'Which one?', 'should_trigger': False, 'expected': 'clarify'},
        {'query': 'Write a poem', 'should_trigger': False, 'expected': 'abstain'},
    ]
    path = directory / 'queries.json'
    path.write_text(json.dumps(rows))
    assert not validator.check(directory.parent)
    return path, rows


@pytest.mark.parametrize('i, patch', [
    (0, {'alternatives': ['demo']}), (0, {'alternatives': ['other', 'other']}),
    (0, {'alternatives': ['absent']}), (0, {'alternatives': [123]}),
    (0, {'alternatives': '../other'}), (0, {'alternatives': ['../other']}),
    (1, {'expected': 'clarify'}), (1, {'expected': None}),
    (2, {'alternatives': ['other']}), (2, {'expected': 'stop'}),
    (3, {'expect': 'clarify'}), (3, {'expected': None}),
])
def test_bad_routing_labels_cannot_silently_change_scoring(deck, i, patch):
    path, rows = deck
    rows[i].update(patch)
    path.write_text(json.dumps(rows))
    assert any('queries.json' in e for e in validator.check(path.parents[1]))


def test_second_task_is_checked_independently(deck):
    path, _ = deck
    key = {'request': 'Count rows', 'inputs': {'rows': [1]}, 'expected': ['One'], 'limits': ['No trend']}
    path.with_name('example.json').write_text(json.dumps(key))
    second = path.with_name('second.json')
    second.write_text(json.dumps(dict(key, request='Inspect units', limits=[])))
    assert any('second.json' in e for e in validator.check(path.parents[1]))
    second.write_text(json.dumps(key))
    assert any('second.json' in e for e in validator.check(path.parents[1]))
    second.write_text(json.dumps(dict(key, request='Count again', inputs={'rows': [2]})))
    assert not validator.check(path.parents[1])
