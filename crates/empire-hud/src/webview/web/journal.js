import { timeAt } from './race-reading.js';
import { engraving } from './engraving.js';

// Use the same marks as the command line. A possible response belongs in
// the hover/focus line, never as part of the historical record.
const MARKS = {
  chapter: ['split'],
  escortPaused: ['lowerFlag', '先查空旗位，再看商车是否还在跑。'],
  escortResumed: ['guard', '守军原地坚守，追击交给另一队。'],
  home: ['home', '给出城部队留条宽路。'],
  age: ['ageUp', '查看这一时代能训练的兵种。'],
  attack: ['swords', '撤走居民，调预备队补防。'],
  loss: ['rebuild', '先保住通路，再考虑重建。'],
  cart: ['trade', '先查两端市场和沿途守军。'],
  defended: ['shield', '先补防，再决定要不要追击。'],
  gained: ['realms', '留兵守旗，别让追击掏空后方。'],
  lost: ['lowerFlag', '来不及增援时，可去夺对方的外旗。'],
  deed: ['scroll', '交割后核对旗权，调整驻军。'],
  lead: ['realms', '给孤立的旗位留援兵。'],
  receded: ['lowerFlag', '收回失地或夺一面无主旗。'],
  enemyLead: ['realms', '夺旗追平，阻止对方继续累计。'],
  trade: ['carry', '给大额开支留出库存。'],
  interrupted: ['trade', '核对库存、商车与沿途驻军。'],
  enemyTrade: ['carry', '沿已知商路侦察，截车或夺旗。'],
  accord: ['scroll', '核对停战时限与土地归属。'],
};
const RANK = { interrupted: 8, lost: 8, enemyLead: 7, enemyTrade: 7, receded: 6, loss: 5, cart: 5, defended: 5, gained: 4,
  lead: 4, trade: 4, accord: 4, deed: 4, attack: 3, age: 2, home: 1,
  chapter: 6, escortPaused: 8, escortResumed: 8 };
const LOSSES = new Set(['escortPaused', 'lost', 'interrupted', 'loss', 'cart', 'receded']);

function ranked(entries, outcome) {
  const route = outcome.reason === 'economic_hegemony' ? ['cart', 'trade', 'enemyTrade', 'interrupted']
    : outcome.reason === 'diplomatic_hegemony' ? ['lead', 'lost', 'receded', 'gained', 'defended', 'enemyLead', 'deed']
    : ['challenge', 'challenge_timeout'].includes(outcome.reason) ? ['chapter', 'escortPaused', 'escortResumed']
    : ['attack', 'loss', 'defended', 'accord'];
  // Pair the last flag loss with its recovery, rather than implying the
  // player never fought back when the opponent won elsewhere on the map.
  const lost = outcome.reason === 'diplomatic_hegemony' && entries.findLast(e =>
    e.kind === 'lost' && e.tick <= outcome.tick && e.at?.length === 2);
  const recovery = lost && entries.find(e => e.kind === 'gained' && e.tick > lost.tick
    && e.at?.[0] === lost.at[0] && e.at[1] === lost.at[1]);
  // In a territorial win, prefer the capture which actually restarted
  // our final lead over a later exchange that left the clock unchanged.
  const victory = outcome.reason === 'diplomatic_hegemony' && outcome.result === 'victory';
  const lead = victory && entries.findLast(e => e.kind === 'lead' && e.tick <= outcome.tick);
  const turningPoint = lead && (entries.find(e => e.tick === lead.tick && e.kind === 'gained') ?? lead);
  const score = e => (RANK[e.kind] ?? 0) + (route.includes(e.kind) ? 4 : 0)
    + (e === turningPoint ? 6 : e === recovery ? 3 : 0);
  return entries.filter(e => e.tick <= outcome.tick && Object.hasOwn(RANK, e.kind))
    .sort((a,b) => score(b) - score(a) || b.tick - a.tick);
}

