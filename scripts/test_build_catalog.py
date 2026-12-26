"""The offline page, content manifest and individual folders must agree."""

import json
import subprocess
import sys
import re

import pytest

import build_catalog as site


def test_languages_are_joined_by_skill_id_and_not_row_number():
    a = '### Demo\n| [a](skills/a) | One |\n| [b](skills/b) | Two |\n'
    b = '### Пример\n| [b](skills/b) | Два |\n| [a](skills/a) | Один |\n'
    assert site.rows(a)['a'] == ('Demo', 'One')
    assert site.rows(b)['a'] == ('Пример', 'Один')
    assert site.rows('```\n' + a + '```\n' + b) == site.rows(b)
    with pytest.raises(ValueError):
        site.rows(a + a)
    with pytest.raises(ValueError):
        site.rows(a.replace('skills/b', 'skills/c'))


def test_catalog_starts_in_english_before_scripts_run():
    page = site.render(site.collect()).split('<script', 1)[0]
    assert '<html lang="en"' in page
    assert '<title>Skill catalog · game-re-skills</title>' in page
    assert 'All skills' in page and 'Search skills' in page


def test_russian_categories_and_descriptions_follow_ids():
    guide = {'b': ('Save', 'Second'), 'a': ('Build', 'First')}
    ru = {'categories': {'Build': 'Сборка', 'Save': 'Игра'},
          'descriptions': {'a': 'Первый', 'b': 'Второй'}}
    assert site.russian_rows(guide, ru) == {'a': ('Сборка', 'Первый'), 'b': ('Игра', 'Второй')}
    for field, key in [('categories', 'Build'), ('descriptions', 'b')]:
        for bad in [{}, {key: ' '}, {**ru[field], 'extra': 'ещё'}]:
            with pytest.raises(ValueError, match=field):
                site.russian_rows(guide, {**ru, field: bad})


def test_example_tracks_the_offline_fixture():
    data = site.collect()
    names = {skill['name'] for skill in data['skills']}
    assert names == {p.parent.name for p in (site.ROOT / 'skills').glob('*/SKILL.md')}
    assert len(data['skills']) == len(names)
    assert len(data['packs']) >= 16
    assert {'mods', 'stutter', 'bytes'} <= {pack['id'] for pack in data['packs']}
    for pack in data['packs']:
        assert pack['steps'] and all(step['name'] in names for step in pack['steps'])
    demo = data['example']
    assert demo['after'][8:] == ['FE', 'ED']
    assert [i for i, (x, y) in enumerate(zip(demo['before'], demo['after'])) if x != y] == [1, 2, 3, 7]
    assert [i for i, (x, y) in enumerate(zip(demo['before'], demo['idle'])) if x != y] == [2, 5]


def test_public_examples_are_positive_training_prompts_only():
    from evaluate_routing import load_cases

    cards = site.collect()['skills']
    folders = {s['name']: site.ROOT / 'skills' / s['name'] for s in cards}
    allowed = {(c.name, c.query) for c in load_cases(folders, 'train', 1).values() if c.positive}
    examples = {(s['name'], q) for s in cards for q in s['query'].values()}
    assert len(examples) == 2 * len(cards)
    assert len(examples - allowed) == 0


def test_the_bundled_data_cannot_break_out_of_its_script():
    data = {'payload': '</script><img src=x> & Привет'}
    html = site.render(data)
    assert '<img src=x>' not in html
    match = re.search(r'<script id="catalog" type="application/json">(.*?)</script>', html, re.S)
    assert match and json.loads(match[1]) == data
    assert not re.search(r'<(?:script|link)\b[^>]+(?:src|href)="https?://', html)
    assert not re.search(r'\{\{(CSS|JS|DATA)\}\}', html)


def test_build_is_repeatable(tmp_path):
    subprocess.run([sys.executable, '-I', '-B', site.__file__, tmp_path], check=True, timeout=30)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    assert set(before) == {'index.html', 'catalog.json'}
    site.build(tmp_path)
    assert before == {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    assert before['index.html'].decode() == site.render(json.loads(before['catalog.json']))
