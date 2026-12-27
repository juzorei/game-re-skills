const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const catalogFile = file => path.join(__dirname, '../catalog', file);
const script = catalogFile('toolkit.js');
const source = fs.existsSync(script) ? fs.readFileSync(script, 'utf8') : '';
const [save, csv, placeholders] = ['savegame-diff', 'csv-dialect-check', 'localization-placeholders'];
const catalog = { version: '1.0', skills: [save, csv, placeholders].map(name => ({
  name, description: { en: `About ${name}`, ru: `Описание ${name}` }
})) };
const byName = new Map(catalog.skills.map(skill => [skill.name, skill]));

// Exercise the public controller and actual event handlers without a browser or DOM dependency.
function mount({ stored = null, failRead = false, failWrite = false } = {}) {
  const effects = { stored, changes: [], writes: 0, notices: [], copies: [], files: [], links: [], opened: [], visits: 0 };
  const document = { documentElement: { lang: 'en' } };
  function el(tag, className = '', text = '') {
    const handlers = {}, attributes = {};
    return {
      tag, className, children: [], value: '', disabled: false,
      get textContent() { return text + this.children.map(child => child.textContent).join(''); },
      set textContent(value) { text = String(value); this.children = []; },
      set innerHTML(_) { assert.fail('Use text nodes, not HTML'); },
      append(...nodes) { this.children.push(...nodes); },
      replaceChildren(...nodes) { text = ''; this.children = nodes; },
      setAttribute(key, value) { attributes[key] = String(value); },
      getAttribute(key) { return attributes[key]; },
      addEventListener(type, handler) { handlers[type] = handler; },
      focus() { document.activeElement = this; },
      dispatch(type, event = {}) {
        assert.ok(handlers[type], `Expected a ${type} handler on ${tag}`);
        handlers[type]({ target: this, preventDefault() {}, ...event });
      }
    };
  }
  document.createElementNS = (_, tag) => el(tag);
  const root = el('section');
  const context = vm.createContext({ document, localStorage: {
    getItem() { if (failRead) throw Error('Storage unavailable'); return effects.stored; },
    setItem(key, value) {
      if (failWrite) throw Error('No space');
      effects.writes++;
      effects.stored = value;
    }
  }});
  vm.runInContext(source, context);
  assert.equal(typeof context.createToolkit, 'function');
  const kit = context.createToolkit({
    root, catalog, byName, el,
    t: key => key === 'kitDefault' && document.documentElement.lang === 'ru' ? 'Мой набор' : key,
    download: (name, value, mime) => effects.files.push({ name, value, mime }),
    shareURL(names) { effects.links.push([...names]); return '#set=' + names.join(','); },
    copyText: (button, value) => effects.copies.push({ button, value }),
    announce: message => effects.notices.push(message),
    openSkill: name => effects.opened.push(name), goCatalog: () => effects.visits++,
    onChange: (...args) => effects.changes.push(args)
  });
  function nodes(node) { return [node, ...node.children.flatMap(nodes)]; }
  const all = tag => nodes(root).filter(node => node.tag === tag);
  const button = label => all('button').find(node => (node.getAttribute('aria-label') || node.textContent) === label);
  function click(label) {
    const node = button(label);
    assert.ok(node && !node.disabled, `Expected enabled button: ${label}`);
    node.dispatch('click');
    return node;
  }
  function submit(name) {
    all('input')[0].value = name;
    all('form')[0].dispatch('submit');
  }
  return { kit, root, effects, document, all, button, click, submit };
}

test('only known IDs are added, once per list and in insertion order; no-op changes do not write', () => {
  const { kit, effects } = mount();
  assert.equal(kit.title(), 'kitDefault');
  assert.equal(kit.count(), 0);
  kit.toggle('__proto__');
  kit.addMany([null, 0, 'missing', { name: csv }]);
  assert.equal(effects.writes, 0);
  kit.addMany([save, csv, save, 'missing']);
  kit.addMany([csv]);
  assert.equal(kit.has(save), true);
  assert.equal(kit.count(), 2);
  assert.equal(effects.writes, 1);
  kit.toggle(save);
  assert.equal(kit.has(save), false);
  kit.toggle(placeholders);
  assert.equal(kit.count(), 2);
  assert.deepEqual(effects.changes, [[], [], []]);
  const loaded = mount({ stored: effects.stored });
  loaded.kit.render('');
  assert.equal(loaded.kit.count(), 2);
  assert.ok(loaded.kit.has(csv) && loaded.kit.has(placeholders));
  assert.equal(loaded.effects.writes, 0);
});

