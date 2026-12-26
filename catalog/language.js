function routeLanguage({ hash, search }, supported) {
  const lang = new URLSearchParams(hash.slice(1)).get('lang') ?? new URLSearchParams(search).get('lang');
  const code = lang?.toLowerCase();
  return supported.find(value => value.toLowerCase() === code || value.split('-')[0] === code) || 'en';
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
