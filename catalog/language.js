function routeLanguage({ hash, search }, supported) {
  const lang = new URLSearchParams(hash.slice(1)).get('lang') ?? new URLSearchParams(search).get('lang');
  const code = lang?.toLowerCase();
  return supported.find(value => value.toLowerCase() === code || value.split('-')[0] === code) || 'en';
}

function workspaceRoute(params) {
  const view = ['toolkit', 'workbench', 'benchmarks'].includes(params.get('view')) ? params.get('view') : 'catalog';
  const tool = ['frames', 'strings'].includes(params.get('tool')) ? params.get('tool') : 'saves';
  return { view, tool, shared: view === 'toolkit' ? params.get('set') || '' : '' };
}

// Keep a return route on this history entry, not in a link copied from a tool.
function catalogParams(params, entry) {
  if (workspaceRoute(params).view === 'catalog' || typeof entry?.catalog !== 'string') return params;
  return new URLSearchParams(entry.catalog.slice(1));
}

// Only public navigation state belongs in a URL, never input files or a stored list.
function workspaceHash(route) {
  const p = new URLSearchParams({ lang: route.lang });
  if (route.view === 'catalog') {
    for (const key of ['q', 'cli', 'category', 'pack', 'skill', 'control']) {
      if (route[key]) p.set(key, route[key] === true ? '1' : route[key]);
    }
  } else {
    p.set('view', route.view);
    if (route.view === 'workbench') p.set('tool', route.tool);
    if (route.view === 'toolkit' && route.shared) p.set('set', route.shared);
  }
  return '#' + p.toString();
}

// Translations change row heights. Track the first visible skill relative to the sticky heading.
function languageAnchor(buttons, edge) {
  for (const [name, button] of buttons) {
    const rect = button.getBoundingClientRect();
    if (rect.bottom > edge) return { name, offset: rect.top - edge };
  }
  return null;
}

function languageScroll(anchor, buttons, edge) {
  const button = buttons.get(anchor?.name);
  if (!button) return 0;
  const rect = button.getBoundingClientRect();
  return rect.top - edge - Math.max(anchor.offset, 1 - rect.height);
}
