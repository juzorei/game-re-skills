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
  const text = {
    skip: ['Перейти к скиллам', 'Skip to skills'],
    tagline: ['Реверс игр для ИИ-агентов', 'Game reverse engineering for AI agents'],
    title: ['Каталог скиллов', 'Skill catalog'],
    meta: ['Скиллы для ИИ-агентов: анализ игровых файлов, модов, журналов и производительности.', 'Skills for AI agents to analyze game files, mods, logs and performance.'],
    language: ['Язык', 'Language'],
    searchLabel: ['Поиск по всем полям на русском и английском', 'Search all fields in English and Russian'],
    search: ['Найти скилл по названию, задаче или формату', 'Search skills by name, task or file format'],
    shortSearch: ['Найти скилл или задачу', 'Search skills or tasks'],
    findAgain: ['К поиску', 'Back to search'],
    clear: ['Очистить поиск', 'Clear search'],
    scenarios: ['Сценарии', 'Scenarios'],
    mod: ['Мод не загружается', 'A mod won’t load'],
    frame: ['После патча игра дёргается', 'The game stutters after a patch'],
    bytes: ['Какие байты изменились?', 'Which bytes changed?'],
    filters: ['Фильтры', 'Filters'],
    all: ['Все скиллы', 'All skills'],
    cli: ['Только с CLI', 'CLI only'],
    modes: ['Разделы каталога', 'Catalog sections'],
    categories: ['Рубрики', 'Categories'],
    packs: ['Наборы', 'Packs'],
    skills: ['Скиллы', 'Skills'],
    browse: ['Выбор', 'Browse'],
    found: ['Найдено', 'Matches'],
    step: ['Шаг', 'Step'],
    remove: ['Снять фильтр', 'Remove filter'],
    stepList: ['Шаги', 'Steps'],
    noResults: ['Скиллы не найдены', 'No skills found'],
    tryAgain: ['Измените запрос или снимите фильтры.', 'Try a different search or remove the filters.'],
    reset: ['Сбросить всё', 'Reset all'],
    removeFilters: ['Сбросить', 'Reset'],
    apply: ['Показать', 'Show results'],
    close: ['Закрыть', 'Close'],
    back: ['К списку', 'Back to list'],
    noSelection: ['Здесь появятся описание и команда установки.', 'Select a skill to see its description and install command.'],
    install: ['Установка', 'Installation'],
    copy: ['Копировать', 'Copy'],
    copyCommand: ['Копировать команду установки', 'Copy install command'],
    copyPrompt: ['Копировать запрос агенту', 'Copy agent prompt'],
    copied: ['Скопировано', 'Copied'],
    manual: ['Скопируйте текст вручную', 'Copy the text manually'],
    prompt: ['Запрос агенту', 'Agent prompt'],
    input: ['Что передать', 'Input'],
    result: ['Результат', 'Result'],
    limit: ['Ограничения', 'Limitations'],
    map: ['Карта изменений', 'Byte changes'],
    control: ['Контроль', 'Control'],
    offset: ['Смещение', 'Offset'],
    before: ['До', 'Before'],
    after: ['После', 'After'],
    idle: ['Контроль', 'Control'],
    delta: ['изменён', 'changed'],
    noise: ['меняется и без действия', 'also changes without the action'],
    idleOnly: ['меняется только в контроле', 'changes only in the control'],
    extra: ['в конце', 'at the end'],
    hint: ['Включите контроль, чтобы сравнить с выгрузкой без действия.', 'Turn on the control to compare with a capture taken without the action.'],
    caveat: ['Кандидаты ещё нужно проверить на другой выгрузке.', 'Verify the candidates against another capture.'],
    mismatch: ['Фильтры из ссылки скрывали выбранный скилл. Показана его карточка без фильтров.', 'The linked filters excluded this skill. Showing it without filters.'],
    missing: ['Скилл из ссылки не найден в этой версии каталога.', 'The linked skill is not available in this catalog version.'],
    failed: ['Не удалось открыть данные каталога. Проверьте целостность файла.', 'Could not open the catalog data. Check that the file is complete.']
  };

  const params = () => new URLSearchParams(location.hash.slice(1) || location.search);
  const language = () => routeLanguage(location, ['en', 'ru']);
  const pair = value => ['ru', 'en'].every(lang => typeof value?.[lang] === 'string' && value[lang].trim());
  const fields = ['category', 'description', 'query', 'input', 'result', 'limit'];
  let catalog;
  try {
    catalog = JSON.parse(document.getElementById('catalog').textContent);
    const ids = new Set();
    for (const skill of catalog.skills) {
      if (typeof skill.name !== 'string' || !/^[a-z0-9]+(-[a-z0-9]+)*$/.test(skill.name) || ids.has(skill.name)
        || typeof skill.cli !== 'boolean' || !fields.every(key => pair(skill[key]))) throw new Error('Invalid skill card');
      ids.add(skill.name);
    }
    if (!ids.size || !Array.isArray(catalog.packs) || !catalog.packs.every(pack => pack.id && pair(pack.title)
      && Array.isArray(pack.steps) && pack.steps.length && pack.steps.every(step => ids.has(step.name) && pair(step.why)))) {
      throw new Error('Invalid packs or missing skills');
    }
    for (const key of ['before', 'after', 'idle']) {
      if (!Array.isArray(catalog.example[key]) || !catalog.example[key].every(byte => typeof byte === 'string' && /^[0-9A-F]{2}$/.test(byte))) {
        throw new Error('Invalid byte example');
      }
    }
  } catch (error) {
    console.error('Catalog data:', error);
    const en = language() === 'en';
    document.documentElement.lang = en ? 'en' : 'ru';
    $('content').hidden = $('skip').hidden = $('languages').hidden = true;
    $('failure').textContent = text.failed[Number(en)];
    $('failure').hidden = false;
    return;
  }

  const byName = new Map(catalog.skills.map(skill => [skill.name, skill]));
  const categories = new Map();
  const packs = new Map(catalog.packs.map(pack => [pack.id, pack]));
  const normalize = value => String(value).normalize('NFKC').toLowerCase().replace(/ё/g, 'е').replace(/[\s_\-‐‑–—]+/g, ' ').trim();
  const index = new Map();
  for (const skill of catalog.skills) {
    const id = skill.category.en;
    if (!categories.has(id)) categories.set(id, { title: skill.category, count: 0 });
    categories.get(id).count++;
    const words = fields.flatMap(key => [skill[key].ru, skill[key].en]);
    for (const pack of catalog.packs) {
      const step = pack.steps.find(item => item.name === skill.name);
      if (step) words.push(pack.id, pack.title.ru, pack.title.en, step.why.ru, step.why.en);
    }
    index.set(skill, {
      name: normalize(skill.name),
      summary: normalize(`${skill.description.ru} ${skill.description.en}`),
      all: normalize([skill.name, ...words, skill.cli ? 'cli' : ''].join(' '))
    });
  }

  let routeWarning = '';
  function readRoute() {
    routeWarning = '';
    const p = params();
    const pack = packs.has(p.get('pack')) ? p.get('pack') : '';
    const category = !pack && [...categories.keys()].find(key => key === p.get('category') || categories.get(key).title.ru === p.get('category'));
    return {
      lang: language(),
      q: p.get('q') || '', cli: p.get('cli') === '1',
      pack, category: category || '', skill: p.get('skill') || '', control: p.get('control') === '1'
    };
  }

  function routeHash(route) {
    const p = new URLSearchParams({ lang: route.lang });
    for (const key of ['q', 'cli', 'category', 'pack', 'skill', 'control']) {
      if (route[key]) p.set(key, route[key] === true ? '1' : route[key]);
    }
    return '#' + p.toString();
  }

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

  function matching({ q, category, pack, cli }) {
    const query = normalize(q);
    const terms = query.split(' ').filter(Boolean);
    const source = pack ? packs.get(pack).steps.map(step => byName.get(step.name)).filter(Boolean) : catalog.skills;
    const rows = source.filter(skill => (!cli || skill.cli) && (!category || skill.category.en === category)
      && terms.every(term => index.get(skill).all.includes(term)));
    if (pack) return rows; // A pack is an ordered procedure, not a relevance ranking.
    function rank(skill) {
      if (!query) return skill.name === exampleSkill ? 0 : 1;
      const { name, summary } = index.get(skill);
      if (name === query) return 0;
      if (name.startsWith(query)) return 1;
      if (terms.every(term => name.includes(term))) return 2;
      return terms.every(term => summary.includes(term)) ? 3 : 4;
    }
    return rows.sort((a, b) => rank(a) - rank(b));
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
  const t = key => text[key][Number(state.lang === 'en')];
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
    document.querySelectorAll('[data-lang]').forEach(button => pressed(button, state.lang === button.dataset.lang));
    search.placeholder = t(phone.matches ? 'shortSearch' : 'search');
    for (const id of ['clear', 'filters', 'modes', 'copyCommand', 'copyPrompt']) label($(id), t(id));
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
  }

  // When only a hidden field matches, show the evidence for the match in the list.
  function summary(skill, step) {
    const terms = normalize(state.q).split(' ').filter(Boolean);
    const node = el('span', 'summary');
    const primary = step ? local(step.why) : local(skill.description);
    const visible = normalize(`${skill.name} ${primary}`);
    const missing = terms.find(term => !visible.includes(term));
    let value = primary;
    if (missing) {
      const other = state.lang === 'ru' ? 'en' : 'ru';
      const candidates = [...fields.map(k => [({ category: t('categories'), description: '', query: t('prompt') })[k] ?? t(k), local(skill[k])]),
        ...fields.map(k => [other.toUpperCase(), skill[k][other]])];
      for (const pack of catalog.packs) {
        const entry = pack.steps.find(item => item.name === skill.name);
        if (!entry) continue;
        candidates.push([t('packs'), `${local(pack.title)} · ${local(entry.why)}`],
          [other.toUpperCase(), `${pack.title[other]} · ${entry.why[other]}`], [pack.id, local(pack.title)]);
      }
      const hit = candidates.find(([label, field]) => normalize(field).includes(missing) || label === missing);
      if (hit) value = (hit[0] ? hit[0] + ': ' : '') + hit[1];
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

  function quantity(n, en, one, few, many) {
    if (state.lang === 'en') return `${n} ${en}${n === 1 ? '' : 's'}`;
    const plural = n % 100 >= 11 && n % 100 <= 14 ? many : n % 10 === 1 ? one : n % 10 >= 2 && n % 10 <= 4 ? few : many;
    return `${n} ${plural}`;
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
    legend.replaceChildren(el('strong', '', quantity(changed.length, 'difference', 'отличие', 'отличия', 'отличий')));
    if (state.control) legend.append(el('strong', 'candidates', quantity(candidates, 'candidate', 'кандидат', 'кандидата', 'кандидатов')));
    if (tail.length) {
      const extra = el('span', 'extra');
      const sign = catalog.example.after.length > catalog.example.before.length ? '+' : '−';
      extra.append(`${sign}${quantity(tail.length, 'byte', 'байт', 'байта', 'байтов')} ${t('extra')}`, el('code', '', tail.join(' ').toUpperCase()));
      legend.append(extra);
    }
    const note = $('mapNote');
    note.replaceChildren();
    if (state.control) {
      for (const offset of background) note.append(el('strong', '', `${t('offset')} ${offset} ${t('noise')}. `));
      for (const offset of graph.idleOnly) note.append(`${t('offset')} ${offset} ${t('idleOnly')}. `);
      note.append(t('caveat'));
    } else {
      note.append(t('hint'));
    }
  }

  function resetCopy(button) {
    clearTimeout(copyTimers.get(button));
    button.querySelector('use').setAttribute('href', '#i-copy');
    button.querySelector('span').textContent = t('copy');
    label(button, t(button.id));
  }

  function renderDetail() {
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
  async function copy(button) {
    const request = ++lastCopy;
    const target = $(button.dataset.copy);
    const value = target.textContent;
    const skill = selected;
    const current = () => request === lastCopy && selected === skill && target.textContent === value;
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
    button.querySelector('use').setAttribute('href', '#i-check');
    button.querySelector('span').textContent = t('copied');
    label(button, t('copied'));
    announce(t('copied'));
    copyTimers.set(button, setTimeout(() => resetCopy(button), 1800));
  }

  $('languages').addEventListener('click', event => {
    const lang = event.target.closest('[data-lang]')?.dataset.lang;
    if (!lang || state.lang === lang) return;
    state.lang = lang;
    translate();
    render();
    saveRoute();
    if (!phone.matches && state.skill) reveal(rowButtons.get(state.skill));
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
  for (const button of document.querySelectorAll('[data-copy]')) button.addEventListener('click', () => copy(button));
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
    if (event.isComposing || dialog.open || $('manual').open) return;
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
