"""Build a self-contained multilingual catalog and the original EN/RU manifest."""

import argparse
from copy import deepcopy
import json
import re
import sys
from pathlib import Path

# In isolated mode Python omits even the directory of this repository tool.
if __name__ == '__main__' and sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import validate_skills as validator
from evaluate_routing import load_cases

ROOT = validator.ROOT
WEB = ROOT / 'catalog'
LANGUAGES = ('en', 'ru')  # Source material and the public catalog.json contract.
DISPLAY = {'en': 'English', 'ru': 'Русский', 'es': 'Español', 'pt-BR': 'Português (Brasil)',
           'de': 'Deutsch', 'fr': 'Français', 'zh-CN': '简体中文', 'ja': '日本語'}
CARD_FIELDS = ('description', 'query', 'input', 'result', 'limit')
COUNTERS = ('byte', 'candidate', 'difference')


def rows(markdown):
    """Extract only visible catalog rows; never use the order to join languages."""
    result = {}
    heading = ''
    for line in validator.HIDDEN_RE.sub('', markdown).splitlines():
        if line.startswith('### '):
            heading = line[4:].strip()
        match = validator.ROW_RE.match(line)
        if not match:
            continue
        name, target = match.groups()
        text = line[match.end():].strip().removesuffix('|').strip().replace('`', '')
        if not heading or name != target or name in result or not text:
            raise ValueError(f'invalid or duplicate catalog row: {name}')
        result[name] = heading, text
    return result


def bilingual(pair):
    if (not isinstance(pair, dict) or set(pair) != set(LANGUAGES)
            or not all(isinstance(v, str) and v.strip() for v in pair.values())):
        raise ValueError(f'expected English and Russian text: {pair!r}')
    return pair


def routes(names):
    packs = validator.read_eval(WEB / 'packs.json')
    seen = set()
    for pack in packs:
        if not validator.NAME_RE.fullmatch(pack['id']) or pack['id'] in seen or not pack['steps']:
            raise ValueError(f'invalid task path: {pack["id"]}')
        seen.add(pack['id'])
        bilingual(pack['title'])
        included = set()
        for step in pack['steps']:
            name = step['name']
            if name not in names or name in included:
                raise ValueError(f'unknown or duplicate step: {name}')
            included.add(name)
            bilingual(step['why'])
    return packs


def check_keys(values, expected, field):
    if not isinstance(values, dict):
        raise ValueError(f'{field}: expected an object')
    if set(values) != set(expected):
        raise ValueError(f'{field}: key mismatch: {sorted(set(expected) ^ set(values))}')


def translations(values, expected, field):
    check_keys(values, expected, field)
    for key, text in values.items():
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f'{field}.{key}: expected nonblank text')


def russian_rows(english, ru):
    check_keys(ru, ('categories', 'descriptions'), 'ru')
    translations(ru['categories'], {row[0] for row in english.values()}, 'ru.categories')
    translations(ru['descriptions'], english, 'ru.descriptions')
    return {name: (ru['categories'][category], ru['descriptions'][name])
            for name, (category, _) in english.items()}


def collect():
    english = rows((ROOT / 'README.md').read_text(encoding='utf-8'))
    guides = {'en': english, 'ru': russian_rows(english, validator.read_eval(WEB / 'locales/ru.json'))}
    details = validator.read_eval(WEB / 'details.json')
    names = {p.parent.name for p in (ROOT / 'skills').glob('*/SKILL.md')}
    problems = validator.check_catalogs(names)
    if problems:
        raise ValueError('; '.join(problems))
    if set(details) != names:
        raise ValueError(f'card metadata mismatch: {sorted(names ^ set(details))}')
    folders = {name: ROOT / 'skills' / name for name in names}
    prompts = {name: {} for name in names}
    training = load_cases(folders, 'train', 1)
    for case in sorted(training.values(), key=lambda c: (len(c.query), c.query)):
        if case.positive:
            lang = 'ru' if re.search('[А-Яа-яЁё]', case.query) else 'en'
            prompts[case.name].setdefault(lang, case.query)
    skills = []
    for name in validator.catalog_entries('README.md'):
        folder = folders[name]
        meta = validator.frontmatter((folder / 'SKILL.md').read_text(encoding='utf-8'))
        if not validator.NAME_RE.fullmatch(name) or not meta or meta['name'] != name:
            raise ValueError(f'invalid skill: {name}')
        if set(prompts[name]) != set(LANGUAGES):
            raise ValueError(f'{name}: need a positive training prompt in both languages')
        skills.append({
            'name': name,
            'category': {lang: guide[name][0] for lang, guide in guides.items()},
            'description': {lang: guide[name][1] for lang, guide in guides.items()},
            'query': {lang: prompts[name][lang] for lang in LANGUAGES},
            'cli': any((folder / 'scripts').glob('*.py')),
            **{key: bilingual(details[name][key]) for key in ('input', 'result', 'limit')},
        })
    assets = ROOT / 'skills/binary-change-map/assets'
    example = {key: (assets / f'{key}.dat').read_bytes().hex(' ').upper().split()
               for key in ('before', 'after', 'idle')}
    version = validator.read_eval(ROOT / validator.MARKETPLACE)['metadata']['version']
    return {'version': version, 'skills': skills, 'packs': routes(names), 'example': example}


