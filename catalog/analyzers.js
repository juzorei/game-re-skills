// Standalone entry point for the offline catalog and Node's vm.
function analyzeLocal(tool, inputs) {
  'use strict';

  function fail(code, field, row) {
    const error = new Error(code);
    error.code = code;
    if (field !== undefined) error.field = field;
    if (row !== undefined) error.row = row;
    throw error;
  }

  const maxBytes = 1024 * 1024;
  const maxItems = 50000; // JSON values per document, frames per capture, or slots per worksheet.
  const isRecord = value => value !== null && typeof value === 'object' && !Array.isArray(value);

  function input(field, code) {
    const text = inputs?.[field];
    if (typeof text !== 'string') fail(code, field);
    if (text.length > maxBytes) fail('size', field);
    // TextEncoder is not a built-in in a bare vm context.
    if (text.length > maxBytes / 3) {
      let bytes = 0;
      for (const char of text) {
        const point = char.codePointAt(0);
        bytes += point < 128 ? 1 : point < 2048 ? 2 : point < 65536 ? 3 : 4;
        if (bytes > maxBytes) fail('size', field);
      }
    }
    return text;
  }

  // A JSON.parse reviver would see neither duplicate keys nor the original
  // numeric spelling. Decode only individual quoted strings with JSON.parse.
  function readJSON(field) {
    const worksheet = field === 'pairs';
    const source = input(field, worksheet ? 'pairs' : 'json');
    const atom = /true|false|null|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?|-?Infinity|NaN/y;
    let at = !worksheet && source.startsWith('\ufeff') ? 1 : 0;
    let line = 1, nodes = 0, pair;
    const reject = (code = 'json') => fail(code, field, worksheet ? pair : line);

    function space() {
      while (at < source.length) {
        const ch = source[at];
        if (ch === '\r') {
          if (source[at + 1] === '\n') at++;
          line++;
        } else if (ch === '\n') line++;
        else if (ch !== ' ' && ch !== '\t') break;
        at++;
      }
    }

    function quoted() {
      const start = at;
      if (source[at++] !== '"') reject();
      while (at < source.length) {
        const ch = source[at++];
        if (ch === '\\') at++;
        else if (ch === '"') {
          try { return JSON.parse(source.slice(start, at)); }
          catch { reject(); }
        }
      }
      reject();
    }

    function value(depth) {
      space();
      if (++nodes > maxItems) reject('size');
      const ch = source[at];
      if (ch === '"') return quoted();
      if (ch === '[' || ch === '{') {
        if (depth >= 64) reject('depth');
        const array = ch === '[';
        const result = array ? [] : Object.create(null);
        const end = array ? ']' : '}';
        at++;
        space();
        if (source[at] !== end) {
          for (;;) {
            if (array) {
              if (worksheet && depth === 0) pair = result.length + 1;
              result.push(value(depth + 1));
            } else {
              const key = quoted();
              if (Object.hasOwn(result, key)) reject('duplicate');
              space();
              if (source[at++] !== ':') reject();
              result[key] = value(depth + 1);
            }
            space();
            if (source[at] === end) break;
            if (source[at++] !== ',') reject();
            space();
          }
        }
        at++;
        if (depth === 0) pair = undefined;
        return result;
      }
      atom.lastIndex = at;
      const match = atom.exec(source);
      if (!match) reject();
      at = atom.lastIndex;
      const token = match[0];
      if (token === 'null') return null;
      if (token === 'true' || token === 'false') return token === 'true';
      // Integer literals only. Check the spelling before any conversion can round it.
      if (!/^-?\d+$/.test(token) || !Number.isSafeInteger(Number(token))) reject(worksheet ? 'pairs' : 'number');
      return Number(token);
    }

    const result = value(0);
    space();
    if (at !== source.length) reject();
    return result;
  }

  function saves() {
    const before = readJSON('before');
    const after = readJSON('after');
    const used = inputs.control !== '' && inputs.control !== undefined;
    const report = { control_used: used, candidates: {}, ambiguous: {}, control_changes: {} };
    const ancestors = new Set();

    // The CLI sorts the original keys by Unicode code point, not UTF-16 unit.
    function keyOrder(a, b) {
      for (let i = 0; i < a.length && i < b.length; i++) {
        const diff = a.codePointAt(i) - b.codePointAt(i);
        if (diff) return diff;
      }
      return a.length - b.length;
    }

    function compare(other, field) {
      const control = field === 'control';
      let pathUnits = 0;

      // Index control ancestors on the way up; carry a changed control parent
      // down the action tree. Siblings and textual key prefixes never overlap.
      function walk(a, b, path, overlap) {
        if (a === b) return false;
        pathUnits += path.length;
        if (pathUnits > 4 * maxBytes) fail('size', field);
        overlap ||= Object.hasOwn(report.control_changes, path);
        let changed = false;
        if (Array.isArray(a) && Array.isArray(b)) {
          for (let i = 0; i < Math.max(a.length, b.length); i++) {
            if (walk(a[i], b[i], `${path}/${i}`, overlap)) changed = true;
          }
        } else if (isRecord(a) && isRecord(b)) {
          const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
          for (const key of [...keys].sort(keyOrder)) {
            const token = key.replaceAll('~', '~0').replaceAll('/', '~1');
            if (walk(a[key], b[key], `${path}/${token}`, overlap)) changed = true;
          }
        } else {
          const delta = {};
          if (a !== undefined) delta.before = a;
          if (b !== undefined) delta.after = b;
          const group = control ? report.control_changes :
            overlap || ancestors.has(path) ? report.ambiguous : report.candidates;
          group[path] = delta;
          changed = true;
        }
        if (control && changed) ancestors.add(path);
        return changed;
      }
      walk(before, other, '', false);
    }
    if (used) compare(readJSON('control'), 'control');
    compare(after, 'after');
    return report;
  }

  // Python str.strip() includes a few control separators but not U+FEFF.
  function strip(text) {
    const space = /[\p{White_Space}\x1c-\x1f]/u;
    let start = 0, end = text.length;
    while (start < end && space.test(text[start])) start++;
    while (end > start && space.test(text[end - 1])) end--;
    return text.slice(start, end);
  }

  // Consume one record at a time. Embedded newlines count towards the physical
  // line number, and a final line break does not create a spurious empty row.
  function* csv(field) {
    const text = input(field, 'csv').replace(/^\ufeff/, '').replace(/\r\n?/g, '\n');
    let at = 0, line = 1;
    while (at < text.length) {
      const cells = [];
      for (;;) {
        let cell;
        if (text[at] === '"') {
          const start = ++at;
          for (;;) {
            if (at === text.length) fail('csv', field, line);
            if (text[at] === '\n') line++;
            if (text[at] === '"') {
              if (text[at + 1] !== '"') break;
              at++;
            }
            at++;
          }
          cell = text.slice(start, at++).replaceAll('""', '"');
        } else {
          const start = at;
          while (at < text.length && text[at] !== ',' && text[at] !== '\n') {
            if (text[at] === '"') fail('csv', field, line);
            at++;
          }
          cell = text.slice(start, at);
        }
        if (cells.length >= 256 || cell.length > 131072) fail('size', field, line);
        cells.push(cell);
        if (text[at] !== ',') break;
        at++;
      }
      if (at < text.length && text[at] !== '\n') fail('csv', field, line);
      yield { cells, row: line };
      at++;
      line++;
    }
  }

  function milliseconds(text, field, row) {
    const raw = strip(text);
    const value = Number(raw);
    if (!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(raw) || !Number.isFinite(value) || value <= 0) {
      fail(field === 'budget' ? 'budget' : 'frames', field, row);
    }
    return value;
  }

  function frames() {
    const budget = milliseconds(input('budget', 'budget'), 'budget');
    let scene, profile;

    function summarize(field) {
      const records = csv(field);
      const header = records.next().value;
      const names = header?.cells || [];
      const columns = ['scene', 'profile', 'frame_ms'].map(key => names.indexOf(key));
      if (columns.includes(-1) || new Set(names).size !== names.length) fail('columns', field, header?.row ?? 1);
      const [sceneIndex, profileIndex, durationIndex] = columns;
      const samples = [];
      let over = 0;
      for (const { cells, row } of records) {
        if (samples.length >= maxItems) fail('size', field, row);
        if (cells.length !== names.length) fail('csv', field, row);
        const name = strip(cells[sceneIndex]), quality = strip(cells[profileIndex]);
        const invalid = /[^\p{L}\p{M}\p{N}\p{P}\p{S} ]/u;
        if (!name || !quality || invalid.test(name) || invalid.test(quality)) fail('frames', field, row);
        if (scene === undefined) {
          scene = name;
          profile = quality;
        } else if (name !== scene || quality !== profile) fail('mismatch', field, row);
        const ms = milliseconds(cells[durationIndex], field, row);
        samples.push(ms);
        if (ms > budget) over++;
      }
      const n = samples.length;
      if (!n) fail('frames', field);
      samples.sort((a, b) => a - b);
      const low = samples[Math.floor((n - 1) / 2)], high = samples[Math.floor(n / 2)];
      return {
        frames: n, median_ms: low + (high - low) / 2,
        p95_ms: samples[Math.floor((95 * n - 1) / 100)],
        p99_ms: samples[Math.floor((99 * n - 1) / 100)],
        over_budget: over, over_budget_fraction: over / n,
      };
    }

    const baseline = summarize('baseline'), candidate = summarize('candidate');
    const delta = {};
    for (const metric of ['median_ms', 'p95_ms', 'p99_ms']) delta[metric] = candidate[metric] - baseline[metric];
    delta.over_budget_pp = 100 * (candidate.over_budget_fraction - baseline.over_budget_fraction);
    return { scene, profile, budget_ms: budget, baseline, candidate, delta };
  }

  // Like Counter subtraction, group repeated tokens by first occurrence on
  // the minuend side. The original ledgers retain their exact order.
  function difference(left, right) {
    const counts = new Map();
    for (const token of left) counts.set(token, (counts.get(token) || 0) + 1);
    for (const token of right) if (counts.has(token)) counts.set(token, counts.get(token) - 1);
    const result = [];
    for (const [token, count] of counts) {
      for (let i = 0; i < count; i++) result.push(token);
    }
    return result;
  }

  function strings() {
    const rows = readJSON('pairs');
    if (!Array.isArray(rows) || !rows.length) fail('pairs', 'pairs');
    const name = /\{([A-Za-z_][A-Za-z_0-9]*)\}/y;
    const spec = new RegExp(
      String.raw`%(?:(?<value>[1-9]\d{0,3})\$)?[-+ #0]*` +
      String.raw`(?:[1-9]\d*|(?<width>\*(?:[1-9]\d{0,3}\$)?))?` +
      String.raw`(?:\.(?:\d*|(?<precision>\*(?:[1-9]\d{0,3}\$)?)))?` +
      String.raw`(?<conversion>(?:hh|ll|[hljzt])?[diouxX]|[lL]?[aAeEfFgG]|l?[cs]|p)`, 'y');
    let total = 0;

    function slots(text, style, row) {
      const ledger = [], used = new Set();
      const named = style === 'named';
      const pattern = named ? name : spec;
      let numbered, highest = 0;
      function add(token) {
        if (++total > maxItems) fail('size', 'pairs', row);
        ledger.push(token);
      }
      function consume(position, role, conversion) {
        numbered ??= Boolean(position);
        if (Boolean(position) !== numbered) fail('format', 'pairs', row);
        const slot = numbered ? Number(position) : ledger.length + 1;
        used.add(slot);
        highest = Math.max(highest, slot);
        add(`${slot}:${role}:${conversion}`);
      }

      for (let at = 0; at < text.length;) {
        const ch = text[at];
        if (named ? ch !== '{' && ch !== '}' : ch !== '%') {
          at++;
          continue;
        }
        if (ch === text[at + 1]) {
          at += 2;
          continue;
        }
        pattern.lastIndex = at;
        const match = pattern.exec(text);
        if (!match) fail('format', 'pairs', row);
        at = pattern.lastIndex;
        if (named) add(match[1]);
        else {
          const { width, precision, value, conversion } = match.groups;
          if (width) consume(width.slice(1, -1), 'width', 'int');
          if (precision) consume(precision.slice(1, -1), 'precision', 'int');
          consume(value, 'value', conversion);
        }
      }
      if (used.size !== highest) fail('format', 'pairs', row);
      return ledger;
    }

    let different = 0;
    const ids = new Set();
    const pairs = rows.map((pair, index) => {
      const row = index + 1;
      if (!isRecord(pair) || Object.keys(pair).length !== 4) fail('pairs', 'pairs', row);
      for (const key of ['id', 'style', 'source', 'target']) {
        const value = pair[key];
        if (typeof value !== 'string' || /[\0\p{Cs}]/u.test(value)) fail('pairs', 'pairs', row);
        if (value.length > 32768 || (value.length > 16384 && [...value].length > 16384)) fail('size', 'pairs', row);
      }
      const { id, style } = pair;
      if (!strip(id) || ids.has(id) || !['named', 'printf'].includes(style)) fail('pairs', 'pairs', row);
      ids.add(id);
      const source = slots(pair.source, style, row), target = slots(pair.target, style, row);
      const removed = difference(source, target), added = difference(target, source);
      if (removed.length || added.length) different++;
      return { id, style, source, target, removed, added };
    });
    return { different, pairs };
  }

  if (tool === 'saves') return saves();
  if (tool === 'frames') return frames();
  if (tool === 'strings') return strings();
  fail('format');
}
