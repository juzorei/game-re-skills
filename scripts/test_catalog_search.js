const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const html = fs.readFileSync(path.join(__dirname, '../docs/index.html'), 'utf8');
function embedded(id) {
  const match = html.match(new RegExp(`<script id="${id}"[^>]*>([^<]+)</script>`));
  assert.ok(match, `missing ${id} in built catalog`);
  return JSON.parse(match[1]);
}
const catalog = embedded('catalog');
const messages = embedded('messages');
const source = fs.readFileSync(path.join(__dirname, '../catalog/search.js'), 'utf8');
const context = {};
vm.runInNewContext(source, context);
const { normalize, createCatalogSearch } = context;
const { matching, reason } = createCatalogSearch(catalog, messages);
const names = rows => Array.from(rows, skill => skill.name);
const byName = new Map(catalog.skills.map(skill => [skill.name, skill]));

test('searching the visible scenario button text finds the first step in all eight languages', () => {
  assert.equal(Object.keys(messages).length, 8);
  for (const [key, id] of [['frame', 'stutter'], ['mod', 'mods'], ['bytes', 'bytes']]) {
    const pack = catalog.packs.find(pack => pack.id === id);
    for (const [lang, labels] of Object.entries(messages)) {
      const q = labels[key];
      const steps = names(pack.steps);
      assert.deepEqual(names(matching({ q, lang })).slice(0, steps.length), steps, `${lang}: ${q}`);
    }
  }
});

test('button phrases come from messages, not a fixed list of queries', () => {
  const q = 'Testing the display schedule';
  const search = createCatalogSearch(catalog, { ...messages, en: { ...messages.en, frame: q } });
  const [first] = search.matching({ q, lang: 'ru' });
  assert.equal(first.name, 'frame-time-regression');
  assert.equal(search.reason(first, q, 'en'), q);
  assert.equal(search.reason(first, q, 'ru'), messages.ru.frame);
});

test('normalization, stable ordering, exact names and strict matches retain the old contract', () => {
  assert.equal(normalize('  ЁЖ_ — JSON‑ＣＳＶ  '), 'еж json csv');
  const rows = matching({ q: ' ' });
  assert.ok(Array.isArray(rows));
  assert.equal(rows[0].name, 'binary-change-map');
  assert.deepEqual(names(rows.slice(1)), names(catalog.skills.filter(skill => skill !== rows[0])));
  rows.pop();
  assert.equal(matching({ q: ' ' }).length, catalog.skills.length);
  for (const skill of catalog.skills) {
    const q = skill.name.toUpperCase().replaceAll('-', '_');
    assert.equal(matching({ q })[0], skill, q);
    assert.equal(reason(skill, q, 'en'), '');
  }
  const skill = byName.get('savegame-diff');
  for (const field of ['category', 'description', 'query', 'input', 'result', 'limit']) {
    const q = skill[field].ja;
    assert.ok(matching({ q, lang: 'fr' }).includes(skill), field);
    assert.equal(reason(skill, q, 'fr'), '');
  }
});

test('pack order is independent of ranking and filters also apply to extra matches', () => {
  for (const pack of catalog.packs) {
    const steps = pack.steps.map(step => byName.get(step.name));
    assert.deepEqual(matching({ pack: pack.id }), steps);
    assert.deepEqual(matching({ pack: pack.id, cli: true }), steps.filter(skill => skill.cli));
    const q = pack.steps.at(-1).why.de;
    assert.ok(matching({ q }).includes(steps.at(-1)));
    assert.equal(reason(steps.at(-1), q, 'ja'), '');
  }
  const q = messages.en.frame;
  const category = byName.get('frame-time-regression').category.en;
  assert.deepEqual(matching({ q, pack: 'stutter', category, cli: true }),
    matching({ pack: 'stutter' }).filter(skill => skill.cli && skill.category.en === category));
  assert.deepEqual(names(matching({ q, pack: 'saves' })), []);
  assert.deepEqual(names(matching({ q: 'cli', cli: true })).sort(), names(catalog.skills.filter(skill => skill.cli)).sort());
});

const cases = require('./search_cases.json');
test('benchmark counts every query on the same eight-language input, including misses', () => {
  assert.ok(cases.length > 32);
  assert.deepEqual(new Set(cases.map(row => row.lang)), new Set(Object.keys(messages)));
  assert.equal(new Set(cases.map(row => row.q)).size, cases.length);
  const counts = { top1: 0, top3: 0, empty: 0 };
  for (const { lang, q, expected } of cases) {
    assert.ok(byName.has(expected), `${q}: unknown id ${expected}`);
    const rows = names(matching({ q, lang }));
    if (rows[0] === expected) counts.top1++;
    if (rows.slice(0, 3).includes(expected)) counts.top3++;
    if (!rows.length) counts.empty++;
  }
  const output = execFileSync(process.execPath, [path.join(__dirname, 'benchmark_search.js')], {
    input: JSON.stringify({ catalog, messages }), encoding: 'utf8'
  });
  const { total, before, after, ...extra } = JSON.parse(output);
  assert.deepEqual(extra, {});
  assert.equal(total, cases.length);
  assert.deepEqual(after, counts);
  assert.deepEqual(Object.keys(before).sort(), ['empty', 'top1', 'top3']);
  assert.ok(Object.values(before).every(Number.isInteger));
  assert.ok(before.top1 <= before.top3 && before.top3 + before.empty <= total);
  assert.ok(after.top1 > before.top1 && after.top3 > before.top3 && after.empty < before.empty);
});

