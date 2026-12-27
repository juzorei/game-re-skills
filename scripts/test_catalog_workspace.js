const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../catalog/language.js'), 'utf8');
const context = vm.createContext({ URLSearchParams });
vm.runInContext(source, context);
const params = hash => new URLSearchParams(hash);

test('old links still open the catalog; tool ids cannot select arbitrary views', () => {
  assert.equal(typeof context.workspaceRoute, 'function');
  for (const q of ['lang=ru&pack=stutter', 'skill=savegame-diff', 'view=__proto__', 'view=constructor']) {
    assert.equal(context.workspaceRoute(params(q)).view, 'catalog');
  }
  assert.equal(context.workspaceRoute(params('view=workbench&tool=frames')).tool, 'frames');
  assert.equal(context.workspaceRoute(params('view=workbench&tool=bad')).tool, 'saves');
  assert.equal(context.workspaceRoute(params('view=benchmarks')).view, 'benchmarks');
  assert.equal(context.workspaceRoute(params('view=catalog&set=csv-dialect-check')).shared, '');
});

test('only explicit toolkit share links include selection, never search or other workspace inputs', () => {
  assert.equal(typeof context.workspaceHash, 'function');
  const draft = { lang: 'fr', view: 'toolkit', shared: 'savegame-diff,csv-dialect-check', inputs: 'private data' };
  assert.equal(context.workspaceHash(draft), '#lang=fr&view=toolkit&set=savegame-diff%2Ccsv-dialect-check');
  const info = context.workspaceRoute(params(context.workspaceHash(draft).slice(1)));
  assert.equal(info.shared, draft.shared);
  assert.equal(context.workspaceHash({ ...draft, view: 'workbench', tool: 'strings' }), '#lang=fr&view=workbench&tool=strings');
  assert.equal(context.workspaceHash({ ...draft, view: 'benchmarks' }), '#lang=fr&view=benchmarks');
});

test('back between tools restores catalog filters without leaking them into the workspace URL', () => {
  const previous = { catalog: '#lang=ru&pack=stutter&skill=frame-time-regression&cli=1' };
  const view = params('lang=de&view=workbench&tool=frames');
  const restored = context.catalogParams(view, previous);
  assert.equal(restored.get('pack'), 'stutter');
  assert.equal(restored.get('skill'), 'frame-time-regression');
  assert.equal(restored.get('cli'), '1');
  assert.equal(view.toString(), 'lang=de&view=workbench&tool=frames');
  assert.equal(context.catalogParams(params('q=fresh'), previous).get('q'), 'fresh');
  assert.equal(context.catalogParams(view, null).has('pack'), false);
});

test('catalog link round trips preserve selections, filters and literal special characters', () => {
  assert.equal(typeof context.workspaceHash, 'function');
  const hash = context.workspaceHash({lang: 'ru', view: 'catalog', tool: 'saves', q: 'a + b & c', cli: true,
    skill: 'frame-time-regression', pack: 'stutter', control: false});
  assert.equal(hash, '#lang=ru&q=a+%2B+b+%26+c&cli=1&pack=stutter&skill=frame-time-regression');
  assert.equal(context.workspaceHash({lang: 'en', view: 'catalog', control: true}), '#lang=en&control=1');
});
