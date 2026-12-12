// The last page of a campaign. The host owns the result and the totals; there
// is no invented score, rank, comparison to hidden opponents or animated counter.
import { seal } from './heraldry.js';
import { civName } from './court.js';

const REASON = {
  victory: {
    conquest: '敌军尽数覆灭，战场归于我方。',
    surrender: '对手递交降表，战事至此终结。',
    wonder: '奇观落成，帝国之名传遍四方。',
    relic: '圣物据守期满，天命归于我方。',
    sacred_sites: '圣地尽在我手，期满而天下归心。',
    regicide: '敌方君主已殁，其国群龙无首。',
    economic_hegemony: '商路与府库守满期限，列国俯首于我方的财力。',
    diplomatic_hegemony: '诸地尽归我方号令，期满而列国奉为盟主。',
  },
  defeat: {
    conquest: '我方最后的据点已经陷落。',
    surrender: '我方递交降表，战事至此终结。',
    wonder: '敌方奇观落成，大势已去。',
    relic: '敌方据守圣物期满，天命已失。',
    sacred_sites: '敌方据守圣地期满，天命已失。',
    regicide: '我方君主殒命，国本已倾。',
    economic_hegemony: '敌方商路与府库守满期限，以财力称霸天下。',
    diplomatic_hegemony: '敌方号令诸地期满，已被列国奉为盟主。',
  },
};

const RESOURCES = [['food', '食物'], ['wood', '木材'], ['gold', '黄金'], ['stone', '石材']];
const figures = new Intl.NumberFormat('zh-CN');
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
  panel.setAttribute('aria-describedby', reason.id);
  const front = document.createElement('header');
  front.className = 'chronicle-front';
  title.before(front);
  front.innerHTML = '<span class="chronicle-seal"></span><span class="chronicle-scribe"></span>';
  front.append(title, reason);
  const stats = document.createElement('div');
  stats.className = 'chronicle-stats';
  ledger.before(stats);
  stats.append(ledger);
  ledger.insertAdjacentHTML('afterend', '<dl class="chronicle-stores" aria-label="各项采集量"></dl>');
  const actions = panel.querySelector('.match-end-actions');
  actions.insertAdjacentHTML('afterbegin', `<div class="chronicle-line">
    <span class="chronicle-place"></span><span>历时 <time></time></span>
  </div>`);
  // The chart can arrive after the final frozen snapshot, so copy the caption
  // when its text changes. The host appends the seed to generated map names.
  const map = $('map-name'), place = actions.querySelector('.chronicle-place');
  const caption = () => put(place, map.textContent.replace(/\s*#\d+$/, '').trim());
  new MutationObserver(caption).observe(map, { childList: true });
  caption();
  const die = front.querySelector('.chronicle-seal'), scribe = panel.querySelector('.chronicle-scribe');
  const time = actions.querySelector('time'), stores = stats.querySelector('.chronicle-stores');
  let lastTotals;
  function writeTotals(summary) {
    const collected = summary?.resourcesCollected;
    const amounts = RESOURCES.map(([key]) => collected?.[key]);
    const key = [...amounts, summary?.unitsTrained, summary?.unitsLost,
      summary?.buildingsBuilt, summary?.buildingsLost].join('/');
    if (lastTotals === key) return;
    lastTotals = key;
    const total = amounts.every(Number.isFinite) ? amounts.reduce((a, b) => a + b, 0) : null;
    const cell = (name, n) => !Number.isFinite(n) ? '' :
      `<div><dt>${name}</dt><dd>${figures.format(n)}</dd></div>`;
    stats.classList.toggle('with-harvest', total !== null);
    putHtml(ledger, cell('采集总量', total)
      + cell('训练单位', summary?.unitsTrained) + cell('阵亡单位', summary?.unitsLost)
      + cell('建成建筑', summary?.buildingsBuilt) + cell('失守建筑', summary?.buildingsLost));
    putHtml(stores, RESOURCES.map(([, name], i) => cell(name, amounts[i])).join(''));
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
    const won = outcome.result === 'victory';
    const result = won ? 'victory' : 'defeat';
    const word = won ? '胜利' : '败北';
    if (chip.dataset.result !== result) chip.dataset.result = result;
    put(chip, `已${word}，查看战报`);
    if (chip.hidden !== !dismissed) chip.hidden = !dismissed;
    if (panel.hidden !== dismissed) panel.hidden = dismissed;
    if (dismissed) return;

    if (panel.dataset.result !== result) panel.dataset.result = result;
    const id = state.civId ?? 'random';
    if (die.dataset.civ !== id) {
      die.innerHTML = seal(id, 72);
      die.dataset.civ = id;
    }
    const name = civName(state);
    put(scribe, name ? `${name} · 战史` : '本局战史');
    put(time, elapsed(outcome.tick ?? state.tick, tps));
    put(title, word);
    put(reason, REASON[result][outcome.reason] ?? '');
    writeTotals(state.summary);
  }
  const show = watch => {
    dismissedAt = watch ? state.outcome.tick : null;
    render(state);
    onLayout();
  };
  $('match-end-watch').addEventListener('click', () => show(true));
  chip.addEventListener('click', () => show(false));
  panel.addEventListener('click', onOrder);
  return { render };
}
