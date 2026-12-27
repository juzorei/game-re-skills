(() => {
  'use strict';

  const $ = id => document.getElementById(id);
  const phone = matchMedia('(max-width: 759px)');
  const drawer = matchMedia('(max-width: 999px)');
  const exampleSkill = 'binary-change-map';
  const repo = 'juzorei/game-re-skills';
  const dialog = $('filterDialog');
  const search = $('search');
  const list = $('skills');
  const results = $('results');
  const details = $('details');
  const languages = $('languages');
  const supported = Array.from(languages.options, option => option.value);
  const params = () => new URLSearchParams(location.hash.slice(1) || location.search);
  const language = () => routeLanguage(location, supported);
  const translated = value => supported.every(lang => typeof value?.[lang] === 'string' && value[lang].trim());
  const fields = ['category', 'description', 'query', 'input', 'result', 'limit'];
  let catalog, messages, examples, scores;
  try {
    messages = JSON.parse($('messages').textContent);
    catalog = JSON.parse($('catalog').textContent);
    examples = JSON.parse($('examples').textContent);
    scores = JSON.parse($('benchmarksData').textContent);
    const ids = new Set();
    for (const skill of catalog.skills) {
      if (typeof skill.name !== 'string' || !/^[a-z0-9]+(-[a-z0-9]+)*$/.test(skill.name) || ids.has(skill.name)
        || typeof skill.cli !== 'boolean' || !fields.every(key => translated(skill[key]))) throw new Error('Invalid skill card');
      ids.add(skill.name);
    }
    if (!ids.size || !Array.isArray(catalog.packs) || !catalog.packs.every(pack => pack.id && translated(pack.title)
      && Array.isArray(pack.steps) && pack.steps.length && pack.steps.every(step => ids.has(step.name) && translated(step.why)))) {
      throw new Error('Invalid packs or missing skills');
    }
    for (const key of ['before', 'after', 'idle']) {
      if (!Array.isArray(catalog.example[key]) || !catalog.example[key].every(byte => typeof byte === 'string' && /^[0-9A-F]{2}$/.test(byte))) {
        throw new Error('Invalid byte example');
      }
    }
  } catch (error) {
    console.error('Catalog data:', error);
    const lang = language();
    document.documentElement.lang = lang;
    $('content').hidden = $('skip').hidden = $('views').hidden = languages.parentElement.hidden = true;
    $('failure').textContent = messages?.[lang]?.failed || 'Could not open the catalog. Check that the file is complete.';
    $('failure').hidden = false;
    return;
  }

  const byName = new Map(catalog.skills.map(skill => [skill.name, skill]));
  const categories = new Map();
  const packs = new Map(catalog.packs.map(pack => [pack.id, pack]));
  const { matching, reason } = createCatalogSearch(catalog, messages);
  for (const skill of catalog.skills) {
    const id = skill.category.en;
    if (!categories.has(id)) categories.set(id, { title: skill.category, count: 0 });
    categories.get(id).count++;
  }

  let routeWarning = '';
  function readRoute() {
    routeWarning = '';
    const route = params();
    const p = catalogParams(route, history.state);
    const pack = packs.has(p.get('pack')) ? p.get('pack') : '';
    const category = !pack && [...categories.keys()].find(key => Object.values(categories.get(key).title).includes(p.get('category')));
    return {
      lang: language(), ...workspaceRoute(route),
      q: p.get('q') || '', cli: p.get('cli') === '1',
      pack, category: category || '', skill: p.get('skill') || '', control: p.get('control') === '1'
    };
  }

  const routeHash = workspaceHash;

  // Only the fragment changes, so local file URLs work without a server or rewrites.
  function saveRoute(push = false, meta = push ? {} : history.state) {
    const hash = routeHash(state);
    const add = push && location.hash !== hash;
    try {
      history[add ? 'pushState' : 'replaceState'](meta, '', hash);
    } catch {
      if (location.hash !== hash) {
        if (add) {
          if (meta?.fromList && returnTo) returnTo.hashEntry = true;
          location.hash = hash;
        }
        else location.replace(hash);
      }
    }
    lastLocation = location.href;
  }

  function compareBytes({ before, after, idle }) {
    const common = Math.min(before.length, after.length);
    const changed = [], background = [], idleOnly = [];
    const different = (a, b) => a.toUpperCase() !== b.toUpperCase();
    for (let i = 0; i < common; i++) {
      const inControl = idle[i] && different(before[i], idle[i]);
      if (different(before[i], after[i])) {
        changed.push(i);
        if (inControl) background.push(i);
      } else if (inControl) idleOnly.push(i);
    }
    const tail = after.length >= before.length ? after.slice(common) : before.slice(common);
    return { common, changed, background, idleOnly, candidates: changed.length - background.length, tail };
  }

  let state = readRoute();
  let lastLocation = location.href;
  let rows = [];
  let selected = null;
  let mode = state.pack ? 'pack' : 'category';
  let draft = null;
  let returnTo = null;
  let noticeTimer;
  const t = key => messages[state.lang][key];
  const local = value => value[state.lang];
  const emptyFilters = { category: '', pack: '', cli: false };
  const graph = catalog.example && compareBytes(catalog.example);
  const scenarios = [['mod', 'mods'], ['frame', 'stutter'], ['bytes', 'bytes']];
  const rowButtons = new Map();
  const copyTimers = new Map();
  const el = (tag, cls, content) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (content !== undefined) node.textContent = content;
    return node;
  };
  function icon(id, cls = '') {
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('class', `icon ${cls}`);
    svg.setAttribute('aria-hidden', 'true');
    const use = document.createElementNS(ns, 'use');
    use.setAttribute('href', '#i-' + id);
    svg.append(use);
    return svg;
  }
  const pressed = (button, value) => button.setAttribute('aria-pressed', String(value));
  const label = (node, value) => node.setAttribute('aria-label', value);
  const focus = node => node?.focus({ preventScroll: true });
  function announce(message) {
    clearTimeout(noticeTimer);
    $('notice').textContent = '';
    noticeTimer = setTimeout(() => { $('notice').textContent = message; }, 100);
  }

  function initScenarios() {
    scenarios.forEach(([key, id]) => {
      const pack = packs.get(id);
      if (!pack) return;
      const button = el('button', 'scenario');
      const title = el('span');
      title.dataset.text = key;
      button.dataset.pack = pack.id;
      button.append(icon(key), title, icon('next', 'go'));
      button.addEventListener('click', () => {
        const active = state.pack === pack.id;
        mode = active ? 'category' : 'pack';
        updateResults({ ...emptyFilters, pack: active ? '' : pack.id, q: '' });
        $('sidebar').scrollTop = 0;
      });
      $('scenarios').append(button);
    });
    $('scenarios').hidden = !$('scenarios').querySelector('button');
    $('packs').disabled = !packs.size;
    $('version').textContent = catalog.version ? String(catalog.version).replace(/^v?/i, 'v') : '';
    $('total').textContent = catalog.skills.length;
  }

  function translate() {
    document.documentElement.lang = state.lang;
    document.querySelector('meta[name="description"]').content = t('meta');
    document.querySelectorAll('[data-text]').forEach(node => { node.textContent = t(node.dataset.text); });
    languages.value = state.lang;
    $('languageName').textContent = languages.selectedOptions[0].textContent;
    $('languageCode').textContent = state.lang.split('-')[0].toUpperCase();
    search.placeholder = t(phone.matches ? 'shortSearch' : 'search');
    for (const id of ['clear', 'filters', 'modes', 'copyCommand', 'copyPrompt', 'toolkit', 'workbench']) label($(id), t(id));
    label($('languages'), t('language'));
    label($('closeFilters'), t('close'));
    label($('closeManual'), t('close'));
    $('control').title = t('hint');
  }

  function renderFilters() {
    const current = draft || state;
    const wasFocused = $('options').contains(document.activeElement) ? document.activeElement.dataset.id : null;
    $('cli').checked = current.cli;
    pressed($('all'), !current.pack && !current.category && !current.cli);
    pressed($('packs'), mode === 'pack');
    pressed($('categories'), mode === 'category');
    const fragment = document.createDocumentFragment();
    let nextFocus;
    for (const [id, value] of mode === 'pack' ? packs : categories) {
      const button = el('button', 'nav-row');
      button.dataset.id = id;
      pressed(button, current[mode] === id);
      button.append(el('span', '', local(value.title)), el('span', 'amount', value.steps?.length ?? value.count));
      fragment.append(button);
      if (wasFocused === id) nextFocus = button;
    }
    $('options').replaceChildren(fragment);
    focus(nextFocus);
    if (draft) $('apply').textContent = `${t('apply')} (${matching(draft).length})`;
  }

  function changeFilters(patch) {
    if (draft) {
      Object.assign(draft, patch);
      renderFilters();
    } else {
      updateResults(patch);
    }
  }

  function renderApplied() {
    const applied = $('applied');
    applied.replaceChildren();
    for (const key of ['category', 'pack', 'cli']) {
      if (!state[key]) continue;
      const title = key === 'cli' ? t('cli') : local((key === 'pack' ? packs : categories).get(state[key]).title);
      const button = el('button', 'filter-tag');
      label(button, `${t('remove')}: ${title}`);
      button.append(el('span', '', title), icon('close'));
      button.addEventListener('click', () => {
        updateResults({ [key]: emptyFilters[key] });
        focus(applied.firstElementChild || results);
      });
      applied.append(button);
    }
    applied.hidden = !applied.childElementCount;
    $('addPath').hidden = !state.pack;
  }

  // When only a hidden field matches, show the evidence for the match in the list.
  function summary(skill, step) {
    const terms = normalize(state.q).split(' ').filter(Boolean);
    const node = el('span', 'summary');
    const primary = step ? local(step.why) : local(skill.description);
    const via = state.q && reason(skill, state.q, state.lang);
    if (via) {
      node.append(primary, el('span', 'match-reason', `${t('matchVia')}: ${via}`));
      return node;
    }
    const visible = normalize(`${skill.name} ${primary}`);
    const missing = terms.find(term => !visible.includes(term));
    let value = primary;
    if (missing) {
      const order = [state.lang, ...supported.filter(lang => lang !== state.lang)];
      const labels = { category: t('categories'), description: '', query: t('prompt') };
      const paths = [];
      for (const pack of catalog.packs) {
        const step = pack.steps.find(item => item.name === skill.name);
        if (step) paths.push([pack, step]);
      }
      for (const lang of order) {
        const candidates = fields.map(k => [labels[k] ?? t(k), skill[k][lang]]);
        for (const [pack, step] of paths) {
          candidates.push([t('packs'), `${pack.title[lang]} · ${step.why[lang]}`], [pack.id, pack.title[lang]]);
        }
        const hit = candidates.find(([label, field]) => normalize(field).includes(missing) || label === missing);
        if (!hit) continue;
        const prefix = lang === state.lang ? hit[0] : lang.toUpperCase();
        node.lang = lang;
        value = (prefix ? prefix + ': ' : '') + hit[1];
        break;
      }
    }
    const plain = value.toLowerCase().replace(/ё/g, 'е');
    const term = missing || terms.find(word => plain.includes(word));
    const start = term ? plain.indexOf(term) : -1;
    if (start < 0) node.textContent = value;
    else node.append(value.slice(0, start), el('mark', '', value.slice(start, start + term.length)), value.slice(start + term.length));
    return node;
  }

  function renderList() {
    $('listHeading').textContent = t(state.pack ? 'stepList' : 'skills');
    $('count').textContent = rows.length;
    $('empty').hidden = rows.length !== 0;
    list.hidden = !rows.length;
    document.querySelector('.key-tip').hidden = rows.length < 2;
    const fragment = document.createDocumentFragment();
    const steps = packs.get(state.pack)?.steps;
    rowButtons.clear();
    rows.forEach(skill => {
      const item = el('li');
      const button = el('button', 'skill');
      button.dataset.name = skill.name;
      button.setAttribute('aria-controls', 'details');
      const head = el('span', 'skill-head');
      if (steps) {
        const step = steps.findIndex(entry => entry.name === skill.name) + 1;
        const prefix = el('span', 'step', String(step).padStart(2, '0'));
        prefix.prepend(el('span', 'sr', t('step') + ' '));
        head.append(prefix);
      }
      head.append(el('span', 'skill-name', skill.name));
      if (skill.cli) head.append(el('span', 'badge', 'CLI'));
      head.append(icon('next', 'go'));
      button.append(head, summary(skill, steps?.find(step => step.name === skill.name)));
      rowButtons.set(skill.name, button);
      item.append(button);
      fragment.append(item);
    });
    list.replaceChildren(fragment);
  }

  function quantity(n, key) {
    const forms = t(key);
    const rule = new Intl.PluralRules(state.lang).select(n);
    return (forms[rule] || forms.other).replace('{n}', n);
  }

  // Split narrow tables into balanced groups rather than shrinking hex digits.
  function renderTables() {
    if (!graph || $('map').hidden || !graph.common) return;
    const width = $('bytes').clientWidth;
    const unit = parseFloat(getComputedStyle(document.documentElement).fontSize);
    const labelWidth = Math.min(width * .44, unit * (width > 400 ? 5.125 : 4.375));
    // Resolve to pixels: a percentage min() can be ignored by fixed-layout tables.
    $('bytes').style.setProperty('--row-label', `${labelWidth}px`);
    const limit = Math.max(2, Math.min(16, Math.floor((width - labelWidth - 2) / (unit * 1.4))));
    const size = Math.ceil(graph.common / Math.ceil(graph.common / limit));
    const tables = document.createDocumentFragment();
    for (let start = 0; start < graph.common; start += size) {
      const table = el('table', 'hex-table');
      label(table, t('map'));
      const head = table.createTHead().insertRow();
      const body = table.createTBody();
      const offsets = Array.from({ length: Math.min(size, graph.common - start) }, (_, i) => start + i);
      for (const value of [t('offset'), ...offsets]) {
        const th = el('th', '', value);
        th.scope = 'col';
        head.append(th);
      }
      for (const key of state.control ? ['before', 'after', 'idle'] : ['before', 'after']) {
        const row = body.insertRow();
        const name = el('th', '', t(key));
        name.scope = 'row';
        row.append(name);
        for (const i of offsets) {
          const value = catalog.example[key][i]?.toUpperCase() || '—';
          const noise = state.control && graph.background.includes(i);
          const changed = graph.changed.includes(i) && key !== 'idle';
          const idleOnly = key === 'idle' && graph.idleOnly.includes(i);
          const style = noise ? 'noise' : idleOnly ? 'idle-only' : changed ? (key === 'before' ? 'old' : 'delta') : '';
          const cell = el('td', style, value);
          if (noise || idleOnly || style === 'delta') cell.append(el('span', 'sr', ', ' + t(noise ? 'noise' : idleOnly ? 'idleOnly' : 'delta')));
          row.append(cell);
        }
      }
      tables.append(table);
    }
    $('bytes').replaceChildren(tables);
  }

  function renderGraph() {
    $('map').hidden = selected?.name !== exampleSkill || !graph;
    if ($('map').hidden) return;
    $('control').checked = state.control;
    renderTables();
    const { changed, background, candidates, tail } = graph;
    const legend = $('legend');
    legend.replaceChildren(el('strong', '', quantity(changed.length, 'difference')));
    if (state.control) legend.append(el('strong', 'candidates', quantity(candidates, 'candidate')));
    if (tail.length) {
      const extra = el('span', 'extra');
      const sign = catalog.example.after.length > catalog.example.before.length ? '+' : '−';
      extra.append(`${sign}${quantity(tail.length, 'byte')} ${t('extra')}`, el('code', '', tail.join(' ').toUpperCase()));
      legend.append(extra);
    }
    const note = $('mapNote');
    note.replaceChildren();
    if (state.control) {
      for (const offset of background) note.append(el('strong', '', t('noiseNote').replace('{n}', offset) + ' '));
      for (const offset of graph.idleOnly) note.append(t('idleOnlyNote').replace('{n}', offset) + ' ');
      note.append(t('caveat'));
    } else {
      note.append(t('hint'));
    }
  }

  function resetCopy(button) {
    clearTimeout(copyTimers.get(button));
    copyTimers.delete(button);
    button.querySelector('use').setAttribute('href', '#i-copy');
    const text = button.querySelector('span');
    text.textContent = button.dataset.caption || t('copy');
    if (button.dataset.copy) label(button, t(button.id));
    else button.removeAttribute('aria-label');
  }

  const tools = new Map([['savegame-diff', 'saves'], ['frame-time-regression', 'frames'],
    ['localization-placeholders', 'strings']]);
  const sections = [...document.querySelectorAll('.workspace')];
  const nav = [...$('views').querySelectorAll('a')];
  const toolkit = createToolkit({
    root: $('toolkit'), catalog, byName, t, el, announce, download, openSkill, copyText,
    goCatalog: () => navigate('catalog', { ...emptyFilters, skill: '', q: '', control: false }),
    shareURL: names => `https://juzorei.github.io/game-re-skills/${workspaceHash({
      lang: state.lang, view: 'toolkit', shared: names.join(',')
    })}`,
    onChange(accepted, memoryOnly) {
      if (accepted && state.shared) {
        state.shared = '';
        saveRoute(Boolean(memoryOnly), history.state);
      }
      renderSaved();
    }
  });
  const workbench = createWorkbench({
    root: $('workbench'), t, el, examples, openSkill, download,
    chooseTool: tool => navigate('workbench', { tool })
  });

  function download(filename, text, mime) {
    const link = el('a');
    const url = URL.createObjectURL(new Blob([text], { type: mime }));
    link.href = url;
    link.download = filename;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }

  function renderSaved() {
    const count = toolkit.count();
    $('kitCount').textContent = count;
    $('kitCount').hidden = !count;
    if (selected) {
      const active = toolkit.has(selected.name);
      const text = t(active ? 'removeOne' : 'addOne');
      $('addOne').querySelector('span').textContent = text;
      $('addOne').title = `${text} · ${toolkit.title()}`;
      pressed($('addOne'), active);
      $('tryTool').hidden = !tools.has(selected.name);
    }
    const pack = packs.get(state.pack);
    if (pack) {
      const saved = pack.steps.every(step => toolkit.has(step.name));
      $('addPath').disabled = saved;
      $('addPath').querySelector('span').textContent = saved ? t('removeOne') : t('addPath');
      $('addPath').title = `${local(pack.title)} · ${toolkit.title()}`;
    }
  }

  function renderScores() {
    const { search: test, reports } = scores;
    $('sampleSize').textContent = `${t('sampleSize')}: ${test.total}`;
    $('scoreRows').replaceChildren();
    for (const [key, name] of [['top1', 'rankOne'], ['top3', 'rankThree'], ['empty', 'zeroHits']]) {
      const row = el('tr');
      const header = el('th', '', t(name));
      header.scope = 'row';
      row.append(header);
      for (const run of [test.before, test.after]) {
        const cell = el('td', '', `${run[key]} / ${test.total}`);
        const meter = el('span', 'score-bar');
        meter.style.setProperty('--part', `${100 * run[key] / test.total}%`);
        cell.append(meter);
        row.append(cell);
      }
      $('scoreRows').append(row);
    }
    $('parity').textContent = `${reports.passed} / ${reports.total}`;
  }

  function renderWorkspace() {
    const browsing = state.view === 'catalog';
    document.body.classList.toggle('workspace-open', !browsing);
    $('finder').hidden = $('desk').hidden = !browsing;
    for (const section of sections) section.hidden = state.view !== section.id;
    for (const link of nav) {
      const view = link.dataset.view;
      link.href = workspaceHash({ ...state, view, shared: '' });
      if (view === state.view) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    }
    if (browsing) return;
    renderSaved();
    document.body.classList.remove('detail-open');
    $('skip').hidden = true;
    document.title = `${t(state.view)} · game-re-skills`;
    if (state.view === 'workbench') workbench.render(state.tool);
    if (state.view === 'toolkit') toolkit.render(state.shared);
    if (state.view === 'benchmarks') renderScores();
  }

  function navigate(view, patch = {}) {
    if (state.view === 'catalog') {
      saveRoute(false, { ...history.state, listY: window.scrollY, panelY: results.scrollTop });
    }
    state = { ...state, view, shared: '', ...patch };
    routeWarning = '';
    returnTo = null;
    mode = state.pack ? 'pack' : 'category';
    render();
    const destination = view === 'catalog' ? {} : { catalog: workspaceHash({ ...state, view: 'catalog' }) };
    saveRoute(true, destination);
    window.scrollTo(0, 0);
    if (view === 'catalog') {
      if (state.skill) {
        details.scrollTop = 0;
        if (!phone.matches) reveal(rowButtons.get(state.skill));
        focus($('skillName'));
      } else focus(search);
    } else {
      const section = $(view);
      section.scrollTop = 0;
      focus(section.querySelector('h2[tabindex]') || section);
    }
  }

  function openSkill(name) {
    if (byName.has(name)) navigate('catalog', { ...emptyFilters, q: '', skill: name, control: false });
  }

  function renderDetail() {
    renderSaved();
    const full = phone.matches && Boolean(state.skill && selected);
    document.body.classList.toggle('detail-open', full);
    $('skip').hidden = full;
    $('info').hidden = !selected;
    $('noSelection').hidden = Boolean(selected);
    document.title = `${state.skill || t('title')} · game-re-skills`;
    for (const [name, button] of rowButtons) {
      const active = name === selected?.name;
      button.tabIndex = active || (!selected && name === rows[0]?.name) ? 0 : -1;
      button.setAttribute('aria-current', String(active));
    }
    if (!selected) {
      $('skillName').textContent = '';
      return;
    }
    const { name, category } = selected;
    $('backName').textContent = $('skillName').textContent = name;
    $('categoryName').textContent = local(category);
    for (const key of fields.slice(1)) $(key).textContent = local(selected[key]);
    const step = packs.get(state.pack)?.steps.find(item => item.name === name);
    $('stepWhy').hidden = !step;
    $('stepWhy').textContent = step ? local(step.why) : '';
    $('description').classList.toggle('show-summary', Boolean(step || state.q));
    $('source').href = `https://github.com/${repo}/blob/main/skills/${encodeURIComponent(name)}/SKILL.md`;
    $('command').replaceChildren('npx skills add ', el('span', '', repo), ' ', el('span', '', `--skill ${name}`));
    resetCopy($('copyCommand'));
    resetCopy($('copyPrompt'));
    renderGraph();
  }

  function render() {
    renderWorkspace();
    if (state.view !== 'catalog') return;
    rows = matching(state);
    if (state.skill && !rows.some(skill => skill.name === state.skill)) {
      if (byName.has(state.skill)) {
        routeWarning = 'mismatch';
        Object.assign(state, emptyFilters, { q: '' });
        mode = 'category';
        rows = matching(state);
      } else {
        routeWarning = 'missing';
        state.skill = '';
        state.control = false;
      }
      saveRoute();
    }
    $('routeNote').hidden = !routeWarning;
    $('routeNote').textContent = routeWarning ? t(routeWarning) : '';
    selected = byName.get(state.skill) || (routeWarning === 'missing' ? null : rows[0]);
    if (search.value !== state.q) search.value = state.q;
    $('clear').hidden = !state.q;
    $('searchKey').hidden = Boolean(state.q);
    for (const button of document.querySelectorAll('.scenario')) pressed(button, button.dataset.pack === state.pack);
    renderFilters();
    renderApplied();
    renderList();
    renderDetail();
  }

  function updateResults(patch, push = true) {
    const next = { ...state, ...patch, skill: '', control: false };
    if (push && routeHash(next) !== routeHash(state)) {
      saveRoute(false, { listY: window.scrollY, panelY: results.scrollTop });
    }
    routeWarning = '';
    returnTo = null;
    state = next;
    render();
    saveRoute(push, {});
    details.scrollTop = results.scrollTop = 0;
    if (phone.matches && results.getBoundingClientRect().top < 0) window.scrollTo(0, window.scrollY + results.getBoundingClientRect().top);
    announce(`${t('found')}: ${rows.length}`);
  }

  function reveal(button) {
    if (!button) return;
    const rect = button.getBoundingClientRect();
    const frame = results.getBoundingClientRect();
    const top = (phone.matches ? 0 : frame.top) + results.querySelector('.list-head').offsetHeight;
    const bottom = phone.matches ? innerHeight : frame.bottom;
    const diff = rect.top < top ? rect.top - top : Math.max(0, rect.bottom - bottom);
    if (diff) (phone.matches ? window : results).scrollBy(0, diff);
  }

  function select(name, keyboard = false, preview = false) {
    if (!rowButtons.has(name)) return;
    routeWarning = '';
    $('routeNote').hidden = true;
    if (!phone.matches) returnTo = null;
    if (phone.matches && !preview) {
      returnTo = { row: name, y: window.scrollY };
      saveRoute(false, returnTo);
    }
    if (state.skill !== name) state.control = false;
    state.skill = name;
    selected = byName.get(name);
    renderDetail();
    details.scrollTop = 0;
    saveRoute(!preview, phone.matches ? { fromList: true } : {});
    if (phone.matches) window.scrollTo(0, 0);
    else reveal(rowButtons.get(name));
    if (phone.matches || (keyboard && !preview)) focus($('skillName'));
    else if (preview) focus(rowButtons.get(name));
    else announce(name);
  }

  function restoreList(mark) {
    const button = rowButtons.get(mark?.row) || rowButtons.get(selected?.name);
    if (button) {
      selected = byName.get(button.dataset.name);
      for (const item of rowButtons.values()) {
        item.tabIndex = item === button ? 0 : -1;
        item.setAttribute('aria-current', String(item === button));
      }
      focus(button);
    } else focus(results);
    if (mark?.y != null) window.scrollTo(0, mark.y);
    const bounds = button?.getBoundingClientRect();
    if (mark?.y == null || bounds?.bottom < results.querySelector('.list-head').offsetHeight || bounds?.top >= innerHeight) reveal(button);
    returnTo = null;
  }

  function back() {
    if (history.state?.fromList || (returnTo?.row === state.skill && returnTo.hashEntry)) {
      history.back();
    } else {
      const mark = returnTo?.row === state.skill ? returnTo : { row: state.skill };
      state.skill = '';
      state.control = false;
      renderDetail();
      saveRoute(false, {});
      restoreList(mark);
    }
  }

  function loadRoute() {
    if (lastLocation === location.href) return;
    lastLocation = location.href;
    const wasOpen = document.body.classList.contains('detail-open');
    const previous = state;
    if (dialog.open) dialog.close();
    if ($('manual').open) $('manual').close();
    draft = null;
    state = readRoute();
    if (state.view !== 'catalog') {
      translate();
      renderWorkspace();
      window.scrollTo(0, 0);
      focus($(state.view));
      return;
    }
    if (wasOpen && !state.skill && (history.state?.row || returnTo?.hashEntry)) {
      state.lang = previous.lang;
      saveRoute();
    }
    mode = state.pack ? 'pack' : 'category';
    translate();
    render();
    details.scrollTop = 0;
    if (phone.matches && state.skill) {
      window.scrollTo(0, 0);
      focus($('skillName'));
    } else if (wasOpen) {
      restoreList(history.state?.row ? history.state : returnTo);
    } else if (history.state?.listY != null) {
      if (phone.matches) window.scrollTo(0, history.state.listY);
      else results.scrollTop = history.state.panelY;
    } else {
      results.scrollTop = 0;
      if (state.skill) reveal(rowButtons.get(state.skill));
    }
  }

  function dismissFilters() {
    draft = null;
    mode = state.pack ? 'pack' : 'category';
    renderFilters();
    focus($('openFilters'));
  }

  function responsive() {
    if (!drawer.matches && dialog.open) dialog.close();
    const host = drawer.matches ? $('drawerBody') : $('sidebar');
    if ($('filters').parentElement !== host) host.append($('filters'));
    search.placeholder = t(phone.matches ? 'shortSearch' : 'search');
    if (state.view !== 'catalog') return;
    const wasOpen = document.body.classList.contains('detail-open');
    renderDetail();
    if (phone.matches && state.skill && !wasOpen) {
      window.scrollTo(0, 0);
      focus($('skillName'));
    } else if (!phone.matches && state.skill) reveal(rowButtons.get(state.skill));
  }

  // Embedded viewers may support neither native modal dialogs nor clipboard access.
  for (const modal of [dialog, $('manual')]) {
    if (typeof modal.showModal === 'function') continue;
    modal.classList.add('fallback');
    modal.setAttribute('role', 'dialog');
    modal.showModal = () => {
      modal.setAttribute('open', '');
      modal.open = true;
      $('content').inert = true;
      document.querySelector('header').inert = true;
    };
    modal.close = () => {
      modal.removeAttribute('open');
      modal.open = false;
      $('content').inert = false;
      document.querySelector('header').inert = false;
      modal.dispatchEvent(new Event('close'));
    };
    modal.addEventListener('keydown', event => {
      if (event.key === 'Escape') {
        event.stopPropagation();
        modal.close();
      }
    });
  }

  function legacyCopy(value) {
    const active = document.activeElement;
    const temp = el('textarea', 'sr');
    temp.value = value;
    temp.readOnly = true;
    document.body.append(temp);
    try {
      focus(temp);
      temp.select();
      return document.execCommand('copy');
    } catch {
      return false;
    } finally {
      temp.remove();
      focus(active);
    }
  }

  let lastCopy = 0;
  async function copyText(button, value) {
    const request = ++lastCopy;
    const view = state.view;
    const skill = selected;
    const current = () => request === lastCopy && state.view === view && button.isConnected &&
      (!button.dataset.copy || (selected === skill && $(button.dataset.copy).textContent === value));
    let ok = false;
    try {
      await navigator.clipboard.writeText(value);
      ok = true;
    } catch {
      if (!current()) return;
      ok = legacyCopy(value);
    }
    if (!current()) return;
    if (!ok) {
      $('manual').addEventListener('close', () => focus(button), { once: true });
      $('copyText').value = value;
      if (!$('manual').open) $('manual').showModal();
      $('copyText').focus();
      $('copyText').select();
      return;
    }
    clearTimeout(copyTimers.get(button));
    if (!button.dataset.copy) button.dataset.caption ??= button.querySelector('span').textContent;
    button.querySelector('use').setAttribute('href', '#i-check');
    button.querySelector('span').textContent = t('copied');
    label(button, t('copied'));
    announce(t('copied'));
    copyTimers.set(button, setTimeout(() => resetCopy(button), 1800));
  }

  for (const link of nav) {
    link.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
      event.preventDefault();
      if (state.view !== link.dataset.view) navigate(link.dataset.view);
    });
  }
  $('tryTool').addEventListener('click', () => navigate('workbench', { tool: tools.get(selected.name) }));
  $('addOne').addEventListener('click', () => toolkit.toggle(selected.name));
  $('addPath').addEventListener('click', () => toolkit.addMany(packs.get(state.pack).steps.map(step => step.name)));
  languages.addEventListener('change', () => {
    if (!supported.includes(languages.value) || state.lang === languages.value) return;
    if (state.view !== 'catalog') {
      state.lang = languages.value;
      translate();
      renderWorkspace();
      saveRoute();
      return;
    }
    const heading = results.querySelector('.list-head');
    const edge = heading.getBoundingClientRect().bottom;
    const anchor = results.clientHeight && edge < innerHeight ? languageAnchor(rowButtons, edge) : null;
    const detailY = details.scrollTop;
    const sidebarY = $('sidebar').scrollTop;
    state.lang = languages.value;
    translate();
    render();
    saveRoute();
    details.scrollTop = detailY;
    $('sidebar').scrollTop = sidebarY;
    if (anchor) {
      const delta = languageScroll(anchor, rowButtons, heading.getBoundingClientRect().bottom);
      (phone.matches ? window : results).scrollBy(0, delta);
    }
  });
  $('skip').addEventListener('click', event => {
    event.preventDefault();
    const target = rowButtons.get(selected?.name);
    focus(target || results);
    reveal(target);
  });
  $('findAgain').addEventListener('click', () => {
    window.scrollTo(0, 0);
    search.focus();
    search.select();
  });
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(([entry]) => {
      $('findAgain').hidden = entry.isIntersecting;
    }).observe(search);
  }
  search.addEventListener('input', () => updateResults({ q: search.value }, false));
  $('clear').addEventListener('click', () => { updateResults({ q: '' }, false); search.focus(); });
  $('reset').addEventListener('click', () => {
    mode = 'category';
    updateResults({ ...emptyFilters, q: '' });
    search.focus();
  });
  $('all').addEventListener('click', () => changeFilters(emptyFilters));
  $('cli').addEventListener('change', () => changeFilters({ cli: $('cli').checked }));
  $('options').addEventListener('click', event => {
    const id = event.target.closest('button')?.dataset.id;
    if (!id) return;
    const value = (draft || state)[mode] === id ? '' : id;
    changeFilters({ category: '', pack: '', [mode]: value });
  });
  for (const [id, next] of [['categories', 'category'], ['packs', 'pack']]) {
    $(id).addEventListener('click', () => { mode = next; renderFilters(); });
  }
  $('openFilters').addEventListener('click', () => {
    draft = { ...state };
    renderFilters();
    dialog.showModal();
    $('drawerBody').scrollTop = 0;
    focus($('closeFilters'));
  });
  $('closeFilters').addEventListener('click', () => dialog.close());
  $('clearFilters').addEventListener('click', () => changeFilters(emptyFilters));
  $('apply').addEventListener('click', () => {
    const { category, pack, cli } = draft;
    draft = null;
    dialog.close();
    updateResults({ category, pack, cli });
  });
  dialog.addEventListener('close', dismissFilters);
  $('closeManual').addEventListener('click', () => $('manual').close());
  for (const modal of [dialog, $('manual')]) {
    modal.addEventListener('click', event => {
      if (event.target !== modal) return;
      const rect = modal.getBoundingClientRect();
      if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) modal.close();
    });
  }
  $('back').addEventListener('click', back);
  $('control').addEventListener('change', () => {
    state.control = $('control').checked;
    if (!state.skill) state.skill = selected.name;
    renderGraph();
    saveRoute();
    announce([...$('legend').children].map(item => item.textContent).join(', ') + '. ' + $('mapNote').textContent);
  });
  for (const button of document.querySelectorAll('[data-copy]')) {
    button.addEventListener('click', () => copyText(button, $(button.dataset.copy).textContent));
  }
  list.addEventListener('click', event => {
    const button = event.target.closest('.skill');
    if (button) select(button.dataset.name, event.detail === 0);
  });
  list.addEventListener('keydown', event => {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    const i = rows.findIndex(skill => skill.name === event.target.dataset.name);
    const target = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: rows.length - 1 }[event.key];
    if (!Number.isInteger(target)) return;
    event.preventDefault();
    const next = rows[Math.max(0, Math.min(rows.length - 1, target))];
    if (phone.matches) {
      event.target.tabIndex = -1;
      const button = rowButtons.get(next.name);
      button.tabIndex = 0;
      focus(button);
      reveal(button);
    } else select(next.name, true, true);
  });
  document.addEventListener('keydown', event => {
    if (state.view !== 'catalog' || event.isComposing || event.target === languages || dialog.open || $('manual').open) return;
    const full = document.body.classList.contains('detail-open');
    if (event.key === 'Escape') {
      if (full) back();
      else if (event.target === search && search.value) $('clear').click();
      else if (details.contains(event.target)) restoreList({ row: selected?.name });
      else return;
      event.preventDefault();
    } else if (!full && ((event.key === '/' && event.target !== search && !event.altKey && !event.metaKey && !event.ctrlKey)
      || ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k'))) {
      event.preventDefault();
      search.focus();
      search.select();
    } else if (event.target === search && rows.length && ['ArrowDown', 'Enter'].includes(event.key)) {
      event.preventDefault();
      if (event.key === 'Enter') select(rows[0].name, true);
      else {
        const button = rowButtons.get(rows[0].name);
        focus(button);
        reveal(button);
      }
    }
  });

  if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
  window.addEventListener('popstate', loadRoute);
  window.addEventListener('hashchange', loadRoute);
  phone.addEventListener('change', responsive);
  drawer.addEventListener('change', responsive);
  if ('ResizeObserver' in window) new ResizeObserver(renderTables).observe($('bytes'));
  else window.addEventListener('resize', renderTables);
  initScenarios();
  translate();
  render();
  responsive();
})();
