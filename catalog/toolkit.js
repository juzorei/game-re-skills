function createToolkit(options) {
  'use strict';

  const { root, catalog, byName, t, el, download, openSkill, goCatalog, shareURL, copyText, announce, onChange } = options;
  const storageKey = 'game-re-skills.toolkit.v1';
  const maxTitle = 80;
  const emptyList = () => ({ title: '', skills: [] });
  const cleanTitle = value => value.replace(/[\u0000-\u001f\u007f\u2028\u2029]/g, ' ').trim().slice(0, maxTitle);
  const known = name => typeof name === 'string' && byName.has(name);
  const unique = names => [...new Set(names.filter(known))];
  const displayName = list => list.title || t('kitDefault');
  let lastStored;
  // Once a read is lossy or a write is unsafe, this session stays in memory.
  let storageWarning = '';
  let mounted = false;
  let preview = null;
  let controls;

  // A read, including a visit via a shared URL, must never repair or overwrite storage.
  function load() {
    const initial = { active: 0, lists: [emptyList()] };
    try {
      lastStored = localStorage.getItem(storageKey);
    } catch {
      storageWarning = 'kitMemory';
      return initial;
    }
    if (lastStored === null) return initial;
    let data;
    try {
      data = JSON.parse(lastStored);
    } catch {
      storageWarning = 'kitUnreadable';
      return initial;
    }
    if (!Array.isArray(data?.lists) || !data.lists.length) {
      storageWarning = 'kitUnreadable';
      return initial;
    }
    const lists = [];
    let active = 0;
    if (!Number.isInteger(data.active) || data.active < 0 || data.active >= data.lists.length) {
      storageWarning = 'kitUnreadable';
    }
    data.lists.forEach((list, index) => {
      if (typeof list?.title !== 'string' || !Array.isArray(list.skills)) {
        storageWarning = 'kitUnreadable';
        return;
      }
      const title = cleanTitle(list.title);
      const skills = unique(list.skills);
      if (title !== list.title || skills.length !== list.skills.length) storageWarning = 'kitUnreadable';
      if (index === data.active) active = lists.length;
      lists.push({ title, skills });
    });
    return lists.length ? { active, lists } : initial;
  }

  const state = load();
  const current = () => state.lists[state.active];
  const title = () => displayName(current());
  const has = name => current().skills.includes(name);
  const count = () => current().skills.length;

  function syncStorage(write) {
    if (storageWarning) return;
    try {
      const next = write ? JSON.stringify(state) : null;
      if (localStorage.getItem(storageKey) !== lastStored) {
        storageWarning = 'kitConflict';
      } else if (write) {
        localStorage.setItem(storageKey, next);
        lastStored = next;
      }
    } catch {
      storageWarning = 'kitMemory';
    }
  }

  function notify(message) {
    announce(storageWarning ? `${message} ${t(storageWarning)}` : message);
  }

  function changed(message) {
    syncStorage(true);
    if (mounted) draw();
    onChange();
    notify(message);
  }

  function toggle(name) {
    if (!known(name)) return false;
    const skills = current().skills;
    const index = skills.indexOf(name);
    if (index < 0) skills.push(name);
    else skills.splice(index, 1);
    changed(`${t(index < 0 ? 'kitAdded' : 'kitRemoved')}: ${name}`);
    return index < 0;
  }

  function merge(names) {
    const before = count();
    current().skills = unique([...current().skills, ...names]);
    return count() - before;
  }

  function addMany(names) {
    const added = merge(names);
    if (added) changed(`${t('kitAdded')}: ${added}`);
    return added;
  }

  function icon(id) {
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('class', 'icon');
    svg.setAttribute('aria-hidden', 'true');
    const use = document.createElementNS(ns, 'use');
    use.setAttribute('href', '#i-' + id);
    svg.append(use);
    return svg;
  }

  function action(key, handler, cls = 'outline', symbol = '') {
    const button = el('button', cls);
    button.type = 'button';
    if (symbol) button.append(icon(symbol));
    button.append(el('span', '', t(key)));
    button.addEventListener('click', handler);
    return button;
  }

  function listControls(draft) {
    const bar = el('div', 'kit-bar');
    const heading = el('h2', 'kit-heading');
    heading.append(icon('stack'), el('span', '', t('kitLists')));
    const select = el('select', 'kit-select');
    select.setAttribute('aria-label', t('kitActive'));
    state.lists.forEach((list, index) => {
      const option = el('option', '', displayName(list));
      option.value = String(index);
      select.append(option);
    });
    select.value = String(state.active);
    select.addEventListener('change', () => {
      const index = Number(select.value);
      if (index === state.active || !state.lists[index]) return;
      state.active = index;
      changed(`${t('kitActive')}: ${title()}`);
      controls.select.focus();
    });
    controls.select = select;
    const actions = el('div', 'kit-actions');
    const editor = el('div', 'kit-editor');
    function cancel() {
      controls.readDraft = null;
      editor.replaceChildren();
      editor.hidden = true;
      actions.hidden = false;
      select.disabled = false;
      opener.focus();
    }
    let opener;
    function edit(button, mode, draftValue) {
      opener = button;
      actions.hidden = true;
      select.disabled = true;
      editor.hidden = false;
      const back = action('kitCancel', cancel);
      if (mode === 'delete') {
        const warning = el('p', 'kit-danger', `${t('kitDeleteQuestion')} ${title()}`);
        const confirm = action('kitConfirmDelete', () => {
          state.lists.splice(state.active, 1);
          if (!state.lists.length) state.lists.push(emptyList());
          state.active = Math.min(state.active, state.lists.length - 1);
          changed(`${t('kitActive')}: ${title()}`);
          controls.select.focus();
        }, 'outline kit-danger');
        editor.append(warning, back, confirm);
        back.focus();
        return;
      }
      const rename = mode === 'rename';
      const form = el('form', 'kit-form');
      const input = el('input', 'kit-input');
      input.type = 'text';
      input.maxLength = maxTitle;
      input.autocomplete = 'off';
      input.placeholder = t('kitName');
      input.setAttribute('aria-label', t('kitName'));
      input.value = draftValue ?? (rename ? title() : '');
      controls.readDraft = () => ({ mode, value: input.value });
      const submit = el('button', 'primary', t(rename ? 'kitSave' : 'kitCreate'));
      submit.type = 'submit';
      const error = el('p', 'kit-danger');
      error.setAttribute('role', 'alert');
      form.append(input, submit, back, error);
      form.addEventListener('submit', event => {
        event.preventDefault();
        const value = cleanTitle(input.value);
        const taken = state.lists.some((list, index) => (!rename || index !== state.active) && displayName(list) === value);
        if (!value || taken) {
          error.textContent = t(value ? 'kitNameTaken' : 'kitNameRequired');
          input.setAttribute('aria-invalid', 'true');
          input.focus();
          return;
        }
        if (rename && title() === value) return cancel();
        if (rename) current().title = value;
        else state.active = state.lists.push({ title: value, skills: [] }) - 1;
        changed(`${t('kitActive')}: ${title()}`);
        controls.select.focus();
      });
      editor.append(form);
      if (draftValue === undefined) input.focus();
    }
    editor.hidden = true;
    editor.addEventListener('keydown', event => {
      if (event.key === 'Escape' && !event.isComposing) {
        event.preventDefault();
        event.stopPropagation();
        cancel();
      }
    });
    for (const [key, mode] of [['kitNew', 'new'], ['kitRename', 'rename'], ['kitDelete', 'delete']]) {
      const button = action(key, () => edit(button, mode));
      actions.append(button);
      if (draft?.mode === mode) edit(button, mode, draft.value);
    }
    bar.append(heading, select, actions, editor);
    return bar;
  }

  function previewControls() {
    const bar = el('div', 'kit-preview');
    const info = el('div');
    info.append(el('h2', '', t('kitPreview')), el('p', '', preview.length
      ? `${t('kitPreviewHint')}: ${title()}` : t('kitUnavailable')));
    const actions = el('div', 'kit-actions');
    function finish(accept) {
      const added = accept ? merge(preview) : 0;
      preview = null;
      // Even a duplicate may exist only in memory if another tab changed the list.
      if (accept) syncStorage(added > 0);
      draw();
      if (accept && storageWarning) onChange(true, true);
      else onChange(true);
      if (added) notify(`${t('kitAdded')}: ${added}`);
      controls.select.focus();
    }
    if (preview.length) actions.append(action('kitAccept', () => finish(true), 'primary', 'check'));
    actions.append(action('kitDismiss', () => finish(false)));
    bar.append(info, actions);
    return bar;
  }

  function skillList(names) {
    const section = el('div', 'kit-skills');
    const head = el('div', 'kit-line');
    const heading = el('h3', 'kit-heading');
    heading.append(el('span', '', t('kitSkills')), el('span', 'amount', names.length));
    head.append(heading);
    if (!preview) head.append(controls.browse);
    const list = el('ul', 'kit-rows');
    list.setAttribute('role', 'list');
    const lang = document.documentElement.lang;
    names.forEach((name, index) => {
      const skill = byName.get(name);
      const row = el('li', 'kit-row');
      const text = el('div');
      const open = el('button', 'kit-open');
      open.type = 'button';
      open.append(el('span', '', name), icon('next'));
      open.addEventListener('click', () => openSkill(name));
      text.append(open);
      const summary = skill.description?.[lang] || skill.description?.en;
      if (summary) text.append(el('p', 'kit-summary', summary));
      row.append(text);
      if (!preview) {
        const remove = el('button', 'square kit-remove');
        remove.type = 'button';
        remove.title = `${t('kitRemove')}: ${name}`;
        remove.setAttribute('aria-label', remove.title);
        remove.append(icon('close'));
        remove.addEventListener('click', () => {
          toggle(name);
          (controls.remove[index] || controls.remove[index - 1] || controls.browse).focus();
        });
        controls.remove.push(remove);
        row.append(remove);
      }
      list.append(row);
    });
    section.append(head, list);
    return section;
  }

  function output(names) {
    const panel = el('div', 'kit-output');
    const command = `npx skills add juzorei/game-re-skills --skill ${names.join(' ')}`;
    const terminal = el('div', 'terminal');
    terminal.append(icon('cli'), el('code', '', command));
    const copy = action('kitCopyCommand', () => copyText(copy, command), 'primary copy', 'copy');
    const share = action('kitShare', () => copyText(share, shareURL([...names])), 'outline copy', 'copy');
    const actions = el('div', 'kit-actions');
    const json = action('kitJson', () => {
      const data = { title: title(), version: catalog.version, skills: names };
      download('game-re-skills-toolkit.json', JSON.stringify(data, null, 2) + '\n', 'application/json;charset=utf-8');
    });
    const markdown = action('kitMarkdown', () => {
      const heading = title().replace(/[!"#$%&'()*+,\-./:;<=>?@[\\\]^_`{|}~]/g, '\\$&');
      const rows = names.map(name => `- \`${name}\``).join('\n');
      const text = `# ${heading}\n\n${rows}\n\n\`\`\`sh\n${command}\n\`\`\`\n`;
      download('game-re-skills-toolkit.md', text, 'text/markdown;charset=utf-8');
    });
    actions.append(share, json, markdown);
    panel.append(el('h3', '', t('kitInstall')), terminal, copy, el('p', 'kit-hint', t('kitManual')),
      el('h3', 'kit-export', t('kitExport')), actions, el('p', 'kit-hint', t('kitLinkHint')));
    return panel;
  }

  function draw(draft) {
    const content = el('div', 'kit-content');
    controls = { remove: [], browse: action('kitBrowse', () => goCatalog(), 'outline', 'grid') };
    content.append(preview ? previewControls() : listControls(draft));
    if (storageWarning) {
      const warning = el('p', 'kit-warning', t(storageWarning));
      warning.setAttribute('role', 'status');
      content.append(warning);
    }
    const names = preview || current().skills;
    if (names.length) {
      const body = el('div', preview ? 'kit-readonly' : 'kit-layout');
      body.append(skillList(names));
      if (!preview) body.append(output(names));
      content.append(body);
    } else if (!preview) {
      const empty = el('div', 'kit-empty');
      empty.append(icon('folder'), el('h3', '', t('kitEmpty')), el('p', '', t('kitEmptyHint')), controls.browse);
      content.append(empty);
    }
    root.replaceChildren(content);
  }

  function render(shared = '') {
    mounted = true;
    // Even an all-unknown link is a preview, not an editable empty local list.
    preview = shared ? unique(shared.split(',')) : null;
    draw(controls?.readDraft?.());
  }

  return { render, toggle, addMany, has, count, title };
}
