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

// The image cut into each binding: a roofline, then a few windows.
// Coordinates are local to a 90 × 92 plate. No player text is parsed as SVG.
const TOWNS = {
  aegis_kingdom: [
    'M4 92V62H13V49H9L20 33 30 49H27V59H35V34H31L44 10 57 34H53V53H62V46H59L68 31 78 46H75V70H83V92Z',
    'M19 54v4m3-4v4M41 40v6m6-6v6m-6 7v4m6-4v4M66 51v4m4-4v4M15 67v4m8-4v4m33-7v4m7-4v4M44 11V0l13 3-13 2',
  ],
  xuanyao_dynasty: [
    'M4 92V79H10V68Q5 67 2 60Q9 64 19 54H30V49Q16 49 11 42Q26 46 37 31H33Q25 31 21 25Q32 28 45 10Q56 27 69 24Q65 31 57 31H54Q65 45 80 42Q75 49 60 49V54H69Q79 64 86 60Q83 67 77 68V80H84V92Z',
    'M45 12V3M40 33v4m5-4v4m5-4v4M34 51v5m5-5v5m6-5v5m6-5v5m5-5v5M18 71v5m6-5v5m15-5v6m12-6v6m15-6v5m5-5v5',
  ],
  steppe_khanate: [
    'M0 92V70L16 61V57H24V61L29 62V53L46 41V36H57V41L74 53V69L84 74V92ZM34 49V12H36V50ZM36 13Q48 10 65 22L57 21L60 25Q50 20 36 23Z',
    'M13 75v5m4-5v6m4-6v4M35 56H69M33 60H70M44 74V65H53V76M57 65v4m5-4v4',
  ],
  frostwolf_jarldom: [
    'M0 92V73L6 70 24 44 21 36 27 41 31 36 30 45 35 50 45 24 42 12 49 19 57 12 54 24 70 56 76 49 77 57 84 61V92Z',
    'M12 68L27 49 40 67M37 53L49 29 62 54M26 60v4m-6 7v5m12-5v5M45 51v4m4-4v4m4-4v4m-13 7v4m7-4v4m7-4v4m7-4v4',
  ],
  crescent_sultanate: [
    'M5 92V48H8V32L5 29H8V21L12 12 16 21V29H19L16 32V59H23Q18 45 42 33Q65 44 61 59H66V39L63 35H66V26L70 17 74 26V35H77L74 39V69H84V92Z',
    'M12 34v6M70 41v7M42 35V25M24 56H59M32 69V64Q34 59 36 64V69M40 69V64Q42 59 44 64V69M48 69V64Q50 59 52 64V69',
  ],
  solaris_dominion: [
    'M3 92V77H9V68H16V59H22V50H28V41H33V24H30V18H60V24H57V41H62V50H68V59H74V68H81V77H87V92Z',
    'M33 24H57M39 35v-7m6 0v7m6-7v7M32 40H57M42 41L34 78M48 41L56 78M22 54H39M51 54H67M13 72H36M54 72H78',
  ],
  aurelian_empire: [
    'M5 92V57Q5 49 14 47V43H21V48Q30 50 30 58V39H26Q26 20 45 18Q64 20 64 39H60V59H63Q63 50 71 49V45H75V49Q83 50 83 59V92Z',
    'M45 19V9M40 13H50M27 39H63M34 44v7m5-7v7m6-7v7m6-7v7m5-7v7M14 60v5m5-5v5M69 63v5m5-5v5M40 74V64Q45 54 50 64V74',
  ],
  ironforge_guild: [
    'M3 92V59L10 53V27H8V22H20V27H18V47L25 42 39 52 46 48V15H44V10H57V15H55V41L68 50V36H66V32H76V36H74V61L85 70V92Z',
    'M11 32H18M46 20H55M46 24H55M12 61v5m5-5v5m6-5v5m7-5v5M45 55v9m5-9v9m5-9v9m5-9v9M70 62v6',
  ],
};
function town(id) {
  if (!Object.hasOwn(TOWNS, id)) return '';
  const [roofs, lights] = TOWNS[id];
  const cut = `<path fill="var(--view-fore)" d="${roofs}"/><path fill="none" stroke="currentColor" opacity=".87" d="${lights}"/>`;
  return `<circle cx="450" cy="104" r="52" fill="currentColor" opacity=".45"/>
    <g transform="translate(401 69) scale(1.11)">${cut}</g>
    <g transform="translate(869 107) scale(-.6 .68)">${cut}</g>`;
}

