// Explicit local test mode only. Passive physical hit testing; probes cannot
// create clicks, change the model, see hidden troops, or read user text fields.
const marks = [
  'guided', 'challenges', 'close-chapters', 'start', 'guide-focus', 'guide-path', 'guide-victory',
  'guide-switch', 'guide-skip', 'guide-why', 'guide-direction', 'guide-more', 'guide-earned',
  'hegemony-chip', 'hegemony-ledger', 'btn-hotkey-help', 'btn-settings', 'btn-menu',
  'match-end', 'match-end-title', 'match-end-reason', 'tech-index', 'map-register', 'field-guide',
  'guide-title', 'sortie', 'sortie-body', 'sortie-status', 'peace-draft', 'pact-advice',
  'capture-strips', 'victory-countdown', 'orders-dock', 'hotkey-help', 'game-menu',
  'btn-game-menu', 'help-book', 'help-lexicon', 'key-note',
  'civ-crest-btn', 'realm-chip', 'realms-chip', 'realms-sheet', 'btn-center-tc', 'age-line',
  'book-query', 'book-facilities', 'deputy-chip', 'deputy-sheet', 'realm-sheet', 'age-ledger',
];
let timer;

function visible(el) {
  if (!el?.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }) ||
      el.closest('[inert]')) return;
  const r = el.getBoundingClientRect();
  if (r.width < 1 || r.height < 1 || r.bottom <= 0 || r.right <= 0 || r.top >= innerHeight || r.left >= innerWidth) return;
  const x = r.x + r.width / 2, y = r.y + r.height / 2;
  const covered = !el.contains(document.elementFromPoint(x,y));
  return [Math.round(x * devicePixelRatio), Math.round(y * devicePixelRatio),
    !(covered || el.disabled || el.getAttribute('aria-disabled') === 'true')];
}

// Read the actual rendered counters, not a second submission feed. Do not
// inspect the member list, messages, room code, endpoints or markers' senders.
function networkReadout(add) {
  const chip = document.getElementById('network-chip');
  if (!visible(chip)) return null;
  add('net/chip', chip);
  const sheet = document.getElementById('network-sheet');
  const find = selector => sheet.querySelector(selector);
  for (const [key, selector] of Object.entries({
    mute: '.net-mute', close: '[data-close]', detail: '.net-delivery summary',
    locate: '[data-marker]', revoke: '.net-revoke', keep: '[data-keep]', end: '[data-end]',
  })) add('net/' + key, find(selector));
  for (const key of ['wood','convoy','flag','economy','ack']) {
    add('net/' + key, find('[data-signal="' + key + '"]'));
  }
  const meter = chip.querySelector('span')?.textContent ?? '';
  const status = chip.getAttribute('aria-label') ?? '';
  const receipt = find('.net-delivery:not([hidden]) span')?.textContent ?? '';
  const latest = find('.net-delivery:not([hidden]) details:not([hidden]) summary')?.textContent ?? '';
  const [ackMs, hudMs] = [...latest.matchAll(/(\d+) ms/g)].map(m => Number(m[1]));
  const samples = key => {
    const row = find('.net-delivery:not([hidden]) [data-metric="' + key + '"]');
    if (!row) return null;
    const values = [...row.querySelectorAll('td')].map(cell => cell.textContent.replace(/ ms$/, ''));
    return values.length === 4 && values.every(n => /^\d+$/.test(n)) ? values.map(Number) : null;
  };
  return {
    reconnecting: meter === '重连' || meter.endsWith('%'), offline: meter === '离线',
    closure: meter !== '离线' ? null : status.includes('开房者已离开') ? 'owner'
      : status.includes('无法重新连接中继') ? 'abrupt' : 'other',
    rttMs: /^\d+ ms$/.test(meter) ? parseInt(meter, 10) : null,
    rttTail: samples('rttTail'), turnTail: samples('turnTail'),
    pending: meter.startsWith('待确认'), muted: find('.net-mute')?.getAttribute('aria-pressed') === 'true',
    synced: Number(receipt.match(/已同步 (\d+)/)?.[1] || 0), ackMs, hudMs,
    signals: [...sheet.querySelectorAll('.net-markers li > span')]
      .map(el => ['来守旗','请护车','先留木材','我管经营','收到'].indexOf(el.textContent)),
  };
}