for (const q of [
  'The game stutters after a patch', 'игра тормозит после обновления', 'пропали строки перевода',
  'сравнить время кадров', 'wrong CSV delimiter', 'неверный разделитель CSV', 'в переводе пропала переменная'
]) {
  test(`regression: ${q}`, () => {
    const row = cases.find(row => row.q === q);
    assert.ok(row);
    assert.equal(matching(row)[0]?.name, row.expected);
  });
}

test('word forms, synonyms and single edits work beyond the fixed benchmark', () => {
  for (const [q, expected] of [
    ['разница между сохранениями JSON', 'savegame-diff'],
    ['JSON savegaem', 'savegame-diff'],
    ['сравнить JSON сохраненя', 'savegame-diff'],
    ['missing translattion keys', 'localization-audit'],
    ['потеряны ключи локализации', 'localization-audit'],
    ['translation placehoder', 'localization-placeholders'],
    ['ошибки в подстановках перевода', 'localization-placeholders'],
    ['CSV separater', 'csv-dialect-check'],
    ['ошибка в разделителях CSV', 'csv-dialect-check'],
    ['frame tiem comparison', 'frame-time-regression'],
    ['сравнить времена кадрво', 'frame-time-regression'],
    ['ゲームのカクつき', 'frame-time-regression'],
    ['CSV 分隔符错误', 'csv-dialect-check']
  ]) {
    assert.equal(matching({ q })[0]?.name, expected, q);
  }
});

test('extended results have plain evidence, respect filters and do not affect strict reasons', () => {
  const q = 'CSV separater';
  const skill = byName.get('csv-dialect-check');
  const other = byName.get('savegame-diff');
  const evidence = reason(skill, q, 'ru');
  assert.match(evidence, /csv|separator|разделител/i);
  assert.doesNotMatch(evidence, /[<>:]|separater/i);
  assert.equal(reason(other, q, 'en'), '');
  assert.equal(reason(skill, 'csv', 'ru'), '');
  assert.ok(matching({ q, cli: true }).includes(skill));
  assert.equal(matching({ q, category: other.category.en }).length, 0);
  assert.equal(matching({ q, pack: 'translation' }).length, 0);
  assert.equal(matching({ q: 'пропали строки перевода', cli: true }).includes(byName.get('localization-audit')), false);
});

test('a synonym matches the actual card text without a known route or skill ID', () => {
  const sample = {
    ...byName.get('csv-dialect-check'), name: 'table-review',
    description: { en: 'Check the CSV separator.', ru: 'Проверить разделитель таблицы CSV.' }
  };
  const search = createCatalogSearch({ skills: [sample], packs: [] }, {});
  const q = 'bad CSV delimiter';
  assert.equal(search.matching({ q })[0], sample);
  assert.equal(search.reason(sample, q, 'ru'), 'разделитель');
  assert.equal(search.reason(sample, q, 'en'), 'separator');
  assert.equal(search.reason(sample, 'CSV separator', 'en'), '');
});

test('related task modifiers cannot replace the subject of a question', () => {
  for (const [q, expected] of [
    ['CSV с неверным разделителем', 'csv-dialect-check'],
    ['wrong CSV quotes', 'csv-dialect-check'],
    ['why is the game stuttering after the update?', 'frame-time-regression'],
    ['в переводе отсутствует переменная', 'localization-placeholders']
  ]) {
    assert.equal(matching({ q })[0]?.name, expected, q);
  }
  for (const q of ['CSV translation variable', 'frame time JSON save']) {
    assert.equal(matching({ q }).length, 0, q);
  }
  for (const q of ['почему после', 'wrong missing']) {
    assert.ok(matching({ q }).every(skill => !reason(skill, q, 'en')), q);
  }
});

test('unrelated or contradictory terms are not silently discarded', () => {
  for (const q of ['qzxvf873', 'абракадабра цццщщщ', 'CSV xyzzy123', 'translation zzqqjj',
                   'json savegame nonsenseqv', 'делимитер жжж433', 'frame time qwertyxyz', '翻訳zzqqxx',
                   'xxv', 'jsxx', 'saverxyz', 'csv <xyzzy>', 'セーブデータ謎謎謎']) {
    assert.equal(matching({ q }).length, 0, q);
  }
});
