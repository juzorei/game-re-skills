'use strict';

const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const cases = require('./search_cases.json');

// Frozen unfiltered search from catalog/app.js at 6e75bd6. In particular, do not
// share normalization, the index or ranking with the implementation under test.
function originalSearch(catalog) {
  const fields = ['category', 'description', 'query', 'input', 'result', 'limit'];
  const normalize = value => String(value).normalize('NFKC').toLowerCase().replace(/ё/g, 'е').replace(/[\s_\-‐‑–—]+/g, ' ').trim();
  const index = new Map();
  for (const skill of catalog.skills) {
    const words = fields.flatMap(key => Object.values(skill[key]));
    for (const pack of catalog.packs) {
      const step = pack.steps.find(item => item.name === skill.name);
      if (step) words.push(pack.id, ...Object.values(pack.title), ...Object.values(step.why));
    }
    index.set(skill, {
      name: normalize(skill.name),
      summary: normalize(Object.values(skill.description).join(' ')),
      all: normalize([skill.name, ...words, skill.cli ? 'cli' : ''].join(' '))
    });
  }
  return function matching({ q }) {
    const query = normalize(q);
    const terms = query.split(' ').filter(Boolean);
    const rows = catalog.skills.filter(skill => terms.every(term => index.get(skill).all.includes(term)));
    function rank(skill) {
      if (!query) return skill.name === 'binary-change-map' ? 0 : 1;
      const { name, summary } = index.get(skill);
      if (name === query) return 0;
      if (name.startsWith(query)) return 1;
      if (terms.every(term => name.includes(term))) return 2;
      return terms.every(term => summary.includes(term)) ? 3 : 4;
    }
    return rows.sort((a, b) => rank(a) - rank(b));
  };
}

function measure(matching) {
  const counts = { top1: 0, top3: 0, empty: 0 };
  for (const { lang, q, expected } of cases) {
    const rows = matching({ lang, q });
    if (rows[0]?.name === expected) counts.top1++;
    if (rows.slice(0, 3).some(skill => skill.name === expected)) counts.top3++;
    if (!rows.length) counts.empty++;
  }
  return counts;
}

const { catalog, messages } = JSON.parse(fs.readFileSync(0, 'utf8'));
const context = {};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../catalog/search.js'), 'utf8'), context);
const before = measure(originalSearch(catalog));
const after = measure(context.createCatalogSearch(catalog, messages).matching);
console.log(JSON.stringify({ total: cases.length, before, after }));
