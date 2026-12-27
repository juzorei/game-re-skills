function normalize(value) {
  return String(value).normalize('NFKC').toLowerCase().replace(/ё/g, 'е').replace(/[\s_\-‐‑–—]+/g, ' ').trim();
}

function createCatalogSearch(catalog, messages) {
  const fields = ['category', 'description', 'query', 'input', 'result', 'limit'];
  // Translate vocabulary, not queries or expected skill IDs. Targets are words
  // in public names, descriptions or route titles; the index decides what fits.
  const vocabulary = {
    savegame: `save saves savegames savefile savefiles сейв сейва сейвы сейвов сейвами
      сохранение сохранения сохранений сохранении сохранению сохранениях сохранениями
      partida partidas guardado guardada guardados guardadas salvo salvos salvamento salvamentos
      spielstand spielstände spielständen sauvegarde sauvegardes 存档 存檔 セーブ セーブデータ`,
    localization: `localisation translation translations translated перевод перевода переводе переводы переводов
      локализация локализации локализацию переводах traducción traducciones traduções tradução localização
      übersetzung übersetzungen traduction traductions localisation 翻译 译文 本地化 翻訳 ローカライズ`,
    placeholders: `placeholder variable variables substitution substitutions подстановка подстановки подстановок
      подстановках переменная переменные переменной переменных переменную плейсхолдер плейсхолдеры
      marcador marcadores variável variáveis platzhalter variablen paramètre paramètres 占位符 变量 変数 プレースホルダー`,
    delimiters: `delimiter separator separators разделитель разделители разделителя разделителей разделителем разделителях
      делимитер separador separadores delimitador delimitadores trennzeichen trennsymbol séparateur séparateurs
      délimiteur délimiteurs 分隔符 分隔号 区切り 区切り文字`,
    quote: `quotes quoted quoting кавычки кавычек кавычках comillas aspas anführungszeichen guillemets 引号 引用符`,
    stutter: `stutters stuttering hitching lag lags lagging тормозит тормоза тормозить торможение лагает лаги
      фриз фризы фризит дергается рывки заикания tirón tirones engasgos engasga travando travamentos
      ruckelt ruckeln ruckler saccade saccades 卡顿 掉帧 カクつく カクつき 重い`,
    frame: `frames кадр кадра кадры кадров кадрами fotograma fotogramas quadro quadros image images 帧 フレーム`,
    time: `times timing timings время времена времени интервал интервалы длительность tiempo tiempos tempo tempos
      zeit zeiten temps durée 时间 耗时 時間 タイム`,
    'frame time': `frametime frametimes фреймтайм фреймтаймы фреймтайма framezeit framezeiten 帧时长 フレーム時間`,
    json: '', csv: ''
  };
  // Function words and common task modifiers are optional only after a domain
  // has been recognized. Every other word still has to occur on the same card.
  const modifiers = `a an the of for in my on with and is are from to two 2 files file game games why how what
    compare comparing comparison diff difference differences check missing lost broken wrong incorrect invalid bad
    text texts strings keys mismatch after before since patch update upgrade
    в во у по на с со и из до после между чем два двух файлы файлов игра игры почему как что
    сравни сравнить сравнение сравнения отличаются разница разницу проверить проверка найти
    пропал пропала пропали потеряны потерян пропущен пропущены отсутствует отсутствуют нет
    неверный неверным неверные неправильный неправильным неправильные
    ошибка ошибки текст тексты строка строки строк ключ ключи ключей патч патча обновление обновления
    de del la el los las un una en por tras después juego juegos comparar comparación dos
    faltan falta perdido perdida incorrecto texto textos cadenas claves parche actualizar actualización
    um uma do da no na em os as o entre duas dois jogo jogos diferença comparação
    faltando perdeu ausente ausentes errado errada chaves depois após atualização
    ein eine das die der in im mit nach seit dem zwei spiel vergleichen vergleich prüfen
    fehlt fehlen fehlende falsches falsch schlüssel texte update patch
    le les des du dans par à et sur deux jeu comparer comparaison différence différences
    manquant manquants manquantes absent absente mauvais incorrect clés textes chaînes depuis après mise jour
    比较 对比 两个 两份 的 检查 发现 错误 不对 缺少 缺失 丢失 丢了 文本 字符串 键 游戏 更新 补丁 后
    の を が に で と 比較 確認 ゲーム 更新 後 パッチ 文字列 キー 欠落 抜けている 消えた 違う 誤り`;
  const fold = text => text.normalize('NFD').replace(/(\p{Script=Latin})\p{M}+/gu, '$1').normalize('NFC');
  const lexicon = new Map();
  for (const [target, forms] of Object.entries(vocabulary)) {
    if (!target.includes(' ')) lexicon.set(target, target);
    for (const form of fold(forms).split(/\s+/)) {
      if (form) lexicon.set(form, target);
    }
  }
  for (const word of fold(modifiers).split(/\s+/)) lexicon.set(word, '');
  const cjk = [...lexicon.keys()].filter(word => /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}]/u.test(word));
  const boundaries = new RegExp(cjk.sort((a, b) => b.length - a.length).join('|'), 'gu');
  const spellings = [...lexicon].filter(([word, target]) => target && word.length >= 4 && /^[a-zа-я]+$/.test(word));

  // One insertion, deletion, substitution or adjacent swap. Four-letter
  // words only allow swaps, and short abbreviations are never guessed.
  function near(a, b) {
    if (a[0] !== b[0] || Math.abs(a.length - b.length) > 1) return false;
    let i = 0;
    while (i < a.length && a[i] === b[i]) i++;
    if (a.length === b.length && a[i] === b[i + 1] && a[i + 1] === b[i]) {
      return a.slice(i + 2) === b.slice(i + 2);
    }
    if (Math.min(a.length, b.length) < 5) return false;
    if (a.length > b.length) return a.slice(i + 1) === b.slice(i);
    if (a.length < b.length) return a.slice(i) === b.slice(i + 1);
    return a.slice(i + 1) === b.slice(i + 1);
  }

  const tokenize = text => text.replace(boundaries, ' $& ').match(/[\p{L}\p{N}]+/gu) || [];
  const subjects = ['placeholders', 'delimiters', 'quote', 'savegame', 'frame time', 'stutter', 'localization'];

  // Use the same vocabulary in both directions, but never correct a card.
  // Retain its original spelling so a match can cite real localized evidence.
  function cardWords(text) {
    const words = new Map();
    for (const word of tokenize(text)) {
      const target = lexicon.get(fold(normalize(word)));
      if (target) words.set(target, word);
    }
    if (words.has('frame') && words.has('time')) words.set('frame time', '');
    return words;
  }

  function expand(query) {
    const topics = new Set();
    const literal = [];
    for (const word of tokenize(fold(query))) {
      let target = lexicon.get(word);
      if (target === undefined && word.length >= 4) target = spellings.find(([form]) => near(word, form))?.[1];
      if (target === undefined) literal.push(word);
      else if (target) topics.add(target);
    }
    if (topics.has('frame') && topics.has('time')) {
      topics.delete('frame');
      topics.delete('time');
      topics.add('frame time');
    }
    const subject = subjects.find(term => topics.has(term));
    if (!subject) return null;
    if (subject === 'quote' || subject === 'delimiters') topics.add('csv');
    if (subject === 'placeholders') topics.add('localization');
    return { topics: [...topics], literal, subject };
  }

  const byName = new Map(catalog.skills.map(skill => [skill.name, skill]));
  const routes = new Map();
  const phrases = new Map();
  const index = new Map();
  for (const skill of catalog.skills) {
    const name = normalize(skill.name);
    const nameWords = cardWords(name);
    const description = cardWords(skill.description.en);
    index.set(skill, {
      name, nameWords,
      core: new Set([...nameWords.keys(), ...description.keys()]),
      evidence: new Map([['en', description]]),
      summary: normalize(Object.values(skill.description).join(' ')),
      all: normalize([skill.name, ...fields.flatMap(key => Object.values(skill[key])), skill.cli ? 'cli' : ''].join(' '))
    });
  }

  // A scenario button describes the whole route, including steps with different wording.
  const buttons = new Map([['mods', 'mod'], ['stutter', 'frame'], ['bytes', 'bytes']]);
  const phraseKey = text => text.replace(/[’'?¿!。]/g, '').trim();
  for (const pack of catalog.packs) {
    const steps = pack.steps.map(step => byName.get(step.name)).filter(Boolean);
    routes.set(pack.id, { steps, titles: pack.title, title: pack.title.en });
    for (const step of pack.steps) {
      const entry = index.get(byName.get(step.name));
      if (entry) entry.all += ' ' + normalize([pack.id, ...Object.values(pack.title), ...Object.values(step.why)].join(' '));
    }
    const button = buttons.get(pack.id);
    const names = [pack.title];
    if (button) names.push(Object.fromEntries(Object.entries(messages).map(([lang, labels]) => [lang, labels[button]])));
    for (const titles of names) {
      for (const title of Object.values(titles)) {
        if (title) phrases.set(phraseKey(normalize(title)), { steps, titles, title });
      }
    }
  }

  // Filtering, drawing each row and asking for evidence all reuse the same query.
  let last;
  function results(q) {
    if (last?.q === q) return last;
    const query = normalize(q);
    const terms = query.split(' ').filter(Boolean);
    let phrase = phrases.get(phraseKey(query));
    const expanded = phrase ? null : expand(query);
    if (expanded && !expanded.literal.length && expanded.topics.length === 1) phrase = routes.get(expanded.topics[0]);
    const hits = new Map();
    for (const [skill, { name, nameWords, summary, all, core }] of index) {
      const strict = terms.every(term => all.includes(term));
      const step = phrase ? phrase.steps.indexOf(skill) : -1;
      const related = expanded && expanded.topics.every(term => core.has(term))
        && expanded.literal.every(term => all.includes(term));
      if (!strict && step < 0 && !related) continue;
      let rank;
      if (!query) rank = skill.name === 'binary-change-map' ? 0 : 1;
      else if (name === query) rank = 0;
      else if (step >= 0) rank = 1 + step / phrase.steps.length;
      else if (name.startsWith(query)) rank = 2;
      else if (terms.every(term => name.includes(term))) rank = 3;
      else if (related && expanded.topics.every(term => nameWords.has(term))) rank = 4;
      else if (terms.every(term => summary.includes(term))) rank = 5;
      else rank = related ? 6 : 7;
      hits.set(skill, { rank, strict });
    }
    const ordered = catalog.skills.filter(skill => hits.has(skill)).sort((a, b) => hits.get(a).rank - hits.get(b).rank);
    last = { q, hits, ordered, phrase, subject: expanded?.subject };
    return last;
  }

  function matching({ q = '', category, pack, cli }) {
    const { hits, ordered } = results(q);
    if (!pack && !cli && !category) return ordered.slice();
    const source = pack ? routes.get(pack)?.steps || [] : ordered;
    return source.filter(skill => (!pack || hits.has(skill)) && (!cli || skill.cli) && (!category || skill.category.en === category));
  }

  function reason(skill, q = '', lang = 'en') {
    const { hits, phrase, subject } = results(q);
    const hit = hits.get(skill);
    if (!hit || hit.strict) return '';
    if (phrase) return phrase.titles[lang] || phrase.title;
    const { evidence } = index.get(skill);
    if (!evidence.has(lang)) evidence.set(lang, cardWords(skill.description[lang] || ''));
    return evidence.get(lang).get(subject) || skill.name;
  }

  return { matching, reason };
}