def check_messages(lang, ui, expected):
    prefix = f'{lang}.ui'
    check_keys(ui, expected, prefix)
    labels = {key: value for key, value in ui.items() if key not in COUNTERS}
    translations(labels, set(expected) - set(COUNTERS), prefix)
    forms = {'ru': ('one', 'few', 'many', 'other'), 'zh-CN': ('other',), 'ja': ('other',)}
    numbered = [labels['noiseNote'], labels['idleOnlyNote']]
    for key in COUNTERS:
        translations(ui[key], forms.get(lang, ('one', 'other')), f'{prefix}.{key}')
        numbered.extend(ui[key].values())
    if any(text.count('{n}') != 1 for text in numbered):
        raise ValueError(f'{prefix}: expected one {{n}} per count or offset')


def page_data(base):
    # Keep display translations out of the evaluation corpus and the EN/RU manifest.
    data = deepcopy(base)
    cards = {s['name']: s for s in data['skills']}
    packs = {p['id']: p for p in data['packs']}
    categories = {s['category']['en'] for s in cards.values()}
    messages = validator.read_eval(WEB / 'locales/messages.json')
    check_keys(messages, LANGUAGES, 'messages')
    for lang in DISPLAY:
        if lang not in LANGUAGES:
            locale = validator.read_eval(WEB / 'locales' / f'{lang}.json')
            check_keys(locale, ('ui', 'categories', 'skills', 'packs'), lang)
            messages[lang] = locale['ui']
            translations(locale['categories'], categories, f'{lang}.categories')
            check_keys(locale['skills'], cards, f'{lang}.skills')
            for name, card in cards.items():
                fields = locale['skills'][name]
                translations(fields, CARD_FIELDS, f'{lang}.{name}')
                card['category'][lang] = locale['categories'][card['category']['en']]
                for key, text in fields.items():
                    card[key][lang] = text
            check_keys(locale['packs'], packs, f'{lang}.packs')
            for name, pack in packs.items():
                item = locale['packs'][name]
                check_keys(item, ('title', 'why'), f'{lang}.{name}')
                translations({'title': item['title']}, ('title',), f'{lang}.{name}')
                translations(item['why'], [s['name'] for s in pack['steps']], f'{lang}.{name}.why')
                pack['title'][lang] = item['title']
                for step in pack['steps']:
                    step['why'][lang] = item['why'][step['name']]
        check_messages(lang, messages[lang], messages['en'])
    return data, messages


def workspace_messages(messages):
    for name in ('workspace', 'toolkit', 'workbench'):
        labels = validator.read_eval(WEB / 'locales' / f'{name}.json')
        check_keys(labels, DISPLAY, name)
        for lang, values in labels.items():
            translations(values, labels['en'], f'{name}.{lang}')
            if messages[lang].keys() & values.keys():
                raise ValueError(f'{name}.{lang}: duplicate interface labels')
            messages[lang].update(values)


def examples():
    def sample(skill, filename):
        return (ROOT / 'skills' / skill / 'assets' / filename).read_text(encoding='utf-8')

    return {
        'saves': {key: sample('savegame-diff', f'{name}.json') for key, name in
                  [('before', 'before'), ('after', 'after'), ('control', 'idle')]},
        'frames': {'baseline': sample('frame-time-regression', 'baseline.csv'),
                   'candidate': sample('frame-time-regression', 'candidate.csv'), 'budget': '16'},
        'strings': {'pairs': sample('localization-placeholders', 'offers.json')},
    }


def inline_json(data):
    # A literal </script> ends even a non-executable JSON element in the HTML parser.
    return json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')


def render(data):
    page = (WEB / 'template.html').read_text(encoding='utf-8')
    localized, messages = page_data(data)
    workspace_messages(messages)
    options = ''.join(f'<option value="{code}" lang="{code}">{name}</option>' for code, name in DISPLAY.items())
    scripts = ('language.js', 'search.js', 'analyzers.js', 'workbench.js', 'toolkit.js', 'app.js')
    styles = ('style.css', 'workbench.css', 'toolkit.css')
    slots = {
        'CSS': '\n'.join((WEB / path).read_text(encoding='utf-8') for path in styles),
        'JS': '\n;\n'.join((WEB / path).read_text(encoding='utf-8') for path in scripts),
        'OPTIONS': options, 'MESSAGES': inline_json(messages), 'DATA': inline_json(localized),
        'EXAMPLES': inline_json(examples()),
        'BENCHMARKS': inline_json(validator.read_eval(WEB / 'benchmarks.json')),
    }
    for key in slots:
        token = '{{' + key + '}}'
        if page.count(token) != 1:
            raise ValueError(f'expected one {token} slot')
    return re.sub(r'\{\{([A-Z]+)\}\}', lambda match: slots[match[1]], page)


def build(destination):
    data = collect()
    page = render(data)
    destination.mkdir(parents=True, exist_ok=True)
    (destination / 'catalog.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                                              encoding='utf-8', newline='\n')
    (destination / 'index.html').write_text(page, encoding='utf-8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path, help='output directory for index.html and catalog.json')
    build(parser.parse_args().destination)
