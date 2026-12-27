'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'catalog/analyzers.js'), 'utf8');
const context = {};
vm.runInNewContext(source, context, { timeout: 1000 });
assert.equal(typeof context.analyzeLocal, 'function');

function analyze(tool, inputs) {
  return JSON.parse(JSON.stringify(context.analyzeLocal(tool, inputs)));
}

function error(tool, inputs, code, field, row) {
  assert.throws(() => context.analyzeLocal(tool, inputs), err => {
    assert.equal(err.code, code);
    if (field !== undefined) assert.equal(err.field, field);
    if (row !== undefined) assert.equal(err.row, row);
    return true;
  });
}

const asset = (...parts) => fs.readFileSync(path.join(root, ...parts), 'utf8');

test('save report matches the standalone CLI shape, with and without a control', () => {
  const before = asset('skills', 'savegame-diff', 'assets', 'before.json');
  const after = asset('skills', 'savegame-diff', 'assets', 'after.json');
  const control = asset('skills', 'savegame-diff', 'assets', 'idle.json');
  assert.deepEqual(analyze('saves', { before, after, control: '' }), {
    control_used: false,
    candidates: { '/elapsed': { before: 30, after: 35 }, '/player/coins': { before: 7, after: 8 } },
    ambiguous: {},
    control_changes: {},
  });
  assert.deepEqual(analyze('saves', { before, after, control }), {
    control_used: true,
    candidates: { '/player/coins': { before: 7, after: 8 } },
    ambiguous: { '/elapsed': { before: 30, after: 35 } },
    control_changes: { '/elapsed': { before: 30, after: 36 } },
  });
});

test('save diff keeps positional arrays, escaped pointers, null and boolean types', () => {
  const report = analyze('saves', {
    before: '{"a/b~":[true,null],"gone":null}',
    after: '{"a/b~":[1],"new":null}',
  });
  assert.deepEqual(report.candidates, {
    '/a~1b~0/0': { before: true, after: 1 },
    '/a~1b~0/1': { before: null },
    '/gone': { before: null },
    '/new': { after: null },
  });
});

test('save pointers follow Python code point order and retain empty tokens', () => {
  const report = analyze('saves', {
    before: '{"":[]}', after: '{"\\ud800\\udc00":1,"\\ue000":2,"":[null]}', control: '',
  });
  assert.deepEqual(Object.keys(report.candidates), ['//0', '/\ue000', '/\u{10000}']);
});

test('save JSON rejects syntax errors, duplicate members, excess depth and unsafe numbers', () => {
  error('saves', { before: '{', after: '{}' }, 'json', 'before');
  error('saves', { before: '{"x":1,"x":2}', after: '{}' }, 'duplicate', 'before');
  error('saves', { before: `${'['.repeat(66)}0${']'.repeat(66)}`, after: '[]' }, 'depth', 'before');
  error('saves', { before: '{"x":0.10000000000000001}', after: '{}' }, 'number', 'before');
  error('saves', { before: '{"x":1e400}', after: '{}' }, 'number', 'before');
  error('saves', { before: '{"x":9007199254740993}', after: '{}' }, 'number', 'before');
});

test('control overlap works in both directions, not for siblings or partial key prefixes', () => {
  const inputs = Object.freeze({
    before: '{"a":{"n":1},"ab":0,"b":{"n":1},"c":{"m":1}}',
    after: '{"a":{"n":2},"ab":1,"b":null,"c":{"m":2}}',
    control: '{"ab":0,"b":{"n":2},"c":{"m":1,"x":2}}',
  });
  const report = analyze('saves', inputs);
  assert.deepEqual(Object.keys(report.ambiguous), ['/a/n', '/b']);
  assert.deepEqual(Object.keys(report.candidates), ['/ab', '/c/m']);
  assert.deepEqual(report.control_changes['/a'], { before: { n: 1 } });
  assert.deepEqual(analyze('saves', inputs), report);
  const root = analyze('saves', { before: '[1]', after: '{"0":1}', control: 'null' });
  assert.deepEqual(root.ambiguous, { '': { before: [1], after: { 0: 1 } } });
});

test('save JSON accepts safe integer limits, BOM and inert data including special keys', () => {
  const report = analyze('saves', {
    before: '\ufeff{"n":9007199254740991,"__proto__":{"x":1}}',
    after: '{"n":-9007199254740991,"__proto__":{"x":2},"constructor":"globalThis.pwned = true"}',
  });
  assert.deepEqual(report.candidates, {
    '/__proto__/x': { before: 1, after: 2 },
    '/constructor': { after: 'globalThis.pwned = true' },
    '/n': { before: 9007199254740991, after: -9007199254740991 },
  });
  assert.equal(context.pwned, undefined);
});