test('named lists can be created, renamed, selected, restored and explicitly deleted', () => {
  const { kit, effects, all, click, submit, document, root } = mount();
  kit.render('');
  kit.toggle(save);
  click('kitNew');
  assert.equal(document.activeElement, all('input')[0]);
  submit('   ');
  assert.match(root.textContent, /kitNameRequired/);
  submit('  CSV  ');
  assert.equal(kit.title(), 'CSV');
  assert.equal(kit.count(), 0);
  kit.addMany([csv]);
  click('kitRename');
  submit('kitDefault');
  assert.match(root.textContent, /kitNameTaken/);
  submit('Tables');
  const loaded = mount({ stored: effects.stored });
  assert.equal(loaded.kit.title(), 'Tables');
  assert.equal(loaded.kit.has(csv), true);
  const select = all('select')[0];
  select.value = '0';
  select.dispatch('change');
  assert.equal(document.activeElement, all('select')[0]);
  assert.ok(kit.has(save) && !kit.has(csv));
  assert.equal(mount({ stored: effects.stored }).kit.has(save), true);
  click('kitDelete');
  click('kitCancel');
  assert.equal(kit.count(), 1);
  click('kitDelete');
  click('kitConfirmDelete');
  assert.equal(kit.title(), 'Tables');
  assert.equal(kit.has(csv), true);
  assert.equal(all('option').length, 1);
  assert.equal(effects.changes.length, 6);
});

test('opening a share link only previews vetted IDs; accepting merges without replacing the active list', () => {
  const { kit, effects, root, click, button } = mount();
  kit.addMany([placeholders, save]);
  const before = effects.stored;
  kit.render(`${save},${csv},${save},<img>,__proto__,unknown`);
  assert.match(root.textContent, /kitPreview/);
  assert.match(root.textContent, /csv-dialect-check/);
  assert.doesNotMatch(root.textContent, /<img>|__proto__|unknown|localization-placeholders/);
  assert.equal(button(`kitRemove: ${save}`), undefined);
  assert.equal(kit.count(), 2);
  assert.equal(kit.has(csv), false);
  assert.equal(effects.stored, before);
  assert.equal(effects.writes, 1);
  click('kitAccept');
  assert.equal(kit.count(), 3);
  assert.ok(kit.has(placeholders) && kit.has(csv));
  assert.equal(effects.writes, 2);
  assert.deepEqual(effects.changes, [[], [true]]);
  assert.doesNotMatch(root.textContent, /kitPreview/);
});

test('empty or dismissed previews never update storage or expose an empty command', () => {
  const { kit, effects, root, button, click } = mount();
  kit.render('unknown,,constructor');
  assert.match(root.textContent, /kitUnavailable/);
  assert.equal(button('kitAccept'), undefined);
  assert.doesNotMatch(root.textContent, /npx/);
  click('kitDismiss');
  kit.render(save);
  click('kitDismiss');
  assert.equal(effects.writes, 0);
  assert.equal(kit.count(), 0);
  assert.deepEqual(effects.changes, [[true], [true]]);
});

test('catalog navigation and per-row removal work without an external rerender', () => {
  const { kit, all, click, effects, document } = mount();
  kit.render('');
  assert.equal(all('code').length, 0);
  click('kitBrowse');
  assert.equal(effects.visits, 1);
  kit.addMany([csv, save]);
  click(csv);
  assert.deepEqual(effects.opened, [csv]);
  click(`kitRemove: ${csv}`);
  assert.equal(kit.count(), 1);
  assert.equal(document.activeElement.getAttribute('aria-label'), `kitRemove: ${save}`);
  click(`kitRemove: ${save}`);
  assert.equal(kit.count(), 0);
  assert.equal(document.activeElement.textContent, 'kitBrowse');
});

test('copy and export are explicit and include only the selected list; Markdown escapes user names', () => {
  const { kit, effects, click, submit, all } = mount();
  kit.addMany([placeholders]);
  kit.render('');
  click('kitNew');
  const name = '[Tables](x) <b>';
  submit(name);
  kit.addMany([save, csv, save, 'not-a-skill']);
  const command = `npx skills add juzorei/game-re-skills --skill ${save} ${csv}`;
  assert.equal(all('code')[0].textContent, command);
  assert.equal(effects.files.length + effects.copies.length + effects.links.length, 0);
  const copy = click('kitCopyCommand');
  assert.deepEqual(effects.copies[0], { button: copy, value: command });
  const share = click('kitShare');
  assert.deepEqual(effects.copies[1], { button: share, value: `#set=${save},${csv}` });
  assert.deepEqual(effects.links, [[save, csv]]);
  click('kitJson');
  click('kitMarkdown');
  const [json, md] = effects.files;
  assert.match(json.name, /\.json$/);
  assert.match(json.mime, /^application\/json/);
  assert.equal(JSON.parse(json.value).title, name);
  assert.deepEqual(JSON.parse(json.value).skills, [save, csv]);
  assert.match(md.name, /\.md$/);
  assert.match(md.mime, /^text\/markdown/);
  assert.ok(md.value.includes(command));
  assert.doesNotMatch(md.value, /\[Tables\]\(x\)|<b>|localization-placeholders|not-a-skill/);
});

