function createWorkbench(options) {
  'use strict';

  const { root, t, el, examples, openSkill, chooseTool, download } = options;
  const tools = {
    saves: { name: 'wbSaves', title: 'wbSaveTitle', hint: 'wbSaveHint', skill: 'savegame-diff',
      fields: ['before', 'after', 'control'], show: showSaves },
    frames: { name: 'wbFrames', title: 'wbFrameTitle', hint: 'wbFrameHint', skill: 'frame-time-regression',
      fields: ['baseline', 'candidate', 'budget'], show: showFrames },
    strings: { name: 'wbStrings', title: 'wbStringTitle', hint: 'wbStringHint', skill: 'localization-placeholders',
      fields: ['pairs'], show: showPairs }
  };
  const drafts = new Map();
  let active;
  const limit = 1024 * 1024;
  const tooLarge = text => text.length > limit || (text.length > limit / 3 && new TextEncoder().encode(text).length > limit);
  const capital = key => key[0].toUpperCase() + key.slice(1);
  const fieldName = key => t('wb' + capital(key));

  function button(cls, text, click) {
    const node = el('button', cls, text);
    node.type = 'button';
    node.addEventListener('click', click);
    return node;
  }

  function svg(tag, attrs) {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    return node;
  }

  function icon(id) {
    const node = svg('svg', { class: 'icon', 'aria-hidden': true });
    node.append(svg('use', { href: '#i-' + id }));
    return node;
  }

  function errorText(tool, { code, field, row }) {
    const parts = [];
    if (tools[tool].fields.includes(field)) parts.push(fieldName(field));
    if (row != null) parts.push(`${t(tool === 'strings' ? 'wbPair' : 'wbRow')} ${row}`);
    if (tool === 'frames' && code === 'number') code = 'frames';
    if (tool === 'strings' && row != null && (code === 'size' || code === 'duplicate')) code = 'pair' + capital(code);
    const text = typeof code === 'string' && code && t('wbError' + capital(code));
    parts.push(text || t('wbErrorUnknown'));
    return parts.join(': ');
  }

  function analyze(draft) {
    draft.report = draft.error = null;
    if (draft.pending.size || draft.issues.size) return;
    try {
      draft.report = analyzeLocal(draft.tool, { ...draft.values });
    } catch (error) {
      draft.error = error;
    }
  }

  function change(draft, key, value) {
    // Selecting a control file claims the field immediately, even while it is reading.
    const clearExample = draft.sample && (key === 'before' || key === 'after');
    if (clearExample) draft.values.control = '';
    draft.pending.delete(key);
    draft.issues.delete(key);
    draft.sample = false;
    draft.report = draft.error = null;
    draft.values[key] = value;
    if (tooLarge(value)) draft.issues.set(key, 'size');
    return clearExample ? 'control' : null;
  }

  // A new read or an edit supersedes only this field. Navigation can replace the
  // DOM while a read is in flight, so update the draft and notify its current view.
  async function loadFile(draft, key, file) {
    if (!file) return;
    const cleared = change(draft, key, draft.values[key]);
    const request = {};
    draft.pending.set(key, request);
    if (active.draft === draft) active.refresh(cleared);
    try {
      if (file.size > limit) {
        draft.issues.set(key, 'size');
      } else {
        const bytes = await file.arrayBuffer();
        if (draft.pending.get(key) !== request) return;
        const text = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(bytes);
        change(draft, key, text);
        // Only an empty text field means “no control”; a selected file must contain JSON.
        if (key === 'control' && !text.trim()) draft.issues.set(key, 'json');
      }
    } catch {
      if (draft.pending.get(key) !== request) return;
      draft.issues.set(key, 'read');
    }
    draft.pending.delete(key);
    if (active.draft === draft) active.refresh(key);
  }

  function render(tool) {
    const config = tools[tool];
    if (!drafts.has(tool)) {
      const draft = { tool, values: { ...examples[tool] }, sample: true, pending: new Map(), issues: new Map() };
      analyze(draft);
      drafts.set(tool, draft);
    }
    const draft = drafts.get(tool);
    const header = el('div', 'wb-head');
    const nav = el('div', 'segmented wb-tools');
    nav.setAttribute('role', 'group');
    nav.setAttribute('aria-label', t('wbTools'));
    for (const [id, item] of Object.entries(tools)) {
      const option = button('', t(item.name), () => { if (id !== tool) chooseTool(id); });
      option.dataset.tool = id;
      option.setAttribute('aria-pressed', String(id === tool));
      nav.append(option);
    }
    header.append(nav, el('p', 'wb-hint', t('wbLocal')));

    const layout = el('div', 'wb-layout');
    const result = el('section', 'wb-report');
    result.setAttribute('aria-labelledby', 'wbTitle');
    const toolbar = el('div', 'wb-toolbar');
    const title = el('h2', '', t(config.title));
    title.id = 'wbTitle';
    title.tabIndex = -1;
    const example = el('span', 'wb-example', t('wbExample'));
    const save = button('outline wb-download', t('wbDownload'), () => {
      if (draft.report) download(config.skill + '.json', JSON.stringify(draft.report, null, 2) + '\n', 'application/json');
    });
    const fields = new Map();
    const first = () => fields.get(config.fields[0]).focus();
    const edit = button('wb-action wb-edit', t('wbEdit'), first);
    toolbar.append(title, example, save, edit);
    const output = el('div', 'wb-output');
    const skill = button('wb-action wb-skill', t('wbSkill'), () => openSkill(config.skill));
    skill.append(el('code', '', config.skill), icon('next'));
    result.append(toolbar, output, skill);

    const form = el('form', 'wb-form');
    form.setAttribute('aria-labelledby', 'wbInputTitle');
    form.autocomplete = 'off';
    const actions = el('div', 'wb-toolbar');
    const inputTitle = el('h3', '', t('wbInputs'));
    inputTitle.id = 'wbInputTitle';
    actions.append(inputTitle, button('wb-action', t('wbReset'), () => reset(true)),
      button('wb-action', t('wbClear'), () => reset(false)));
    const hint = el('p', 'wb-hint', t(config.hint));
    hint.id = 'wbHint';
    form.append(actions, hint);
    for (const key of config.fields) {
      const budget = key === 'budget';
      const group = el('div', budget ? 'wb-budget' : 'wb-field');
      const row = el('div', 'wb-field-head');
      const label = el('label', '', fieldName(key));
      const input = el(budget ? 'input' : 'textarea', 'wb-input');
      input.id = label.htmlFor = 'wb-' + key;
      input.value = draft.values[key];
      input.autocomplete = 'off';
      input.spellcheck = false;
      input.setAttribute('autocapitalize', 'off');
      input.setAttribute('autocorrect', 'off');
      input.setAttribute('aria-describedby', 'wbHint');
      input.addEventListener('input', () => {
        const cleared = change(draft, key, input.value);
        refresh(cleared);
      });
      fields.set(key, input);
      row.append(label);
      if (budget) {
        input.inputMode = 'decimal';
        label.append(' (' + t('wbMs') + ')');
      } else {
        input.rows = tool === 'strings' ? 15 : tool === 'frames' ? 5 : 3;
        if (key === 'control') label.append(el('span', 'wb-optional', ' (' + t('wbOptional') + ')'));
        const file = el('label', 'wb-file');
        const picker = el('input');
        picker.type = 'file';
        picker.accept = tool === 'frames' ? '.csv,text/csv,text/plain' : '.json,application/json,text/plain';
        picker.setAttribute('aria-label', `${t('wbFile')}: ${fieldName(key)}`);
        picker.addEventListener('change', () => {
          const selected = picker.files[0];
          picker.value = '';
          return loadFile(draft, key, selected);
        });
        file.append(icon('folder'), t('wbFile'), picker);
        row.append(file);
      }
      group.append(row, input);
      form.append(group);
    }
    const error = el('p', 'wb-error');
    error.id = 'wbError';
    error.tabIndex = -1;
    error.setAttribute('role', 'alert');
    const run = el('button', 'primary wb-run', t('wbRun'));
    run.type = 'submit';
    const status = el('span', 'sr');
    status.setAttribute('role', 'status');
    form.append(error, run, status);
    form.addEventListener('submit', event => {
      event.preventDefault();
      if (draft.pending.size) return;
      analyze(draft);
      refresh();
      focusResult();
    });

    function focusResult() {
      if (draft.report) title.focus();
      else (fields.get(draft.error?.field || draft.issues.keys().next().value) || error).focus();
    }

    function reset(sample) {
      const dirty = !draft.sample && (draft.pending.size || Object.values(draft.values).some(Boolean));
      if (dirty && !confirm(t('wbDiscard'))) return;
      draft.pending.clear();
      draft.issues.clear();
      draft.error = draft.report = null;
      draft.sample = sample;
      for (const [key, input] of fields) input.value = draft.values[key] = sample ? examples[tool][key] : '';
      if (sample) analyze(draft);
      refresh();
      if (sample) focusResult();
      else first();
    }

    function refresh(syncKey) {
      if (syncKey) fields.get(syncKey).value = draft.values[syncKey];
      const issue = draft.issues.keys().next().value;
      const failure = issue ? { field: issue, code: draft.issues.get(issue) } : draft.error;
      const reading = draft.pending.size > 0;
      run.disabled = reading || draft.issues.size > 0;
      save.hidden = !draft.report;
      example.hidden = !draft.sample;
      for (const [key, input] of fields) {
        const invalid = failure?.field === key;
        input.setAttribute('aria-invalid', String(invalid));
        input.setAttribute('aria-describedby', invalid ? 'wbError wbHint' : 'wbHint');
        input.setAttribute('aria-busy', String(draft.pending.has(key)));
      }
      const message = failure ? errorText(tool, failure) : '';
      if (message !== error.textContent) error.textContent = message;
      const note = reading ? t('wbReading') : failure ? t('wbFix') : t('wbReady');
      if (draft.report) {
        output.replaceChildren();
        config.show(output, draft.report);
      } else if (output.textContent !== note) {
        output.replaceChildren(el('p', 'wb-empty', note));
      }
      const announcement = draft.report ? t(config.title) : reading ? note : '';
      if (status.textContent !== announcement) status.textContent = announcement;
    }

    layout.append(result, form);
    root.replaceChildren(header, layout);
    active = { draft, refresh };
    refresh();
  }

  // Keep the DOM bounded even for a field with hundreds of thousands of changes.
  // The download always serializes the original, unabridged report.
  function preview() {
    let clipped = false;
    return {
      rows(items) {
        if (items.length > 60) clipped = true;
        return items.slice(0, 60);
      },
      text(value) {
        if (value.length <= 180) return value;
        clipped = true;
        return value.slice(0, 180) + '…';
      },
      finish(output) {
        if (clipped) output.append(el('p', 'wb-hint wb-note', t('wbPreview')));
      }
    };
  }

  function showSaves(output, report) {
    const view = preview();
    function group(changes, title, cls, end) {
      const paths = Object.keys(changes);
      const table = el('table', 'wb-diff ' + cls);
      const caption = el('caption', '', t(title));
      caption.append(el('span', 'wb-count', paths.length));
      table.append(caption);
      if (paths.length) {
        const head = el('thead');
        const row = el('tr');
        for (const text of ['JSON Pointer', t('wbBefore'), t(end)]) {
          const cell = el('th', '', text);
          cell.scope = 'col';
          row.append(cell);
        }
        head.append(row);
        const body = el('tbody');
        for (const path of view.rows(paths)) {
          const tr = el('tr');
          const pointer = el('th');
          pointer.scope = 'row';
          pointer.append(el('code', '', view.text(path || '""')));
          tr.append(pointer);
          for (const side of ['before', 'after']) {
            const td = el('td');
            const value = changes[path][side];
            td.append(value === undefined ? el('span', 'wb-hint', t('wbMissing')) : el('code', '', view.text(JSON.stringify(value))));
            tr.append(td);
          }
          body.append(tr);
        }
        table.append(head, body);
      }
      output.append(table);
      return paths.length;
    }
    const candidates = group(report.candidates, 'wbCandidates', 'wb-candidates', 'wbAfter');
    const ambiguous = report.control_used && group(report.ambiguous, 'wbAmbiguous', 'wb-ambiguous', 'wbAfter');
    if (!candidates && !ambiguous) output.append(el('p', 'wb-hint', t('wbIdentical')));
    if (report.control_used) group(report.control_changes, 'wbBackground', 'wb-background', 'wbControl');
    output.append(el('p', 'wb-hint wb-note', t(report.control_used ? 'wbWithControl' : 'wbWithoutControl')));
    view.finish(output);
  }

  function showFrames(output, report) {
    const { baseline, candidate, delta, budget_ms: budget } = report;
    const ms = t('wbMs');
    const format = new Intl.NumberFormat(document.documentElement.lang, { maximumFractionDigits: 3 });
    const number = n => n && (Math.abs(n) < .001 || Math.abs(n) > 1e7) ? n.toExponential(3) : format.format(n);
    const time = n => `${number(n)} ${ms}`;
    const view = preview();
    const context = el('div', 'wb-context');
    for (const key of ['scene', 'profile']) {
      const item = el('span', '', fieldName(key) + ': ');
      item.append(el('code', '', view.text(report[key])));
      context.append(item);
    }
    const chart = el('figure', 'wb-chart');
    const legend = el('figcaption', 'wb-legend');
    legend.append(el('span', 'wb-base', t('wbBaseline')), el('span', 'wb-new', t('wbCandidate')),
      el('span', 'wb-limit', `${t('wbBudget')}: ${time(budget)}`));
    chart.append(legend);
    const metrics = [['median_ms', t('wbMedian')], ['p95_ms', 'p95'], ['p99_ms', 'p99']];
    const max = Math.max(budget, ...metrics.flatMap(([key]) => [baseline[key], candidate[key]]));
    const scale = n => n / max * 99;
    function heading(label, diff, unit) {
      const row = el('div', 'wb-metric');
      row.append(el('strong', '', label), el('span', diff > 0 ? 'wb-worse' : '', `Δ ${diff > 0 ? '+' : ''}${number(diff)} ${unit}`));
      return row;
    }
    for (const [key, label] of metrics) {
      const row = el('div', 'wb-series');
      const plot = svg('svg', { viewBox: '0 0 100 44', preserveAspectRatio: 'none', 'aria-hidden': true });
      const values = el('div', 'wb-values');
      for (const [index, series] of ['baseline', 'candidate'].entries()) {
        const value = report[series][key];
        plot.append(svg('rect', { class: index ? 'wb-new' : 'wb-base', x: 0, y: 5 + 22 * index, width: scale(value), height: 12 }));
        const text = el('span');
        text.append(el('span', 'sr', fieldName(series) + ': '), time(value));
        values.append(text);
      }
      plot.append(svg('line', { class: 'wb-limit', x1: scale(budget), x2: scale(budget), y1: 0, y2: 44 }));
      row.append(plot, values);
      chart.append(heading(label, delta[key], ms), row);
    }
    const over = el('div', 'wb-legend');
    for (const [key, cls] of [['baseline', 'wb-base'], ['candidate', 'wb-new']]) {
      const sample = report[key];
      const item = el('span', cls, fieldName(key) + ': ');
      item.append(el('strong', '', `${sample.over_budget}/${sample.frames} (${number(sample.over_budget_fraction * 100)}%)`));
      over.append(item);
    }
    chart.append(heading(t('wbOver'), delta.over_budget_pp, t('wbPp')), over);
    output.append(context, chart, el('p', 'wb-hint wb-note', t('wbFrameNote')));
    if (Math.min(baseline.frames, candidate.frames) < 100) output.append(el('p', 'wb-hint', t('wbSmallSample')));
    view.finish(output);
  }

  function showPairs(output, report) {
    const view = preview();
    const heading = el('h3', 'wb-pair-count', t('wbDifferent'));
    heading.append(el('span', 'wb-count', `${report.different} / ${report.pairs.length}`));
    output.append(heading);
    for (const pair of view.rows(report.pairs)) {
      const line = el('div', 'wb-pair');
      const name = el('div', 'wb-pair-name');
      name.append(el('code', '', view.text(pair.id)), el('span', 'wb-hint', pair.style));
      line.append(name);
      const slots = (key, cls) => {
        const row = el('div', 'wb-slots ' + cls);
        row.append(el('span', '', fieldName(key)), el('code', '', view.text(pair[key].join(', ') || '—')));
        return row;
      };
      if (pair.removed.length) line.append(slots('removed', 'wb-removed'));
      if (pair.added.length) line.append(slots('added', 'wb-added'));
      if (!pair.removed.length && !pair.added.length) line.append(el('span', 'wb-match', t('wbMatch')));
      const ledger = el('details', 'wb-ledger');
      const summary = el('summary', '', t('wbLedger'));
      summary.append(el('span', 'sr', ': ' + view.text(pair.id)));
      ledger.append(summary, slots('source', ''), slots('target', ''));
      line.append(ledger);
      output.append(line);
    }
    output.append(el('p', 'wb-hint wb-note', t('wbStringNote')));
    view.finish(output);
  }

  return { render };
}