test('JSON diagnostics identify the physical line, including escaped duplicate keys', () => {
  const base = { before: '{}', after: '{}' };
  error('saves', { ...base, control: '{\r\n "x":1,\r\n "\\u0078":2}' }, 'duplicate', 'control', 3);
  for (const after of ['[1,]', '{} []', '{"x":}', '"\\x20"', '{"unterminated']) {
    error('saves', { ...base, after }, 'json', 'after');
  }
  for (const after of ['NaN', 'Infinity', '-Infinity', '1.5', '1e-400', '-9007199254740992']) {
    error('saves', { ...base, after }, 'number', 'after');
  }
});

test('frame report matches the normalized CLI without details', () => {
  const report = analyze('frames', {
    baseline: asset('skills', 'frame-time-regression', 'assets', 'baseline.csv'),
    candidate: asset('skills', 'frame-time-regression', 'assets', 'candidate.csv'),
    budget: '16',
  });
  assert.deepEqual(report, {
    scene: 'harbor',
    profile: 'high',
    budget_ms: 16,
    baseline: { frames: 20, median_ms: 12, p95_ms: 16, p99_ms: 20, over_budget: 1, over_budget_fraction: 0.05 },
    candidate: { frames: 20, median_ms: 12, p95_ms: 24, p99_ms: 42, over_budget: 2, over_budget_fraction: 0.1 },
    delta: { median_ms: 0, p95_ms: 8, p99_ms: 22, over_budget_pp: 5 },
  });
});

test('CSV reader handles quoted commas, escaped quotes, BOM and embedded newlines', () => {
  const baseline = '\ufeffscene,profile,frame_ms\r\n"dock,west","ultra ""wide""",10\r\n';
  const candidate = 'frame_ms,profile,scene\n12,"ultra ""wide""","dock,west"\n';
  const report = analyze('frames', { baseline, candidate, budget: '11' });
  assert.equal(report.scene, 'dock,west');
  assert.equal(report.profile, 'ultra "wide"');
  assert.equal(report.delta.median_ms, 2);
  const multiline = analyze('frames', {
    baseline: 'scene,profile,frame_ms,note\ns,p,10,"two\nlines"\n',
    candidate: 'scene,profile,frame_ms\ns,p,11\n',
    budget: '11',
  });
  assert.equal(multiline.scene, 's');
  assert.equal(multiline.candidate.over_budget, 0);
});

test('frame comparison uses strict budgets, midpoint median, nearest rank and independent lengths', () => {
  const baseline = 'scene,profile,frame_ms\n s ,p,40\ns,p,10\ns,p,30\ns,p,20';
  const candidate = 'scene,profile,frame_ms\r' + Array.from({ length: 100 }, (_, i) => `s,p,${100 - i}`).join('\r');
  const report = analyze('frames', { baseline, candidate, budget: '3e1' });
  assert.equal(report.baseline.median_ms, 25);
  assert.equal(report.baseline.over_budget_fraction, .25);
  assert.equal(report.candidate.median_ms, 50.5);
  assert.equal(report.candidate.p95_ms, 95);
  assert.equal(report.candidate.p99_ms, 99);
  assert.equal(report.delta.over_budget_pp, 100 * (.7 - .25));
});

test('frames distinguish budget, numeric, CSV, columns, empty frames and context errors', () => {
  const valid = 'scene,profile,frame_ms\ns,p,10\n';
  for (const value of ['nope', '-1', '', 'nan', '1e999', '0x10', '0', '.']) {
    error('frames', { baseline: valid, candidate: `scene,profile,frame_ms\ns,p,${value}\n`, budget: '16' }, 'frames', 'candidate', 2);
    error('frames', { baseline: valid, candidate: valid, budget: value }, 'budget', 'budget');
  }
  for (const data of ['s,p,"10', 's,p,"10"x', 's,p,10,extra', 's,p', '\n']) {
    error('frames', { baseline: valid, candidate: `scene,profile,frame_ms\n${data}`, budget: '16' }, 'csv', 'candidate', 2);
  }
  error('frames', { baseline: valid, candidate: 'scene,profile,frame_ms\n"two\nlines",p,10', budget: '16' }, 'frames', 'candidate', 3);
  error('frames', { baseline: valid, candidate: valid + 's,q,2', budget: '16' }, 'mismatch', 'candidate', 3);
  error('frames', { baseline: 'scene,profile,frame_ms,scene\n', candidate: valid, budget: '16' }, 'columns', 'baseline', 1);
  error('frames', { baseline: valid, candidate: 'scene,profile,ms\ns,p,10\n', budget: '16' }, 'columns', 'candidate', 1);
  error('frames', { baseline: valid, candidate: 'scene,profile,frame_ms\n', budget: '16' }, 'frames', 'candidate');
  error('frames', { baseline: valid, candidate: 'scene,profile,frame_ms\nt,p,10\n', budget: '16' }, 'mismatch', 'candidate', 2);
  error('frames', { baseline: valid, candidate: valid, budget: '0' }, 'budget', 'budget');
});