test('stored names stay text, invalid IDs and malformed rows are dropped, bad JSON is nonfatal', () => {
  const stored = JSON.stringify({ active: 20, lists: [null, { title: '<b>Tables</b>',
    skills: [save, '<img>', csv, save, null, '__proto__'] }, { title: 2, skills: 'bad' }] });
  const { kit, all, root, effects } = mount({ stored });
  kit.render('');
  assert.equal(all('option').length, 1);
  assert.equal(kit.title(), '<b>Tables</b>');
  assert.equal(kit.count(), 2);
  assert.doesNotMatch(root.textContent, /<img>|__proto__/);
  assert.equal(effects.writes, 0);
  for (const bad of ['{', 'null', '{}', '{"lists":[]}']) {
    const fallback = mount({ stored: bad });
    fallback.kit.render('');
    assert.equal(fallback.kit.count(), 0);
    assert.equal(fallback.effects.writes, 0);
    fallback.kit.toggle(csv);
    assert.equal(fallback.kit.has(csv), true);
  }
});

test('unreadable or partially recoverable storage stays untouched; valid selections remain exportable', () => {
  const list = { title: 'Tables', skills: [save] };
  const cases = [
    ['{', []], ['null', []], ['{"lists":[]}', []],
    [JSON.stringify({ active: 1, lists: [null, list] }), [save]],
    [JSON.stringify({ active: 0, lists: [list, { title: 'Bad', skills: 'bad' }] }), [save]],
    [JSON.stringify({ active: 0, lists: [{ title: 'Tables', skills: [save, 'missing'] }] }), [save]],
    [JSON.stringify({ active: 0, lists: [{ title: 'Tables', skills: [save, save] }] }), [save]],
    [JSON.stringify({ active: 3, lists: [list] }), [save]],
    [JSON.stringify({ active: 0, lists: [{ title: '  Tables ', skills: [save] }] }), [save]]
  ];
  for (const [stored, recovered] of cases) {
    const { kit, effects, root, click } = mount({ stored });
    kit.render('');
    assert.match(root.textContent, /kitUnreadable/, stored);
    kit.toggle(csv);
    kit.addMany([placeholders]);
    kit.render('');
    assert.equal(effects.writes, 0, stored);
    assert.equal(effects.stored, stored);
    assert.match(root.textContent, /kitUnreadable/);
    assert.match(effects.notices.at(-1), /kitUnreadable/);
    click('kitJson');
    assert.deepEqual(JSON.parse(effects.files[0].value).skills, [...recovered, csv, placeholders]);
  }
});

test('before every write, compare with the last loaded or saved bytes, including a removed or newly created key', () => {
  const initial = JSON.stringify({ lists: [{ skills: [save], title: 'Tables' }], active: 0 }, null, 2);
  const other = JSON.stringify({ active: 0, lists: [{ title: 'Other tab', skills: [placeholders] }] });
  for (const [stored, external] of [[null, other], [initial, other], [initial, null]]) {
    const { kit, effects, root, click } = mount({ stored });
    kit.render('');
    effects.stored = external;
    kit.toggle(csv);
    kit.toggle(placeholders);
    assert.equal(effects.writes, 0);
    assert.equal(effects.stored, external);
    assert.match(root.textContent, /kitConflict/);
    assert.match(effects.notices.at(-1), /kitConflict/);
    click('kitJson');
    assert.deepEqual(JSON.parse(effects.files[0].value).skills, stored ? [save, csv, placeholders] : [csv, placeholders]);
  }
  const { kit, effects, root } = mount({ stored: initial });
  kit.render('');
  kit.toggle(csv);
  kit.toggle(save);
  assert.equal(effects.writes, 2);
  effects.stored = other;
  kit.toggle(placeholders);
  assert.equal(effects.writes, 2);
  assert.equal(effects.stored, other);
  assert.match(root.textContent, /kitConflict/);
});

