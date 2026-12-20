// The last page of a campaign. The host owns the result and the totals; there
// is no invented score, rank, comparison to hidden opponents or animated counter.
import { fmt } from './realm-parts.js';
import { civName } from './court.js';
import { engraving } from './engraving.js';
import { seal } from './heraldry.js';
import { sprig } from './sheets.js';

const REASON = {
  victory: {
    conquest: '敌军覆灭，战场归于我方。',
    surrender: '对方递交降表，战事平息。',
    wonder: '奇观落成，帝国之名传遍四方。',
    relic: '圣物据守期满，天命归于我方。',
    sacred_sites: '圣地尽在我手，期满而天下归心。',
    regicide: '敌方君主已殁，其国群龙无首。',
    economic_hegemony: '商路畅通，府库充盈，以经济称霸。',
    diplomatic_hegemony: '诸地归附，列国奉我为盟主。',
  },
  defeat: {
    conquest: '我方最后的据点已经陷落。',
    surrender: '我方递交降表，战事平息。',
    wonder: '敌方奇观落成，大势已去。',
    relic: '敌方据守圣物期满，天命已失。',
    sacred_sites: '敌方据守圣地期满，天命已失。',
    regicide: '我方君主殒命，国本已倾。',
    economic_hegemony: '敌方守住商路与府库，以经济称霸。',
    diplomatic_hegemony: '敌方掌控诸地，已被列国奉为盟主。',
  },
};

const RESOURCES = [['food', '食物'], ['wood', '木材'], ['gold', '黄金'], ['stone', '石材']];
const pad = n => String(n).padStart(2, '0');
function elapsed(ticks, tps) {
  const seconds = Math.floor(ticks / tps);
  const hours = Math.floor(seconds / 3600);
  return (hours ? `${hours}:` : '') + `${pad(Math.floor(seconds / 60) % 60)}:${pad(seconds % 60)}`;
}

export function createChronicle({ put, putHtml, onOrder, tps, onLayout }) {
  const $ = id => document.getElementById(id);
  const panel = $('match-end'), chip = $('match-end-chip');
  const title = $('match-end-title'), reason = $('match-end-reason'), ledger = $('match-end-ledger');
  const watch = $('match-end-watch'), exit = $('match-end-exit');
  watch.insertAdjacentHTML('afterbegin', engraving('controls', 'vision'));
  watch.insertAdjacentHTML('beforeend', '<kbd>Esc</kbd>');
  exit.insertAdjacentHTML('afterbegin', engraving('controls', 'lobby'));
  chip.setAttribute('aria-controls', panel.id);
  chip.setAttribute('aria-haspopup', 'dialog');
  panel.setAttribute('aria-describedby', reason.id);
  const front = document.createElement('header');
  front.className = 'chronicle-front';
  title.before(front);
  front.innerHTML = `<div class="chronicle-line">
    <span class="chronicle-seal"></span>
    <span class="chronicle-scribe"></span>
    <span class="chronicle-place"></span>
    <time title="对局时长"></time>
  </div>`;
  const headline = document.createElement('div');
  headline.className = 'chronicle-headline';
  headline.append(title);
  headline.insertAdjacentHTML('beforeend', sprig);
  front.append(headline, reason);
  const stats = document.createElement('div');
  stats.className = 'chronicle-stats';
  ledger.before(stats);
  stats.append(ledger);
  ledger.insertAdjacentHTML('afterend', '<dl class="chronicle-stores" id="chronicle-stores" aria-label="各项采集量"></dl>');
  // The map caption can arrive after the last simulation snapshot.
  const map = $('map-name'), place = front.querySelector('.chronicle-place');
  const caption = () => {
    const name = map.textContent.replace(/\s*#\d+$/, '').trim();
    put(place, name === '战场舆图' ? '' : name);
  };
  new MutationObserver(caption).observe(map, { childList: true });
  caption();
  const crest = front.querySelector('.chronicle-seal');
  const scribe = front.querySelector('.chronicle-scribe'), time = front.querySelector('time');
  const stores = stats.querySelector('.chronicle-stores');
  let lastTotals;
  function writeTotals(summary) {
    const collected = summary?.resourcesCollected;
    const amounts = RESOURCES.map(([key]) => collected?.[key]);
    const key = [...amounts, summary?.unitsTrained, summary?.unitsLost,
      summary?.buildingsBuilt, summary?.buildingsLost].join('/');
    if (lastTotals === key) return;
    lastTotals = key;
    const total = amounts.every(Number.isFinite) ? amounts.reduce((a, b) => a + b, 0) : null;
    const cell = (name, n, icon) => !Number.isFinite(n) ? '' :
      `<div><dt>${icon ? engraving('controls', icon) : ''}${name}</dt><dd>${fmt(n)}</dd></div>`;
    putHtml(ledger, cell('采集总量', total)
      + cell('训练单位', summary?.unitsTrained) + cell('阵亡单位', summary?.unitsLost)
      + cell('建成建筑', summary?.buildingsBuilt) + cell('损失建筑', summary?.buildingsLost));
    putHtml(stores, RESOURCES.map(([id, name], i) => cell(name, amounts[i], id)).join(''));
  }

  let state, dismissedAt = null;
  function render(next) {
    state = next;
    const outcome = state?.outcome;
    if (!outcome) {
      dismissedAt = null;
      if (!panel.hidden) panel.hidden = true;
      if (!chip.hidden) chip.hidden = true;
      return;
    }
    const dismissed = dismissedAt === outcome.tick;
    const opening = panel.hidden && !dismissed;
    const won = outcome.result === 'victory';
    const result = won ? 'victory' : 'defeat';
    const word = won ? '胜利' : '败北';
    if (chip.dataset.result !== result) chip.dataset.result = result;
    put(chip, `${word} · 查看战报`);
    if (chip.hidden !== !dismissed) chip.hidden = !dismissed;
    if (panel.hidden !== dismissed) panel.hidden = dismissed;
    if (dismissed) return;

    if (panel.dataset.result !== result) panel.dataset.result = result;
    putHtml(crest, seal(state.civId, 48));
    put(scribe, civName(state));
    put(time, elapsed(outcome.tick ?? state.tick, tps));
    put(title, word);
    put(reason, REASON[result][outcome.reason] ?? '');
    writeTotals(state.summary);
    if (opening) watch.focus({ preventScroll: true });
  }
  const show = watching => {
    if (!state?.outcome) return;
    dismissedAt = watching ? state.outcome.tick : null;
    render(state);
    if (watching) chip.focus({ preventScroll: true });
    onLayout();
  };
  watch.addEventListener('click', () => show(true));
  chip.addEventListener('click', () => show(false));
  panel.addEventListener('keydown', e => {
    if (e.key === 'Tab' || e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
      e.preventDefault();
      (e.target === watch ? exit : watch).focus();
    }
    if (e.repeat && e.key === 'Enter') e.preventDefault();
  });
  chip.addEventListener('keydown', e => { if (e.repeat && e.key === 'Enter') e.preventDefault(); });
  panel.addEventListener('click', onOrder);
  return { render };
}