function sample(rows) {
  const selected = [];
  for (const distinct of [true, false]) for (const e of rows) {
    if (selected.length === 3 || selected.includes(e)) continue;
    if (distinct && selected.some(other => other.kind === e.kind || other.tick === e.tick)) continue;
    selected.push(e);
  }
  return selected.sort((a,b) => a.tick - b.tick);
}

export function highlights(entries, outcome) {
  return sample(ranked(entries, outcome));
}

export function journalPanel(panel, { send, watch, onLayout }) {
  let state, key, all = false;
  const section = document.createElement('section');
  section.className = 'war-journal';
  section.hidden = true;
  section.innerHTML = `<header><h2>战局转折</h2><button type="button" aria-controls="chronicle-events" aria-expanded="false"></button></header>
    <ol id="chronicle-events"></ol><p aria-hidden="true"></p>`;
  panel.querySelector('.match-end-band').append(section);
  const list = section.querySelector('ol'), toggle = section.querySelector('button'), hint = section.querySelector('p');
  function entry(e, main) {
    const item = document.createElement('li');
    if (main) item.dataset.prime = '';
    if (LOSSES.has(e.kind)) item.dataset.loss = '';
    const time = document.createElement('time');
    time.textContent = timeAt(e.tick, state);
    item.append(time);
    const [icon, suggestion] = Object.hasOwn(MARKS, e.kind) ? MARKS[e.kind] : ['scroll'];
    const advice = e.kind === 'chapter' ? state.trial?.instruction : suggestion;
    item.insertAdjacentHTML('beforeend', engraving('controls', icon));
    const location = Array.isArray(e.at) && e.at.length === 2 && e.at.every(Number.isFinite);
    const title = document.createElement(location ? 'button' : 'b');
    title.textContent = e.title;
    if (location) {
      title.type = 'button';
      title.insertAdjacentHTML('beforeend', engraving('controls', 'signalPin'));
      title.setAttribute('aria-label', e.title + '，定位事发地点');
      title.addEventListener('click', () => {
        watch();
        send({ type: 'jump', x: e.at[0] / 1000, y: e.at[1] / 1000 });
      });
    }
    if (advice) {
      if (!location) title.tabIndex = 0;
      title.setAttribute('aria-description', advice);
    }
    item.append(title);
    return item;
  }

  function hintAtCursor() {
    const target = list.querySelector(':focus-visible') ?? list.querySelector('li:hover :is(b,button)');
    hint.textContent = target?.getAttribute('aria-description') ?? '';
  }
  for (const event of ['pointerover', 'pointerleave', 'focusin', 'focusout']) list.addEventListener(event, hintAtCursor);
  function draw() {
    // A defeated seat can keep watching. Its result must not grow a new
    // turning point or reveal later events when opening the complete list.
    const entries = (state.journal ?? []).filter(e => e.tick <= state.outcome.tick);
    const rows = ranked(entries, state.outcome), points = sample(rows);
    section.hidden = entries.length === 0;
    if (section.hidden) return;
    if (entries.length <= points.length) all = false;
    toggle.hidden = entries.length <= points.length || !points.length;
    toggle.textContent = all ? '只看转折' : `全部 ${entries.length} 条`;
    toggle.setAttribute('aria-expanded', String(all));

    const detail = all || !points.length;
    section.querySelector('h2').textContent = detail ? '本局年表' : points.length === 1 ? '战场纪要' : '战局转折';
    section.toggleAttribute('data-full', detail);
    hint.textContent = '';
    list.replaceChildren(...(detail ? entries : points).map(e => entry(e, e === rows[0])));
    list.scrollTop = 0;
    onLayout();
  }
  toggle.addEventListener('click', () => { all = !all; draw(); });
  return next => {
    state = next;
    if (!next.outcome || next.review) {
      key = undefined;
      all = false;
      section.hidden = true;
      return;
    }
    const current = JSON.stringify([next.outcome, next.journal]);
    if (key === current) return;
    key = current;
    draw();
  };
}
