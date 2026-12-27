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


def embedded(page, name):
    match = re.search(fr'<script id="{name}" type="application/json">(.*?)</script>', page, re.S)
    assert match, name
    return json.loads(match[1])


def test_page_translates_cards_and_routes_without_changing_the_manifest():
    base = site.collect()
    page = site.render(base)
    languages = {'en', 'ru', 'es', 'pt-BR', 'de', 'fr', 'zh-CN', 'ja'}
    ui = embedded(page, 'messages')
    assert set(ui) == languages
    picker = re.search(r'<select id="languages"[^>]*>(.*?)</select>', page, re.S)
    assert picker and set(re.findall(r'<option value="([\w-]+)"', picker[1])) == languages
    for lang in languages:
        assert all(key in ui[lang] for key in re.findall(r'data-text="(\w+)"', page))
    data = embedded(page, 'catalog')
    for original, card in zip(base['skills'], data['skills'], strict=True):
        assert card['name'] == original['name']
        for key in ('category', 'description', 'query', 'input', 'result', 'limit'):
            assert set(card[key]) == languages and all(card[key].values())
            assert set(original[key]) == {'en', 'ru'}
            assert original[key].items() <= card[key].items()
    for original, pack in zip(base['packs'], data['packs'], strict=True):
        assert pack['id'] == original['id']
        assert set(pack['title']) == languages
        for step, translated in zip(original['steps'], pack['steps'], strict=True):
            assert translated['name'] == step['name']
            assert set(translated['why']) == languages
    assert data['example'] == base['example']


@pytest.mark.parametrize('kind', ['missing', 'stale', 'empty', 'step', 'counter', 'placeholder'])
def test_broken_translations_are_build_errors(kind, monkeypatch):
    read = site.validator.read_eval

    def broken(path):
        value = read(path)
        if path.name == 'fr.json':
            if kind == 'missing':
                del value['skills']['savegame-diff']
            if kind == 'stale':
                value['categories']['Not a category'] = 'Extra'
            if kind == 'empty':
                value['skills']['savegame-diff']['limit'] = '   '
            if kind == 'step':
                del value['packs']['mods']['why']['game-log-triage']
            if kind == 'counter':
                del value['ui']['byte']['one']
            if kind == 'placeholder':
                value['ui']['noiseNote'] = 'Aucun nombre'
        return value

    monkeypatch.setattr(site.validator, 'read_eval', broken)
    with pytest.raises(ValueError, match='fr'):
        site.render(site.collect())


def test_the_bundled_data_cannot_break_out_of_its_script():
    data = site.collect()
    payload = '</script><img src=x> & Привет'
    data['skills'][0]['description']['en'] = payload
    html = site.render(data)
    assert '<img src=x>' not in html
    assert embedded(html, 'catalog')['skills'][0]['description']['en'] == payload
    assert not re.search(r'<(?:script|link)\b[^>]+(?:src|href)="https?://', html)
    assert not re.search(r'\{\{(CSS|JS|DATA)\}\}', html)


def test_offline_examples_are_the_files_shipped_with_the_tools():
    data = site.collect()
    page = site.render(data)
    assert 'id="examples"' in page
    examples = embedded(page, 'examples')
    root = site.ROOT / 'skills'
    for key, name in [('before', 'before'), ('after', 'after'), ('control', 'idle')]:
        assert examples['saves'][key] == (root / f'savegame-diff/assets/{name}.json').read_text('utf-8')
    for key in ('baseline', 'candidate'):
        assert examples['frames'][key] == (root / f'frame-time-regression/assets/{key}.csv').read_text('utf-8')
    assert examples['frames']['budget'] == '16'
    assert examples['strings']['pairs'] == (root / 'localization-placeholders/assets/offers.json').read_text('utf-8')
    assert 'examples' not in data and 'benchmarks' not in data


def test_public_metrics_contain_only_aggregate_counts():
    page = site.render(site.collect())
    assert 'id="benchmarksData"' in page
    scores = embedded(page, 'benchmarksData')
    assert set(scores) == {'search', 'reports'}
    assert set(scores['reports']) == {'total', 'passed'}
    assert 0 < scores['reports']['passed'] == scores['reports']['total']
    search = scores['search']
    assert set(search) == {'total', 'before', 'after'}
    assert search['total'] > 0
    for kind in ('before', 'after'):
        run = search[kind]
        assert set(run) == {'top1', 'top3', 'empty'}
        assert 0 <= run['top1'] <= run['top3'] <= search['total'] - run['empty']


def test_workspace_rejects_missing_translation(monkeypatch):
    read = site.validator.read_eval

    def broken(path):
        data = read(path)
        if path.name == 'workspace.json':
            data['de'].pop('benchmarks')
        return data

    monkeypatch.setattr(site.validator, 'read_eval', broken)
    with pytest.raises(ValueError, match='de'):
        site.render(site.collect())


def test_build_is_repeatable(tmp_path):
    subprocess.run([sys.executable, '-I', '-B', site.__file__, tmp_path], check=True, timeout=30)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    assert set(before) == {'index.html', 'catalog.json'}
    site.build(tmp_path)
    assert before == {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    assert before['index.html'].decode() == site.render(json.loads(before['catalog.json']))