test('string report matches named and printf slot ledgers and preserves multiplicity', () => {
  const report = analyze('strings', { pairs: asset('skills', 'localization-placeholders', 'assets', 'offers.json') });
  assert.equal(report.different, 2);
  const [price, count, crate] = report.pairs;
  assert.deepEqual(price.source, ['1:value:s', '2:width:int', '3:precision:int', '4:value:f']);
  assert.deepEqual(price.target, ['2:width:int', '3:precision:int', '4:value:f', '1:value:s']);
  assert.deepEqual(count.removed, ['1:value:s', '2:value:d']);
  assert.deepEqual(count.added, ['1:value:d', '2:value:s']);
  assert.deepEqual(crate.removed, ['n']);
  assert.deepEqual(crate.added, ['num']);
});

test('string differences group repeats by first occurrence and retain conversion lengths and roles', () => {
  const pairs = JSON.stringify([
    { id: '__proto__', style: 'named', source: '{{literal}}{b}{a}{b}{constructor}', target: '{constructor}' },
    { id: 'price', style: 'printf', source: '%+08.2f %lld %%', target: '%2$lld %1$f' },
  ]);
  const report = analyze('strings', { pairs });
  assert.equal(report.different, 1);
  assert.deepEqual(report.pairs[0].removed, ['b', 'b', 'a']);
  assert.deepEqual(report.pairs[1].source, ['1:value:f', '2:value:lld']);
  const hints = analyze('strings', { pairs: asset('skills', 'localization-placeholders', 'assets', 'hints.json') });
  assert.equal(hints.different, 2);
  assert.deepEqual(hints.pairs[0].removed, ['1:precision:int']);
  assert.deepEqual(hints.pairs[1].added, ['door']);
});

test('string parser rejects schema, id, encoding and dialect errors with a one-based pair index', () => {
  error('strings', { pairs: '[]' }, 'pairs', 'pairs');
  error('strings', { pairs: '\ufeff[]' }, 'json', 'pairs');
  error('strings', { pairs: '[{"id":"a","id":"b","style":"named","source":"","target":""}]' }, 'duplicate', 'pairs', 1);
  const item = { id: 'a', style: 'named', source: '', target: '' };
  for (const bad of [item, {}, null, { id: ' ' }, { style: 'icu' }, { extra: '' }, { target: '\0' }, { target: '\ud800' }, { source: 1 }]) {
    const row = bad === item || bad === null || !Object.keys(bad).length ? bad : { ...item, id: 'b', ...bad };
    error('strings', { pairs: JSON.stringify([item, row]) }, 'pairs', 'pairs', 2);
  }
});

test('string syntax errors reject mixed positions, gaps, unsafe conversions and unsupported braces', () => {
  for (const [style, invalid] of Object.entries({
    named: ['{name.x}', '}', '{{{', '{}', '{0}', '{x:d}'],
    printf: ['%n', '%', '%1$s %d', '%0$s', '%2$d', '%*2$f', '%lls', '%10000$d'],
  })) {
    for (const target of invalid) {
      const pairs = JSON.stringify([{ id: 'a', style, source: '', target }]);
      error('strings', { pairs }, 'format', 'pairs', 1);
    }
  }
});

test('public entry point rejects bad tool and input types with stable Error codes', () => {
  error('unknown', {}, 'format');
  error('saves', { before: {}, after: '{}' }, 'json', 'before');
  error('frames', { baseline: {}, candidate: '', budget: '16' }, 'csv', 'baseline');
  error('frames', { baseline: '', candidate: '', budget: 16 }, 'budget', 'budget');
  error('strings', { pairs: 5 }, 'pairs', 'pairs');
});

test('bounded inputs fail with size code before analysis', () => {
  error('saves', { before: ' '.repeat(1024 * 1024 + 1), after: '{}' }, 'size', 'before');
  error('strings', { pairs: `[{"id":"x","style":"named","source":"${'a'.repeat(16385)}","target":""}]` }, 'size', 'pairs', 1);
  error('strings', { pairs: 'я'.repeat(524289) }, 'size', 'pairs');
  error('saves', { before: JSON.stringify(Array(50000).fill(0)), after: '[]' }, 'size', 'before');
  const save = value => JSON.stringify({ ['x'.repeat(10000)]: Array(500).fill(value) });
  error('saves', { before: save(1), after: save(2) }, 'size', 'after');
  const baseline = 'scene,profile,frame_ms\n' + 's,p,10\n'.repeat(50001);
  error('frames', { baseline, candidate: '', budget: '16' }, 'size', 'baseline', 50002);
  const pairs = JSON.stringify(Array.from({ length: 7 }, (_, i) => ({
    id: String(i), style: 'printf', source: '%d'.repeat(8000), target: '',
  })));
  error('strings', { pairs }, 'size', 'pairs', 7);
});