test('memory-only acceptance preserves the source link; dismissal and durable acceptance use one argument', () => {
  for (const options of [{ failRead: true }, { failWrite: true }, { stored: '{' }, { conflict: true }]) {
    const { kit, effects, click } = mount(options);
    kit.render(save);
    if (options.conflict) effects.stored = JSON.stringify({ active: 0, lists: [{ title: 'Other', skills: [csv] }] });
    const before = effects.stored;
    click('kitAccept');
    assert.deepEqual(effects.changes, [[true, true]]);
    assert.equal(kit.has(save), true);
    kit.render(save);
    click('kitAccept');
    kit.render(csv);
    click('kitDismiss');
    assert.deepEqual(effects.changes, [[true, true], [true, true], [true]]);
    assert.equal(effects.stored, before);
    assert.equal(effects.writes, 0);
  }
  const { kit, click, effects } = mount();
  kit.render(save);
  click('kitAccept');
  kit.render(save);
  click('kitAccept');
  assert.deepEqual(effects.changes, [[true], [true]]);
  assert.equal(effects.writes, 1);
  effects.stored = null;
  kit.render(save);
  click('kitAccept');
  assert.deepEqual(effects.changes.at(-1), [true, true]);
  assert.equal(effects.stored, null);
});

for (const mode of ['kitNew', 'kitRename']) {
  test(`${mode} preserves the unsaved input across language changes without stealing focus`, () => {
    const { kit, all, click, effects, document } = mount();
    kit.toggle(save);
    kit.render('');
    click(mode);
    const draft = '  Таблицы  ';
    all('input')[0].value = draft;
    const languages = {};
    document.activeElement = languages;
    document.documentElement.lang = 'ru';
    kit.render('');
    assert.equal(all('input').length, 1);
    assert.equal(all('input')[0].value, draft);
    assert.equal(document.activeElement, languages);
    assert.equal(kit.title(), 'Мой набор');
    assert.equal(effects.writes, 1);
    all('form')[0].dispatch('submit');
    assert.equal(kit.title(), 'Таблицы');
    assert.equal(kit.has(save), mode === 'kitRename');
    assert.equal(effects.writes, 2);
    kit.render('');
    assert.equal(all('input').length, 0);
    click(mode);
    all('input')[0].value = '';
    document.documentElement.lang = 'en';
    kit.render('');
    assert.equal(all('input')[0].value, '');
    click('kitCancel');
    kit.render('');
    assert.equal(all('input').length, 0);
    assert.equal(effects.writes, 2);
  });
}

for (const failure of ['failRead', 'failWrite']) {
  test(`storage ${failure} keeps an editable session and shows a warning`, () => {
    const { kit, root, effects } = mount({ [failure]: true });
    kit.render('');
    kit.toggle(save);
    kit.render('');
    assert.match(root.textContent, /kitMemory/);
    assert.equal(kit.has(save), true);
    assert.equal(effects.writes, 0);
    kit.toggle(save);
    assert.equal(kit.count(), 0);
  });
}

test('render follows the current language without persisting translated default names', () => {
  const { kit, document, root, effects } = mount();
  kit.toggle(save);
  kit.render('');
  assert.match(root.textContent, /About savegame-diff/);
  document.documentElement.lang = 'ru';
  kit.render('');
  assert.equal(kit.title(), 'Мой набор');
  assert.match(root.textContent, /Описание savegame-diff/);
  assert.equal(effects.writes, 1);
});

test('all eight locales have the same nonempty kit-only string keys and cover UI references', () => {
  const file = catalogFile('locales/toolkit.json');
  assert.ok(fs.existsSync(file), 'Missing toolkit translations');
  const locales = JSON.parse(fs.readFileSync(file, 'utf8'));
  assert.deepEqual(Object.keys(locales).sort(), ['en', 'ru', 'es', 'pt-BR', 'de', 'fr', 'zh-CN', 'ja'].sort());
  const expected = Object.keys(locales.en).sort();
  const keys = new Set(Array.from(source.matchAll(/['"](kit[A-Z]\w*)['"]/g), match => match[1]));
  assert.deepEqual([...keys].sort(), expected);
  for (const [lang, messages] of Object.entries(locales)) {
    assert.deepEqual(Object.keys(messages).sort(), expected, lang);
    for (const [key, text] of Object.entries(messages)) {
      assert.match(key, /^kit[A-Z]/);
      assert.ok(typeof text === 'string' && text.trim(), `${lang}.${key}`);
    }
  }
});
