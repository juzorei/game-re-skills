const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const read = file => fs.readFileSync(path.join(__dirname, '..', file), 'utf8');
const sample = file => read(`skills/savegame-diff/assets/${file}.json`);
const examples = {
  saves: { before: sample('before'), after: sample('after'), control: sample('idle') },
  frames: {
    baseline: read('skills/frame-time-regression/assets/baseline.csv'),
    candidate: read('skills/frame-time-regression/assets/candidate.csv'), budget: '16'
  },
  strings: { pairs: read('skills/localization-placeholders/assets/offers.json') }
};
const report = {
  control_used: true, candidates: { '/player/coins': { before: 7, after: 8 } },
  ambiguous: { '/elapsed': { before: 30, after: 35 } }, control_changes: { '/elapsed': { before: 30, after: 36 } }
};

// Node has no DOM. Exercise the public renderer, file reads and form events without a browser dependency.
class Element {
  constructor(tag, cls, text) {
    this.tag = tag;
    this.className = cls;
    this.dataset = {};
    this.attrs = {};
    this.events = {};
    this.children = [];
    if (text !== undefined) this.textContent = text;
  }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  set textContent(value) { this.replaceChildren(String(value)); }
  get textContent() { return this.children.map(child => child instanceof Element ? child.textContent : child).join(''); }
  setAttribute(name, value) { this.attrs[name] = String(value); }
  removeAttribute(name) { delete this.attrs[name]; }
  addEventListener(name, listener) { this.events[name] = listener; }
  emit(name) { return this.events[name]({ target: this, preventDefault() {} }); }
  focus() {}
  find(predicate) {
    if (this.hidden) return;
    if (predicate(this)) return this;
    for (const child of this.children) {
      const found = child instanceof Element && child.find(predicate);
      if (found) return found;
    }
  }
}

function mount(analyzeLocal, confirm = () => true) {
  const root = new Element('section');
  const document = { documentElement: { lang: 'en' }, createElementNS: (_, tag) => new Element(tag) };
  const context = vm.createContext({ document, analyzeLocal, TextEncoder, TextDecoder, confirm });
  if (!analyzeLocal) vm.runInContext(read('catalog/analyzers.js'), context);
  vm.runInContext(read('catalog/workbench.js'), context);
  const messages = JSON.parse(read('catalog/locales/workbench.json'));
  const t = key => {
    const text = messages[document.documentElement.lang][key];
    assert.ok(text, `Missing translation for ${key}`);
    return text;
  };
  const downloads = [];
  const opened = [];
  const bench = context.createWorkbench({ root, t, examples, el: (...args) => new Element(...args),
    openSkill: name => opened.push(name), download: (...args) => downloads.push(args), chooseTool: tool => bench.render(tool) });
  const render = (lang = 'en', tool = 'saves') => { document.documentElement.lang = lang; bench.render(tool); };
  const first = () => root.find(node => node.tag === 'textarea');
  const button = key => root.find(node => node.tag === 'button' && node.textContent.includes(t(key)));
  const field = key => root.find(node => node.id === 'wb-' + key);
  const type = (text, key = 'before') => { field(key).value = text; field(key).emit('input'); };
  const load = (file, key = 'wbBefore') => {
    const picker = root.find(node => node.type === 'file' && node.attrs['aria-label'].endsWith(t(key)));
    picker.files = [file];
    return picker.emit('change');
  };
  const submit = () => root.find(node => node.tag === 'form').emit('submit');
  const exported = () => {
    button('wbDownload').emit('click');
    return JSON.parse(downloads.at(-1)[1]);
  };
  render();
  return { root, t, render, opened, downloads, first, button, field, type, load, submit, exported };
}

test('frame charts include the real tail, miss shares and budget; editing the budget invalidates all three', () => {
  const ui = mount();
  ui.button('wbFrames').emit('click');
  assert.match(ui.root.textContent, /harbor/);
  assert.match(ui.root.textContent, /\+22 ms/);
  assert.match(ui.root.textContent, /2\/20 \(10%\)/);
  assert.ok(ui.root.find(element => element.tag === 'rect'));
  assert.ok(ui.root.textContent.includes(ui.t('wbSmallSample')));
  const budget = ui.root.find(element => element.id === 'wb-budget');
  budget.value = '0';
  budget.emit('input');
  assert.ok(!ui.root.find(element => element.tag === 'rect'));
  ui.root.find(node => node.tag === 'form').emit('submit');
  assert.ok(ui.root.textContent.includes(ui.t('wbErrorBudget')));
  budget.value = '30';
  budget.emit('input');
  ui.root.find(node => node.tag === 'form').emit('submit');
  ui.button('wbDownload').emit('click');
  assert.equal(JSON.parse(ui.downloads[0][1]).candidate.over_budget, 1);
});

