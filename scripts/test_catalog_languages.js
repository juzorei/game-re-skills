const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../catalog/language.js'), 'utf8');
const { routeLanguage } = vm.runInNewContext(`${source}\n({ routeLanguage })`, { URLSearchParams });

for (const [suffix, expected] of [
  ['', 'en'], ['#lang=unknown', 'en'], ['#lang=__proto__', 'en'],
  ['#lang=ru', 'ru'], ['?lang=ru', 'ru'], ['?lang=ru#skill=binary-change-map', 'ru'],
  ['?lang=ru#lang=en&skill=savegame-diff', 'en'], ['?lang=ru#lang=invalid', 'en'],
]) {
  test(`catalog${suffix} opens in ${expected}`, () => {
    const url = new URL('https://example.org/catalog/' + suffix);
    assert.equal(routeLanguage(url, ['en', 'ru']), expected);
  });
}
