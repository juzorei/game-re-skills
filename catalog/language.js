function routeLanguage({ hash, search }, supported) {
  const lang = new URLSearchParams(hash.slice(1)).get('lang') ?? new URLSearchParams(search).get('lang');
  return supported.includes(lang) ? lang : 'en';
}