test('frame and pair diagnostics describe the failing value, not a JSON integer or the document limit', () => {
  for (const [tool, code, expected] of [
    ['frames', 'number', 'wbErrorFrames'], ['strings', 'size', 'wbErrorPairSize'], ['strings', 'duplicate', 'wbErrorPairDuplicate']
  ]) {
    const ui = mount(id => {
      if (id === 'saves') return report;
      throw Object.assign(new Error(), { code, row: 5 });
    });
    ui.render('en', tool);
    assert.ok(ui.root.textContent.includes(ui.t(expected)));
    assert.match(ui.root.textContent, /5/);
    assert.ok(!ui.button('wbDownload'));
  }
});

test('editing or a rejected comparison removes both the old table and its download across translations', () => {
  const ui = mount();
  const broken = '\n'.repeat(6) + '?';
  assert.match(ui.root.textContent, /\/player\/coins/);
  ui.button('wbDownload').emit('click');
  assert.deepEqual(JSON.parse(ui.downloads[0][1]), report);
  ui.type(broken);
  assert.ok(!ui.button('wbDownload'));
  assert.doesNotMatch(ui.root.textContent, /\/player\/coins/);
  ui.root.find(node => node.tag === 'form').emit('submit');
  ui.render('ru');
  assert.equal(ui.first().value, broken);
  assert.equal(ui.first().attrs['aria-invalid'], 'true');
  assert.ok(ui.root.textContent.includes(ui.t('wbErrorJson')));
  assert.match(ui.root.textContent, /7/);
  assert.ok(!ui.button('wbDownload'));
  ui.button('wbClear').emit('click');
  ui.render();
  assert.equal(ui.first().value, '');
  ui.button('wbReset').emit('click');
  assert.equal(ui.first().value, examples.saves.before);
  assert.ok(ui.button('wbDownload'));
});

test('canceling clear or load example keeps edited inputs and the report intact', () => {
  const prompts = [];
  const ui = mount(undefined, message => { prompts.push(message); return false; });
  ui.button('wbClear').emit('click');
  assert.equal(ui.first().value, '');
  ui.type('{"gold":1}');
  ui.type('{"gold":2}', 'after');
  ui.submit();
  for (const action of ['wbClear', 'wbReset']) {
    ui.button(action).emit('click');
    assert.equal(ui.first().value, '{"gold":1}');
    assert.equal(ui.exported().candidates['/gold'].after, 2);
  }
  assert.deepEqual(prompts, [ui.t('wbDiscard'), ui.t('wbDiscard')]);
});

test('replacing the example saves drops only the untouched control for typing and file selection', async () => {
  const ui = mount();
  ui.type('{"gold":1}');
  assert.equal(ui.field('control').value, '');
  ui.type('{"gold":2}', 'after');
  ui.render('ru');
  ui.submit();
  const expected = { control_used: false, candidates: { '/gold': { before: 1, after: 2 } }, ambiguous: {}, control_changes: {} };
  assert.deepEqual(ui.exported(), expected);

  ui.button('wbReset').emit('click');
  assert.equal(ui.field('control').value, examples.saves.control);
  const after = ui.load(new Blob(['{"gold":2}']), 'wbAfter');
  assert.equal(ui.field('control').value, '');
  await Promise.all([after, ui.load(new Blob(['{"gold":1}']))]);
  ui.submit();
  assert.deepEqual(ui.exported(), expected);
});