function collect(time) {
  const at = {};
  const add = (name, el) => {
    const point = visible(el);
    if (point && (!at[name] || point[2])) at[name] = point;
  };
  for (const id of marks) add(id, document.getElementById(id));
  add('match-end', document.querySelector('#match-end-title')?.closest('[role=dialog]'));
  add('terms', document.querySelector('summary.terms-seal'));
  add('accept', document.querySelector('[data-answer="true"]'));
  add('reject', document.querySelector('[data-answer="false"]'));
  add('book/sites', document.querySelector('#tech-index [data-book-site]'));
  add('book/close', document.querySelector('#tech-index [data-book-close]'));
  add('ledger/explain', document.querySelector('#hegemony-ledger [data-disclose]'));
  add('ledger/close', document.querySelector('#hegemony-ledger [data-close]'));
  // Fixed launch controls only. No lobby input contents or player identifiers.
  if (document.getElementById('table')) {
    for (const name of ['solo','explore','lan','public','competitive','reroll','inspect-civ']) {
      add('lobby/' + name, document.getElementById(name));
    }
    for (const [name, selector] of Object.entries({
      duel: '.sizes [data-seats="2"]', teams: '.sizes [data-seats="4"]',
      nation: '[data-pick="0"]', aegis: '[data-civ="aegis_kingdom"]',
      harder: '[data-for="1"][data-tune="1"]', style: '[data-persona="1"] [data-style="aggressor"]',
      lastSeat: '[data-pick="5"]', lastStyle: '[data-persona="5"] [data-style="merchant"]',
      steppe: '[data-civ="steppe_khanate"]', random: '[data-civ=""]',
      tour: '#lesson-route [data-preview="1"]', bookBack: '.folio-back',
    })) add('lobby/' + name, document.querySelector(selector));
  }
  add('lobby/grass', document.querySelector('.atlas [data-map="grass_sea"]'));
  add('lobby/six', document.querySelector('.sizes [data-seats="6"]'));
  add('embassy/sixth', document.querySelector('#realms-sheet [data-visit="5"]'));
  for (const verb of ['peace', 'ally', 'neutral', 'declare']) {
    add('embassy/' + verb, document.querySelector(`#realms-sheet [data-verb="${verb}"]`));
  }
  add('embassy/confirm', document.querySelector('#realms-sheet [data-key="accept"]'));
  add('embassy/cancel', document.querySelector('#realms-sheet [data-withdraw]'));
  add('embassy/close', document.querySelector('#realms-sheet [data-close]'));
  // Observe the first usable navigation target, never a city/tech name,
  // search query, or the inert hover-preview copy of the book.
  for (const name of ['stances', 'formations']) {
    add('tactics/' + name, document.querySelector(`.order-pick[aria-controls="${name}"]`));
  }
  add('lobby/rivers', document.querySelector('.atlas [data-map="six_rivers"]'));
  add('quarters/open', document.querySelector('.city-quarters summary'));
  for (const page of ['sites', 'scars', 'history']) {
    add('quarters/' + page, document.querySelector(`.city-quarters[open] [data-page="${page}"]`));
  }
  add('quarters/site', document.querySelector('.city-quarters[open] .quarter-rows button'));
  add('city/list', document.querySelector('.city-register:not(.city-quarters) summary'));
  add('city/last-site', document.querySelector('.city-register[open] section > button[data-street]:last-child'));
  add('book/study', document.querySelector('button[data-duty=study]'));
  for (const [name, query] of [
    ['city/site', '.city-register[open] [data-street]'],
    ['book/point', '#tech-index article:not([inert]) [data-study-site]'],
    ['book/next', '#tech-index article:not([inert]) .book-next [data-leaf]'],
  ]) {
    for (const el of document.querySelectorAll(query)) {
      add(name, el);
      if (at[name]?.[2]) break;
    }
  }
  // Fixed actions only. Neither a slot id nor a player's save name is a probe label.
  add('archive/new', document.querySelector('#archive .archive-save [type="submit"]'));
  add('archive/close', document.querySelector('#archive .archive-close'));
  for (const kind of ['manual', 'quick']) {
    add('archive/' + kind, document.querySelector('#archive [data-kind="' + kind + '"] [data-ask="load"]'));
  }
  add('archive/return', document.querySelector('#archive [data-kind="return"] [data-ask="undo"]'));
  add('archive/practice', document.querySelector('#archive [data-kind="quick"] [data-ask="practice"]'));
  for (const verb of ['load', 'undo', 'practice', 'cancel']) {
    add('archive/confirm-' + verb, document.querySelector('#archive [data-do="' + verb + '"]'));
  }
  add('film/open', document.getElementById('match-end-review'));
  add('plan/sentinel', document.querySelector('[data-persona="1"] [data-style="sentinel"]'));
  add('film/view', document.querySelector('#archive .film-scrub [data-clip="view"]'));
  for (const verb of ['view', 'practice']) {
    add('film/first-' + verb, document.querySelector('#archive [data-event="0"] [data-clip="' + verb + '"]'));
  }
  for (const verb of ['play', 'branch', 'undo']) {
    add('film/' + verb, document.querySelector('.film-transport [data-film="' + verb + '"]'));
  }
  for (const e of document.querySelectorAll('#game-menu button, #game-menu input[data-level]')) {
    const { menu, pick, choice, toggle, level, key, spare, mute, preview, reset } = e.dataset;
    const label = menu ? 'menu/' + menu : pick ? pick + '/' + choice : toggle ? 'toggle/' + toggle
      : level ? 'level/' + level : key ? 'key/' + key : spare ? 'spare/' + spare : mute ? 'mute/' + mute
      : preview ? 'preview/' + preview : reset != null ? 'reset' : null;
    if (label) add(label, e);
  }
  for (const el of document.querySelectorAll(
    '#chapter-list button, #sortie [data-site], #trial-hold, #vil-build-tabs [data-build-page], [data-id], #guide-age, ' +
    '#match-end button, #tech-index button[id], #map-register button[id]'
  )) {
    if (el.closest('#network, #saves, #archive')) continue;
    const name = el.closest('#chapter-list') ? 'chapter/' + [...el.parentElement.children].indexOf(el)
      : el.dataset.site ? 'site/' + el.dataset.site : el.dataset.buildPage ? 'page/' + el.dataset.buildPage
      : el.dataset.id || el.id || el.dataset.act;
    if (name && /^[a-zA-Z0-9_./-]{1,64}$/.test(name)) add(name, el);
  }
  // Only labels authored by the game; never the lobby seed, player names,
  // invitation, file paths, chat, clipboard text, or a complete page snapshot.
  const text = id => at[id] ? document.getElementById(id).innerText.slice(0, 100) : '';
  const card = document.getElementById('support-preview')?.value;
  const ruler = at['level/hudScale'] && document.getElementById('level-hudScale');
  const pause = document.querySelector('#speed-group [data-speed="0"]');
  const receipt = document.querySelector('#toast-banner:not(.hidden)')?.textContent ?? '';
  // A named chapter need not publish a seed. Never guess from a prior map.
  const seed = Number(document.getElementById('map-name')?.textContent.match(/\s+#(\d+)$/)?.[1]);
  return { type:'probe', kind:'fieldUi', at, net: networkReadout(add),
    loadFeedback: receipt.startsWith('已读档') ? 'read' : receipt.startsWith('已返回切换前') ? 'return'
      : receipt.startsWith('旧档按当前规则') ? 'migrate' : undefined,
    viewport: [Math.round(innerWidth * devicePixelRatio), Math.round(innerHeight * devicePixelRatio), devicePixelRatio],
    ruler: ruler ? [ruler.valueAsNumber, Math.round(ruler.getBoundingClientRect().width * devicePixelRatio)] : null,
    clock: document.getElementById('match-clock')?.innerText,
    tick: time?.tick ?? null, tps: time?.tps ?? null,
    clockSeconds: time ? Math.floor(time.tick / time.tps) : null,
    seed: Number.isSafeInteger(seed) ? seed : null,
    paused: pause?.classList.contains('active'),
    pauseControl: pause && !pause.hasAttribute('aria-pressed') && pause.querySelector('svg') ? ({
      '暂停对局': 'pause', '已暂停，继续对局': 'resume',
      '暂停所有玩家的对局': 'pause-all', '已暂停，继续所有玩家的对局': 'resume-all',
      '对局进行中，由房主控制': 'guest', '全局已暂停，等待房主继续': 'waiting',
      '已断开，不能控制对局': 'offline', '暂停回看': 'film', '已暂停，继续回看': 'replay',
    })[pause.getAttribute('aria-label')] : undefined,
    step: at['field-guide'] ? document.getElementById('guide-caption')?.textContent : '',
    earned: at['guide-earned'] ? document.getElementById('guide-earned').textContent.slice(0,32) : '',
    reason: text('guide-why'), direction: text('guide-direction'),
    title: text('guide-title'), goal: text('sortie'), result: text('match-end-title'),
    chronicle: at['match-end-title'] ? {
      rows: [...document.querySelectorAll('.war-journal li :is(b,button)')].slice(0,3).map(el => el.innerText.slice(0,54)),
      reason: text('match-end-reason'),
      scores: [...document.querySelectorAll('.chapter-scores div')].map(d=>d.innerText.slice(0,48)),
      totals: [...document.querySelectorAll('#match-end-ledger dt')].map(d =>
        [d.innerText.slice(0,16), d.nextElementSibling?.innerText.slice(0,20)]),
    } : null,
    keyNote: text('key-note'), key: document.querySelector('#game-menu [data-key="pause"] kbd')?.innerText,
    pages: { pause: at['game-menu'] ? document.getElementById('game-menu').dataset.page : '',
      rules: !!document.querySelector('#hegemony-ledger:not([hidden]) [data-disclose][aria-expanded=true]'),
      focus: document.activeElement?.dataset.menu || document.activeElement?.id || '' },
    treaty: at.terms ? [...document.querySelectorAll('details[open] .terms-letter [data-stake]')]
      .filter(el => visible(el)).map(el => [el.dataset.stake, el.innerText.slice(0,96)]) : [],
    support: card ? {
      market: /market_street #813\b/.test(card), tick: /tick \d+/.test(card),
      rules: /desktop-\d+\.r\d+/.test(card), private: !/:\/\/|[\\@]|\b\d{1,3}(?:\.\d{1,3}){3}\b/.test(card),
    } : null,
    exposed: !document.getElementById('first-frame'),
  };
}

export function observeControls(send, readTime = () => null) {
  clearInterval(timer);
  timer = setInterval(() => send(collect(readTime())), 180);
}