// A small intaglio on the verso of the ledger. Uneven folds of distant hills
// leave the title clear; windows and the water pick up the same light as the die.
function panorama() {
  const firs = [[6, 172, 1.7], [18, 170, 1.1], [47, 169, .65], [56, 170, .84], [67, 172, 1.4],
    [82, 173, .7], [99, 177, .64], [172, 184, .6], [184, 185, .88], [188, 185, .5],
    [722, 184, .54], [736, 185, .95], [744, 184, .53], [764, 183, .82], [778, 182, 1.6],
    [787, 183, .64], [804, 175, 1.2], [811, 177, 1.7], [843, 175, .8], [871, 168, 1.9], [885, 167, 1.4]];
  return `<svg class="chronicle-land" aria-hidden="true" viewBox="0 0 900 230" preserveAspectRatio="xMidYMid slice">
    <g fill="none" stroke="currentColor">
      <path opacity=".21" d="M269 212a181 181 0 0 1 362 0M263 212a187 187 0 0 1 374 0"/>
      <path opacity=".46" stroke-dasharray="1 7" d="M257 212a193 193 0 0 1 386 0"/>
      <path opacity=".28" d="M18 74h77m12 0h43M67 68h131m20 0h11M11 84h51M748 62h111m-47-6h38m-173 42h82m18 0h24m-111 5h29"/>
    </g>
    <path fill="currentColor" opacity=".16" d="M0 89l53 24 39-21 33 24 39-9 52 24 22-5 69 30 35 12h205l74-20 50-29 15 7 70-44 19 8 48-33 77 29v108H0Z"/>
    <path fill="currentColor" opacity=".19" d="M755 82l-12 18-19 7 10 1-37 12ZM822 57l-19 28-27 12 14-15Z M92 92l-27 26-9-4Z"/>
    <path fill="var(--view-mid)" d="M0 78l52 39 36 8 44 26 20-21 36 8 18-9 54 28 60 14h263l46-17 32-13 14 1 43-18 24 9 49-24 22-4 12-9 21 3 54-32v124H0Z"/>
    <path fill="var(--view-fore)" opacity=".69" d="M0 116l72 21 17 14 94 9 50 18 95 7H0ZM900 99l-66 26-21 11-48 13-76 21-95 14h306Z"/>
    <path fill="var(--view-fore)" d="M0 157l61 7 49 7 63 7 40 8 42 4 31 9H0Z
      M900 139l-38 14-39 9-28 9-28 6-56 6-19 5-65 13h273Z"/>
    <g class="chronicle-town"></g>
    <g fill="var(--view-fore)">${firs.map(([x, y, s]) =>
      `<path transform="translate(${x} ${y}) scale(${s})" d="M0-34l4 13-2-1 4 10-3-2 5 10-7-2v9h-2v-9l-6 2 4-10-3 2 4-10-2 1Z"/>`).join('')}</g>
    <path stroke="currentColor" opacity=".4" d="M130 200h115m-100 4h85m-51 4h46m-13-7h37M650 197h46m-36 7h86m-45 6h17m-63-16h21m65 13h108"/>
    <path fill="none" stroke="currentColor" opacity=".75" d="M172 92q4 0 6 3 2-4 8-5m2-7q3 0 5 3 0-2 5-3m-1 14q3-1 5 2 1-3 5-3M723 69q3-1 5 1 2-4 6-3"/>
  </svg>`;
}

// Ground arrives separately from the HUD state (chart.rs). A generated map
// carries “<display name> #<seed>”. Only known artwork may become an image URL,
// never an arbitrary map name from a save. Open sheets share the browser cache.
const PLATES = new Map([
  ['黑林隘道', 'blackwood_pass'], ['双河渡口', 'twin_river_crossings'],
  ['金盆高地', 'golden_basin_highlands'], ['草海', 'grass_sea'],
]);

export function mountLandscape(host, caption) {
  const map = document.getElementById('map-name');
  const panel = host.closest('[role="dialog"]');
  const picture = new Image();
  picture.className = 'atlas-landscape';
  picture.alt = '';
  picture.draggable = false;
  picture.onload = () => host.classList.add('painted');
  picture.onerror = clear;
  host.prepend(picture);

  function clear() {
    host.classList.remove('painted');
    delete host.dataset.plate;
    picture.removeAttribute('src');
  }

  // The host can send the map after its last state push (including a frozen
  // outcome). Revisit the plate when the label arrives or the sheet opens.
  const watch = new MutationObserver(() => {
    if (panel.hidden) return;
    const name = map.textContent.replace(/\s*#\d+$/, '').trim();
    const id = PLATES.get(name);
    if (caption) caption.textContent = id ? name : '';
    if (host.dataset.plate === id) return;
    clear();
    if (id) {
      host.dataset.plate = id;
      picture.src = `./lobby/paintings/${id}.webp`;
    }
  });
  watch.observe(map, { childList: true });
  watch.observe(panel, { attributes: true, attributeFilter: ['hidden'] });
}

export function createChronicle({ hudIcon, esc, put, putHtml, onOrder, tps, onLayout }) {
  const $ = id => document.getElementById(id);
  const panel = $('match-end'), chip = $('match-end-chip');
  const title = $('match-end-title'), reason = $('match-end-reason'), ledger = $('match-end-ledger');
  panel.setAttribute('aria-describedby', reason.id);
  const front = document.createElement('header');
  front.className = 'chronicle-front';
  title.before(front);
  front.innerHTML = panorama() + `<div class="chronicle-signature">
    <span class="chronicle-seal"></span><span class="chronicle-scribe"></span></div>`;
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
  mountLandscape(front, actions.querySelector('.chronicle-place'));
  const die = front.querySelector('.chronicle-seal'), scribe = panel.querySelector('.chronicle-scribe');
  const time = actions.querySelector('time'), stores = stats.querySelector('.chronicle-stores');
  const glyphs = RESOURCES.map(([key, name]) =>
    `<span title="${esc(name)}">${hudIcon(key)}<span>${esc(name)}</span></span>`);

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
    putHtml(stores, glyphs.map((glyph, i) => cell(glyph, amounts[i])).join(''));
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
      die.innerHTML = seal(id, 52);
      front.querySelector('.chronicle-town').innerHTML = town(id);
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