test('explicit control survives changes to both saves, even if identical to the example or still loading', async () => {
  const ui = mount();
  ui.type(examples.saves.control, 'control');
  await ui.load(new Blob(['{"gold":1}']));
  ui.type('{"gold":2}', 'after');
  assert.equal(ui.field('control').value, examples.saves.control);
  ui.submit();
  assert.equal(ui.exported().control_used, true);

  ui.button('wbReset').emit('click');
  let finish;
  const pending = ui.load({ size: 10, arrayBuffer: () => new Promise(resolve => { finish = resolve; }) }, 'wbControl');
  ui.type('{"gold":1}');
  await ui.load(new Blob(['{"gold":2}']), 'wbAfter');
  ui.render('de');
  finish(new TextEncoder().encode('{"gold":3}'));
  await pending;
  assert.equal(ui.field('control').value, '{"gold":3}');
  ui.submit();
  assert.deepEqual(ui.exported().ambiguous, { '/gold': { before: 1, after: 2 } });
});

test('an explicitly empty control file blocks the report until fixed, unlike an empty text field', async () => {
  const ui = mount();
  await ui.load(new Blob([]), 'wbControl');
  assert.equal(ui.field('control').attrs['aria-invalid'], 'true');
  assert.ok(ui.button('wbRun').disabled);
  ui.type('{"gold":1}');
  ui.render('ru');
  ui.submit();
  assert.ok(ui.root.textContent.includes(ui.t('wbErrorJson')));
  assert.ok(!ui.button('wbDownload'));
  await ui.load(new Blob(['{}']), 'wbControl');
  ui.submit();
  assert.equal(ui.exported().control_used, true);
  ui.type('', 'control');
  ui.submit();
  assert.equal(ui.exported().control_used, false);
});

test('late file reads never overwrite typing, a newer selection or the restored example', async () => {
  const ui = mount();
  for (const action of ['type', 'file', 'reset']) {
    let finish;
    const reading = ui.load({ size: 2, arrayBuffer: () => new Promise(resolve => { finish = resolve; }) });
    assert.ok(!ui.button('wbDownload'));
    ui.render('fr');
    if (action === 'type') ui.type('manual');
    if (action === 'file') await ui.load(new Blob(['new']));
    if (action === 'reset') ui.button('wbReset').emit('click');
    finish(new TextEncoder().encode('[]'));
    await reading;
    assert.equal(ui.first().value, { type: 'manual', file: 'new', reset: examples.saves.before }[action]);
  }
});

test('a file finishing in another tool updates only its original draft, even after a language change', async () => {
  const ui = mount();
  let finish;
  const pending = ui.load({ size: 2, arrayBuffer: () => new Promise(resolve => { finish = resolve; }) });
  ui.button('wbStrings').emit('click');
  ui.render('ja', 'strings');
  ui.button('wbSkill').emit('click');
  assert.deepEqual(ui.opened, ['localization-placeholders']);
  finish(new TextEncoder().encode('{}'));
  await pending;
  assert.equal(ui.first().value, examples.strings.pairs);
  assert.match(ui.root.textContent, /2:width:int/);
  assert.match(ui.root.textContent, /2 \/ 3/);
  ui.button('wbSaves').emit('click');
  assert.equal(ui.first().value, '{}');
  assert.ok(!ui.button('wbDownload'));
});

test('invalid UTF-8 is not silently substituted and a failed read cannot export the previous report', async () => {
  const ui = mount();
  await ui.load(new Blob([Uint8Array.of(0xff)]));
  assert.ok(ui.root.textContent.includes(ui.t('wbErrorRead')));
  assert.ok(!ui.button('wbDownload'));
  assert.equal(ui.first().attrs['aria-invalid'], 'true');
});

test('long JSON values have an explicit preview limit that does not affect downloads', () => {
  const value = 'x'.repeat(5000);
  const ui = mount(() => ({ ...report, candidates: { '/large': { before: null, after: value } } }));
  assert.ok(ui.root.textContent.includes(ui.t('wbPreview')));
  assert.ok(!ui.root.textContent.includes(value));
  ui.button('wbDownload').emit('click');
  assert.equal(JSON.parse(ui.downloads[0][1]).candidates['/large'].after, value);
});

test('an oversized file is refused before reading it and the text limit counts UTF-8 bytes', async () => {
  const ui = mount();
  await ui.load({ size: 1048577, arrayBuffer: () => assert.fail('oversized file read') });
  assert.ok(ui.root.textContent.includes(ui.t('wbErrorSize')));
  assert.ok(!ui.button('wbDownload'));
  ui.type('я'.repeat(524289));
  assert.ok(ui.root.textContent.includes(ui.t('wbErrorSize')));
  ui.type('{}');
  assert.ok(!ui.root.textContent.includes(ui.t('wbErrorSize')));
});
