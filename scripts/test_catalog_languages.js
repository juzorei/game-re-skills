const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../catalog/language.js'), 'utf8');
const { routeLanguage, languageAnchor, languageScroll } = vm.runInNewContext(
  `${source}\n({ routeLanguage, languageAnchor, languageScroll })`, { URLSearchParams }
);

for (const [suffix, expected] of [
  ['', 'en'], ['#lang=unknown', 'en'], ['#lang=__proto__', 'en'],
  ['#lang=ru', 'ru'], ['?lang=ru', 'ru'], ['?lang=ru#skill=binary-change-map', 'ru'],
  ['#lang=pt-br', 'pt-BR'], ['#lang=zh', 'zh-CN'], ['#lang=ja', 'ja'], ['?lang=de', 'de'],
  ['#lang=pt', 'pt-BR'], ['?lang=fr#lang=es', 'es'], ['#lang=zh-Hant', 'en'],
  ['?lang=ru#lang=en&skill=savegame-diff', 'en'], ['?lang=ru#lang=invalid', 'en'],
]) {
  test(`catalog${suffix} opens in ${expected}`, () => {
    const url = new URL('https://example.org/catalog/' + suffix);
    assert.equal(routeLanguage(url, ['en', 'ru', 'es', 'pt-BR', 'fr', 'de', 'ja', 'zh-CN']), expected);
  });
}

function row(top, height) {
  return { getBoundingClientRect: () => ({ top, height, bottom: top + height }) };
}

test('switching languages follows the first visible skill below the sticky heading', () => {
  const before = new Map([['a', row(100, 70)], ['b', row(170, 100)], ['c', row(270, 70)]]);
  const anchor = languageAnchor(before, 200);
  const after = new Map([['a', row(100, 140)], ['b', row(240, 90)], ['c', row(330, 70)]]);
  assert.equal(languageScroll(anchor, after, 220), 50);
  assert.equal(languageScroll(anchor, before, 200), 0);
});

test('a shortened anchor stays in view; hidden and empty lists do not scroll', () => {
  const anchor = languageAnchor(new Map([['a', row(50, 200)]]), 190);
  const after = new Map([['a', row(50, 60)]]);
  assert.equal(languageScroll(anchor, after, 190), -81);
  assert.equal(languageScroll(null, after, 190), 0);
  assert.equal(languageScroll(anchor, new Map(), 190), 0);
  assert.equal(languageAnchor(new Map(), 190), null);
});
