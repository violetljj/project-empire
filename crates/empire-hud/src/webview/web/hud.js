// Desktop battlefield HUD binding (TASK-242). The markup and styles are the browser client's battlefield
// HUD, ported; this script fills them from DesktopHudState, following packages/client/src/app
// (hud-controller.ts, selection-panel.ts, command-card.ts) for structure, classes and wording.
import { observeHitRegions } from './hit-regions.js';
import { createChronicle } from './chronicle.js';
import { engraving } from './engraving.js';
import { effigy } from './portraits.js';
import { street, createEstimate } from './street.js';
import { seal } from './heraldry.js';
import { createCourt, civName, mountDial } from './court.js';
import { createIndex } from './index-book.js';
import { ICONS, SELECTION_ART } from './icon-data.js';
import { createMinimap } from './minimap.js';
import { createCity } from './city.js';
import { createRoster } from './roster.js';
import { createSession } from './session.js';
import { createForecast } from './forecast.js';
import { createHegemony } from './hegemony.js';
import { createDiplomacy } from './diplomacy.js';
import { createMechanics } from './mechanics.js';
import { createRealm } from './realm.js';
import { realmDemos } from './realm-demo.js';

const host = window.chrome?.webview;
// In the game the browser client's art is served as https://ui.empire/; reviewed in a plain browser
// from the repository checkout, the same files are read from /packages/client/public/.
const PREVIEW_ROOT = '/packages/client/public/';
const UI = host ? 'https://ui.empire/assets' : PREVIEW_ROOT + 'assets';
if (!host) {
  const sheet = document.querySelector('link[href="hud.css"]');
  fetch('hud.css').then(r => r.text()).then(css => {
    const style = document.createElement('style');
    // Review stills: the design pane does not advance CSS time, so entrance animations would freeze at
    // their first frame.
    style.textContent = css.replaceAll('https://ui.empire/', PREVIEW_ROOT) + '\n*, *::before, *::after { animation: none !important; }';
    sheet.replaceWith(style);
  });
}
const send = message => host?.postMessage(message);
const $ = id => document.getElementById(id);

// One 16:9 composition in logical pixels. The world and the native hit
// rectangles stay at display resolution. Wider fields just gain space.
let fieldScale;
function fitField() {
  if (!innerWidth || !innerHeight) return;
  fieldScale = Math.min(innerWidth / 1600, innerHeight / 900);
  $('hud').style.zoom = String(fieldScale);
}
fitField();
addEventListener('resize', fitField);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const put = (el, text) => { if (el.textContent !== text) el.textContent = text; };
// Store long generated SVG strings outside the DOM. They are equality keys, not attributes.
const lastMarkup = new WeakMap();
const putHtml = (el, html) => {
  if (lastMarkup.get(el) === html) return false;
  lastMarkup.set(el, html);
  el.innerHTML = html;
  return true;
};

const AGE_ORDER = ['dark', 'feudal', 'castle', 'imperial'];
const AGE_ROMAN = { dark: 'Ⅰ', feudal: 'Ⅱ', castle: 'Ⅲ', imperial: 'Ⅳ' };
const AGE_ZH = { dark: '黑暗时代', feudal: '封建时代', castle: '城堡时代', imperial: '帝王时代' };
const COST_GLYPHS = [['food', '食'], ['wood', '木'], ['gold', '金'], ['stone', '石']];

// ── Icons (generated-ui-art.ts, svg-icons.ts, command-icon-art.ts) ──────────────────────────────────
const ink = (path, cls = 'hud-svg') => `<span class="${cls} ui-ink-image" aria-hidden="true" style="--ui-art-image:url('${UI}${path}')"></span>`;
const has = (set, name) => ICONS[set]?.includes(name);
const generated = (set, name, cls) => engraving(set, name, cls) ?? ink(`/ui/generated/${set}/${name}.png`, cls);
const CONTROL_ALIASES = { statAtk: 'sword', stopTab: 'stop' };
const hudIcon = (key, cls = 'hud-svg') => generated('controls', CONTROL_ALIASES[key] ?? key, cls);
for (const [id, glyph] of [['realm','ministry'], ['deputy','steward'], ['realms','realms'], ['hegemony','councilCrown']]) {
  $(id + '-chip').insertAdjacentHTML('afterbegin', hudIcon(glyph));
}
const CARD = 'hud-svg field-command-icon';

function subjectIcon(kind, id) {
  if (kind === 'building') return engraving('buildings', id, CARD)
    ?? (has('buildings', id) ? ink(`/ui/generated/buildings/${id}.png`, CARD) : generated('buildings', 'house', CARD));
  if (kind === 'unit') {
    // Keep the profile from the train action through the queue to selection.
    const art = effigy(id) ?? engraving('units', id, CARD);
    if (art) return art;
    if (SELECTION_ART[id]) return ink(`/hud/selection/${SELECTION_ART[id]}.png`, CARD);
    return has('units', id) ? generated('units', id, CARD) : ink('/hud/selection/infantry.png', CARD);
  }
  if (kind === 'tech') return has('technology', id) ? generated('technology', id, CARD) : hudIcon('research', CARD);
  if (kind === 'age') return engraving('technology', 'age-' + id, CARD) ?? ink(`/hud/era/${id}.png`, CARD);
  return hudIcon('research', CARD);
}

const portrait = (defId, kind) => subjectIcon(kind === 'building' ? 'building' : 'unit', defId);

// What a command produces, from its id: train/<b>/<unit>, research/<b>/<tech>, build/<def>,
// advance/<b>/<Age>/<branch>[/landmark], target/<order>.
function commandSubject(action) {
  const [verb, , subject, branch] = action.id.split('/');
  if (verb === 'train') return { kind: 'unit', id: subject };
  if (verb === 'research') return { kind: 'tech', id: subject };
  if (verb === 'build') return { kind: 'building', id: action.id.slice(6) };
  if (verb === 'advance') return { kind: 'age', id: subject.toLowerCase(), branch };
  return undefined;
}
const TARGET_ICONS = { rally: 'rally', attack_move: 'attackMove', patrol: 'patrol', bell: 'bell', garrison: 'garrison',
  pack: 'campPack', unpack: 'campUnpack', slaughter_1: 'slaughter', slaughter_5: 'slaughter' };
// Drafting residents (draft/militia, draft/repair, disband/<group>).
const DRAFT_ICONS = { militia: 'sword', repair: 'rebuild' };
// The eight civilisations' own orders (audit 4 P1-11): each its own glyph and a verb printed on the tile,
// since no one has learned these from another game. A refit shows the unit it becomes.
const MECHANIC_ICONS = { hire: 'gold', district: 'home', subvert: 'trade', reinforce: 'formationBox' };
function mechanicCaption(action) {
  const [verb, , side, mode] = action.id.split('/');
  if (verb === 'exchange') return (side === 'buy' ? '买' : '卖') + ({ food: '粮', wood: '木', stone: '石' })[mode];
  if (verb === 'redeem') return mode === 'labor' ? '劳役' : '换物资';
  return { hire: '雇佣', district: '征召', refit: '改装', subvert: '收买', reinforce: '补员' }[verb];
}
function commandIcon(action) {
  const subject = commandSubject(action);
  if (subject) return subjectIcon(subject.kind, subject.id);
  const [verb, order] = action.id.split('/');
  if (verb === 'exchange') return hudIcon(action.id.split('/')[3], CARD);
  if (verb === 'refit') return subjectIcon('unit', action.id.split('/')[3]);
  if (verb === 'redeem') return hudIcon(action.id.endsWith('/labor') ? 'rebuild' : 'carry', CARD);
  if (MECHANIC_ICONS[verb]) return hudIcon(MECHANIC_ICONS[verb], CARD);
  if (verb === 'draft') return hudIcon(DRAFT_ICONS[order] ?? 'regent', CARD);
  if (verb === 'disband') return hudIcon('retreat', CARD);
  return hudIcon(TARGET_ICONS[order] ?? (action.label.includes('警') ? 'bell' : 'move'), CARD);
}

function costHtml(cost, resources) {
  if (!cost) return '';
  const parts = COST_GLYPHS.filter(([k]) => cost[k] > 0).map(([k, glyph]) =>
    `<span class="cost-item${cost[k] > (resources?.[k] ?? 0) ? ' lack' : ''}" data-resource="${k}" aria-label="${cost[k]}${glyph}">${hudIcon(k, 'hud-svg cost-glyph')}${cost[k]}</span>`);
  return parts.length ? `<span class="cmd-cost">${parts.join('')}</span>` : '';
}
const RESOURCE_ZH = { food: '食物', wood: '木材', gold: '黄金', stone: '石材' };
// What is still missing for a price, said once: "还差 75 食物".
function shortfall(cost) {
  const missing = COST_GLYPHS.map(([k]) => [k, (cost?.[k] ?? 0) - (state.resources?.[k] ?? 0)]).filter(([, n]) => n > 0);
  return missing.length ? `<span class="age-short">还差 ${missing.map(([k, n]) => `${n} ${RESOURCE_ZH[k]}`).join('、')}</span>` : '';
}
const affordable = (cost, r) => !cost || COST_GLYPHS.every(([k]) => (cost[k] ?? 0) <= (r?.[k] ?? 0));

// ── State ───────────────────────────────────────────────────────────────────────────────────────────
let state = null;
const nameOf = id => state?.names?.[id] ?? id;

const setDial = mountDial($('match-clock'));
function renderTopBar(previous) {
  const r = state.resources ?? {};
  for (const k of ['food', 'wood', 'gold', 'stone']) {
    if (!previous || previous.resources?.[k] !== r[k]) tickValue($(`res-${k}`), r[k] ?? 0);
  }
  tickValue($('res-pop'), state.population, `${state.population} / ${state.populationCap}`);
  const remaining = state.populationCap - state.population;
  const pop = $('res-pop').closest('.population');
  pop.classList.toggle('capped', remaining <= 0);
  pop.classList.toggle('near-cap', remaining > 0 && remaining <= 2);
  put($('age-badge'), `${AGE_ROMAN[state.age] ?? 'Ⅰ'} ${AGE_ZH[state.age] ?? state.age}`);
  if (!previous || previous.age !== state.age) {
    const ageIndex = AGE_ORDER.indexOf(state.age);
    document.querySelectorAll('#age-pips > i').forEach((pip, i) => pip.classList.toggle('on', i <= ageIndex));
  }
  put($('civ-badge'), civName(state));
  const s = Math.floor((state.tick ?? 0) / SIM_TPS);
  if (!previous || Math.floor((previous.tick ?? 0) / SIM_TPS) !== s) {
    setDial(s);
    put($('match-clock'), `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`);
  }
  if (!previous || previous.speed !== state.speed || previous.paused !== state.paused) renderSpeed();
}

// ── Match speed (old HUD index.html speed-group): pause left of the crown, the live speed right of it ──
$('speed-group').querySelector('[data-speed="0"]').innerHTML = hudIcon('pause');
$('speed-group').addEventListener('click', e => onOrder(e));   // onOrder is declared further down
function renderSpeed() {
  const group = $('speed-group');
  // A host that publishes no speed cannot change it: no control rather than a dead one.
  group.hidden = typeof state.speed !== 'number';
  if (group.hidden) return;
  for (const button of group.querySelectorAll('.speed-btn')) {
    const value = Number(button.dataset.speed);
    const on = value === 0 ? !!state.paused : Math.abs(value - state.speed) < 1e-3;
    if (button.classList.contains('active') !== on) {
      button.classList.toggle('active', on);
      button.setAttribute('aria-pressed', String(on));
    }
  }
}

// Counters flash up or down when they change (hud-controller.ts setTickingValue).
function tickValue(el, value, text = String(value)) {
  const prev = el.dataset.value;
  if (prev !== undefined && Number(prev) !== value) {
    const from = value > Number(prev) ? 'var(--emerald)' : 'var(--crimson)';
    pulse(el, { color: [from, 'var(--ui-ink)'] }, 800, 'ease-out');
    const cell = el.closest('[data-res-cell]');
    if (value < Number(prev) && cell && cell.dataset.resCell !== 'pop') debit(cell, Number(prev) - value);
  }
  if (prev !== String(value)) el.dataset.value = String(value);
  put(el, text);
}

// Spending answers at the counter: the amount drops away beneath the figure that paid it.
function debit(cell, amount) {
  const ghost = document.createElement('span');
  ghost.className = 'tick-debit';
  ghost.textContent = `−${amount}`;
  ghost.addEventListener('animationend', () => ghost.remove());
  // With reduced motion there is no animation to end: the figure still leaves (audit 4 P2).
  setTimeout(() => ghost.remove(), 2000);
  cell.append(ghost);
}
// Restart only the feedback we own. Reading offsetWidth between successive
// counter writes used to force layout once per resource, then again on selection.
const pulses = new WeakMap();
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
function pulse(el, frames, duration, easing = 'cubic-bezier(.2,.8,.2,1)') {
  pulses.get(el)?.cancel();
  if (!host || reduceMotion.matches || document.documentElement.dataset.motion === 'reduced') return;
  const animation = el.animate(frames, { duration, easing });
  pulses.set(el, animation);
}
function revealSelection() {
  for (const panel of $('orders-dock').children) {
    if (panel.matches('section:not([hidden])')) pulse(panel, { opacity: [.82, 1] }, 75);
  }
}

// A single own unit's figures (selection-panel.ts stat chips): attack, range for missile troops, armour
// melee/pierce, speed in tiles per second; then its current task and load.
const SIM_TPS = 20;
const tiles = milli => (milli / 1000).toFixed(1).replace(/\.0$/, '');
const chip = (icon, label, value, tip) => `<span class="stat-chip" title="${esc(tip)}">${hudIcon(icon)}<small class="stat-label">${label}</small><span>${value}</span></span>`;
function statChips(inspect, wagon = false) {
  if (!inspect) return '';
  const chips = [];
  if (inspect.attack != null) chips.push(chip('statAtk', '攻击', inspect.attack, '攻击力'));
  if (inspect.range > 1500) chips.push(chip('statRange', '射程', tiles(inspect.range), `攻击射程 ${tiles(inspect.range)} 格`));
  // A packed camp is a cart with the camp's health: armour figures would only say 0/0.
  if (!wagon) chips.push(chip('shield', '护甲', `${inspect.meleeArmor}/${inspect.pierceArmor}`, `近战护甲 ${inspect.meleeArmor} · 远程护甲 ${inspect.pierceArmor}`));
  if (inspect.speedMilli) {
    const speed = tiles(inspect.speedMilli * SIM_TPS);
    chips.push(chip('speed', '移速', speed, `${speed} 格 / 秒`));
  }
  return chips.join('');
}
// A steppe camp on the move (TASK-266 camp state): named and pictured as the building it carries, with
// the stage it is at; packing and unpacking show their progress on the same hairline as construction.
const CAMP_STAGE = { packing: '收拢中', packed: '车队', unpacking: '展开中' };
function campLine(camp, own) {
  if (camp.phase === 'packed') {
    return own ? '<div class="sel-status-line" data-tone="idle">选好落点后<strong>展开</strong></div>' : '';
  }
  const done = Math.max(0, Math.min(100, Math.round(camp.permille / 10)));
  return `<div class="camp-progress"><span>${CAMP_STAGE[camp.phase]}</span><strong>${done}%</strong><span class="building-health-track" aria-hidden="true"><i style="width:${done}%"></i></span></div>`;
}
const TASK_ZH = { idle: '待命', gather: '采集中', build: '建造中', repair: '修理中', attack: '交战中', move: '行军中', garrison: '驻守中' };
function unitOrder(inspect) {
  const carry = inspect.carry
    ? `<span class="stat-chip" data-stat="carry" title="单趟最多携带 ${inspect.carry.capacity}"><meter aria-label="负重" min="0" max="${inspect.carry.capacity}" value="${inspect.carry.amount}" style="width:1.6em"></meter><span>${inspect.carry.amount}/${inspect.carry.capacity} ${RESOURCE_ZH[inspect.carry.resource] ?? ''}</span></span>` : '';
  const task = inspect.task ? `<div class="sel-status-line"><strong>${TASK_ZH[inspect.task] ?? inspect.task}</strong></div>` : '';
  return task || carry ? `<div class="sel-unit-order"><span class="sel-order-label">当前任务</span>${task}${carry}</div>` : '';
}

let singleId;
function renderSelection() {
  const panel = $('selection-panel');
  const sel = state.selection ?? [];
  if (!sel.length && panel.hidden) return;
  const previous = singleId;
  singleId = sel.length === 1 ? sel[0].entityId : undefined;
  if (panel.hidden !== !sel.length) panel.hidden = !sel.length;
  if (singleId !== previous) panel.tabIndex = singleId != null && sel[0].kind === 'unit' ? 0 : -1;
  if (sel.length < 2) roster.clear();
  if (!sel.length) return;
  const first = sel[0];
  const pct = p => Math.max(0, Math.min(100, Math.round(p / 10)));
  // Producers and builders (a building that trains or researches, villagers with their build list) lay
  // the dossier and the orders out as a production desk whose tile grid sets the width.
  const producing = (state.actions ?? []).some(a => a.kind === 'train' || a.kind === 'research' || a.kind === 'build');
  $('orders-dock').classList.toggle('production-orders', producing);
  if (sel.length === 1) {
    if (singleId !== previous) revealSelection();
    if ($('sel-inspector').dataset.kind !== first.kind) $('sel-inspector').dataset.kind = first.kind;
    const own = first.ownerId === state.playerId;
    const camp = first.camp;
    const name = nameOf(camp?.buildingDefId ?? first.defId);
    put($('sel-title'), name);
    $('sel-title').parentElement.classList.toggle('long-name', name.length > 4 && !camp);
    put($('sel-sub'), !own ? '敌方' : camp ? CAMP_STAGE[camp.phase] : '');
    const faction = `faction-badge ${own ? 'ally' : 'enemy'}`;
    if ($('sel-sub').className !== faction) $('sel-sub').className = faction;
    const hp = pct(first.hpPermille);
    const tone = hp > 55 ? '' : hp > 28 ? 'warn' : 'crit';
    const health = first.kind === 'building'
      ? `<div class="sel-durability building-health ${tone}"><span>生命</span><strong>${hp}%</strong><span class="building-health-track" aria-hidden="true"><i style="width:${hp}%"></i></span></div>`
      : `<div class="sel-durability ${tone}"${first.hpPermille === 1000 ? ' data-full' : ''}><span>生命</span><span class="vital-line" aria-hidden="true"><i style="width:${hp}%"></i></span><strong>${hp}%</strong></div>`;
    const building = first.buildPermille != null && first.buildPermille < 1000
      ? `<div class="sel-status-line" data-tone="march">建造进度：<strong>${pct(first.buildPermille)}%</strong></div>` : '';
    putHtml($('sel-inspector'), `
      <div class="sel-portrait-frame">${camp ? portrait(camp.buildingDefId, 'building') : portrait(first.defId, first.kind)}</div>
      <div class="sel-detail-col">${health}<div class="sel-stat-grid">${statChips(state.inspect, camp && camp.phase !== 'packing')}</div>${building}${camp ? campLine(camp, own) : ''}${city.dossier(first, state)}</div>
      ${state.inspect ? unitOrder(state.inspect) : ''}`);
    if (state.productionQueue?.length || queueOwner !== null) renderQueue();
  } else {
    delete $('sel-inspector').dataset.kind;
    putHtml($('sel-inspector'), '');
    putHtml($('sel-queue'), '');
    queueOwner = null;
    // A casualty within the same squads shouldn't make the dock fade or jump.
    if (roster.render(state)) revealSelection();
  }
}

// The production queue of the selected building (selection-panel.ts): the head with its progress,
// the waiting jobs as chips; clicking one cancels it through its cancel_train action.
function renderQueue() {
  const queue = (state.productionQueue ?? []).filter(q => q.item?.kind !== 'age');
  const cancels = (state.actions ?? []).filter(a => a.kind === 'cancel_train');
  const cancelId = q => cancels.find(a => a.id.startsWith(`cancel/${q.buildingId}/${q.index}/`) && a.enabled)?.id;
  const kindOf = item => item.kind === 'tech' ? 'tech' : item.kind === 'age' ? 'age' : 'unit';
  const attrs = q => {
    const id = cancelId(q);
    return id ? `type="button" data-id="${esc(id)}" data-cancel-queue-index="${q.index}" data-building-id="${q.buildingId}" data-queue-item="${esc(q.item.id)}" data-queue-kind="${q.item.kind}" aria-label="取消${esc(nameOf(q.item.id))}" data-tip-title="${esc(nameOf(q.item.id))}" data-tip="点击取消"` : '';
  };
  const head = queue[0];
  const tag = q => (cancelId(q) ? 'button' : 'div');
  const current = head ? `<${tag(head)} class="queue-head" ${attrs(head)}>
      <span class="queue-icon">${subjectIcon(kindOf(head.item), head.item.id)}</span>
      <span class="queue-body"><span class="queue-row"><b>${esc(nameOf(head.item.id))}</b><span class="queue-pct"></span></span>
      <span class="queue-track"><i></i></span></span>
    </${tag(head)}>` : '';
  const waiting = queue.length > 1 ? `<div class="queue-rest"><small>等候</small>${queue.slice(1).map(q =>
    `<${cancelId(q) ? 'button' : 'span'} class="queue-chip" ${attrs(q)}>${subjectIcon(kindOf(q.item), q.item.id)}</${cancelId(q) ? 'button' : 'span'}>`).join('')}</div>` : '';
  // The structure re-renders only when the queue itself changes; progress is written in place, so a job
  // that has just joined keeps its arrival animation while the head advances.
  const box = $('sel-queue');
  const owner = head?.buildingId ?? null;
  const before = box.querySelectorAll('.queue-head, .queue-chip').length;
  putHtml(box, current + waiting);
  if (head) {
    const done = 100 * head.item.progressTicks / Math.max(1, head.item.totalTicks);
    box.querySelector('.queue-track > i').style.width = `${done.toFixed(1)}%`;
    put(box.querySelector('.queue-pct'), `${Math.round(done)}%`);
  }
  const items = box.querySelectorAll('.queue-head, .queue-chip');
  if (owner !== null && owner === queueOwner && items.length > before) items[items.length - 1].classList.add('fresh');
  queueOwner = owner;
}
let queueOwner = null;

// Build pages (the browser HUD's build tabs): every building the selection can raise, one page at a time.
// B cycles the pages; the page holds while the selection keeps offering it.
const BUILD_PAGES = [['eco', '经济', 'ecoTab', '经济建筑'], ['tech', '科技', 'techTab', '科技与信仰建筑'],
  ['mil', '军事', 'milTab', '军事训练建筑'], ['def', '防御', 'shield', '城防与防御工事'], ['civ', '本国', 'regent', '本国特色建筑']];
let buildPage = 'eco';
let pageList, activePage;
const buildPageOf = a => state.buildPages?.[a.id.slice(6)] ?? 'eco';
function buildTabs(actions) {
  const present = new Set(actions.filter(a => a.kind === 'build').map(buildPageOf));
  const pages = BUILD_PAGES.filter(([id]) => present.has(id));
  const tabs = $('vil-build-tabs');
  if (tabs.hidden !== (pages.length < 2)) tabs.hidden = pages.length < 2;
  if (!pages.length) return null;
  if (!present.has(buildPage)) buildPage = pages[0][0];
  const key = pages.map(([id]) => id).join('/');
  if (key !== pageList) {
    pageList = key;
    activePage = null;
    tabs.innerHTML = pages.map(([id, label, icon, tip]) => `<button type="button" class="cmd-seg-btn"
      data-build-page="${id}" title="${tip}（B 切换）">${hudIcon(icon)}<span>${label}</span></button>`).join('');
  }
  if (activePage !== buildPage) {
    activePage = buildPage;
    for (const button of tabs.children) {
      const selected = button.dataset.buildPage === buildPage;
      button.classList.toggle('active', selected);
      button.setAttribute('aria-pressed', String(selected));
    }
  }
  return buildPage;
}
function cycleBuildPage() {
  const present = new Set((state?.actions ?? []).filter(a => a.kind === 'build').map(buildPageOf));
  const pages = BUILD_PAGES.map(([id]) => id).filter(id => present.has(id));
  if (pages.length < 2) return;
  buildPage = pages[(pages.indexOf(buildPage) + 1) % pages.length];
  renderCommands();
}
$('vil-build-tabs').addEventListener('click', e => {
  const page = e.target.closest('[data-build-page]')?.dataset.buildPage;
  if (page && page !== buildPage) { buildPage = page; renderCommands(); }
});

// The command card (command-card.ts): icon tiles with short names; hotkey, state and cost
// in the tooltip. Cancelling lives on the queue, diplomacy outside the card.
// Kinds of order in card order; a hairline separates one kind from the next. Every way to advance the
// age (each branch, each landmark) folds into one age tile whose chooser opens above the card, as the
// browser version's age-branch book did.
const GROUP = { train: 0, build: 0, draft: 0, research: 1, advance_age: 2, target: 3 };
// Market quotes belong together, after the normal orders (including rally).
function orderGroup(action) {
  return action.id?.startsWith('exchange/') ? 4 : (GROUP[action.kind] ?? 3);
}
function renderCommands() {
  // Workplace and squad-specific orders already live on their dossier rows.
  const actions = (state.actions ?? []).filter(a => a.kind !== 'terms' && a.kind !== 'cancel_train' && a.kind !== 'workplace'
    && !a.id.startsWith('select/') && !roster.orders.has(a.id));
  const ages = actions.filter(a => a.kind === 'advance_age');
  const page = buildTabs(actions);
  const sites = actions.filter(a => a.kind === 'build' && buildPageOf(a) === page);
  const tiles = actions.filter(a => a.kind !== 'advance_age' && a.kind !== 'build');
  if (ages.length) tiles.push({ age: true, kind: 'advance_age', ...ageTile(ages) });
  tiles.sort((a, b) => orderGroup(a) - orderGroup(b));
  const replaced = updateDeck(sites, tiles);
  if (tipButton && replaced) {
    const next = card.querySelector('.build-site:hover');
    if (next && next.dataset.id === tipButton.dataset.id) {
      tipButton = next;
      next.setAttribute('aria-describedby', tooltip.id);
    } else hideTip();
  }
  // Even with stable controls, quotes and the open chooser depend on current
  // prices, requirements, research and our progress towards victory.
  if (tipButton) showTip(tipButton);
  if (!$('age-chooser').hidden) {
    if (ages.length) renderAgeChooser();
    else closeAgeChooser();
  }
}

// Keep a live button under the pointer through stock and hotkey changes.
// A different action or a different order always rebuilds the bindings.
let deck;
function updateDeck(sites, tiles) {
  const items = sites.concat(tiles);
  if (deck && deck.civ === state.civId && deck.age === state.age && deck.items.length === items.length &&
      items.every((a, i) => {
        const old = deck.items[i];
        return old.id === a.id && old.kind === a.kind && (old.label === a.label || a.id.startsWith('exchange/')) && old.target === a.target && old.age === a.age;
      })) {
    items.forEach((a, i) => {
      const old = deck.items[i], button = deck.buttons[i];
      // Reprice the same sell order without losing focus or moving the pointer.
      if (old.label !== a.label) {
        button.setAttribute('aria-label', a.label);
        button.querySelector('.cmd-btn-title').textContent = a.label;
      }
      if (old.enabled !== a.enabled || old.hotkey !== a.hotkey) {
        if (a.enabled) button.removeAttribute('aria-disabled');
        else button.setAttribute('aria-disabled', 'true');
        if (a.enabled && a.hotkey) button.setAttribute('aria-keyshortcuts', a.hotkey);
        else button.removeAttribute('aria-keyshortcuts');
      }
      if (i >= sites.length) button.classList.toggle('cant-afford', !affordable(a.cost, state.resources));
    });
    deck.items = items;
    return false;
  }
  const panel = $('command-panel');
  panel.hidden = tiles.length + sites.length === 0;
  panel.classList.toggle('settlement', sites.length > 0);
  // City planners can train and build at once. Set those orders apart so
  // the plot under the pointer never turns into a production command.
  panel.classList.toggle('stacked', sites.length > 0 && tiles.length > 2);
  panel.style.setProperty('--actions', tiles.length + sites.length);
  // Kinds of order sit side by side, a little apart, while a row of seven caps has room; a kind that
  // would not fit starts the next row (deck.css). A kind longer than a row wraps inside itself.
  const COLS = 7, KIND_GAP = 0.24;
  let group, used = 0;
  const orders = tiles.map(a => {
    const kind = orderGroup(a);
    let lead = '';
    if (group !== undefined && kind !== group) {
      const size = tiles.filter(t => orderGroup(t) === kind).length;
      // The deck is two kind gaps wider than seven caps (deck.css), room for a short kind to share the row.
      if (used + KIND_GAP + Math.min(size, COLS) > COLS + 2 * KIND_GAP) { lead = '<i class="cmd-break" aria-hidden="true"></i>'; used = 0; }
    }
    if (kind === 4 && group !== undefined && kind !== group) {
      lead = '<i class="market-break" aria-hidden="true"></i>';
      used = 0;
    }
    const opens = group !== undefined && kind !== group && !lead;
    group = kind;
    used = used % COLS + 1 + (opens ? KIND_GAP : 0);
    const cant = !affordable(a.cost, state.resources);
    const key = a.age ? ' data-age-open' : ` data-id="${esc(a.id)}"`;
    return `${lead}<button type="button" class="cmd-btn${opens ? ' cmd-kind' : ''}${commandSubject(a) || a.age ? '' : ' cmd-action'}${cant ? ' cant-afford' : ''}${a.age ? ' cmd-unique' : ''}${a.age && !$('age-chooser').hidden ? ' active' : ''}"
      ${key}${a.enabled ? '' : ' aria-disabled="true"'}${a.hotkey && a.enabled ? ` aria-keyshortcuts="${esc(a.hotkey)}"` : ''} aria-label="${esc(a.label)}">
      <span class="cmd-icon-frame">${a.age ? subjectIcon('age', a.target) : commandIcon(a)}</span><span class="cmd-btn-title">${esc(a.label.replace(/^(建造|训练|研究|晋升)(?=.)/, '').replace(/^设置集结点$/, '集结点'))}</span>${mechanicCaption(a) ? `<span class="cmd-caption" aria-hidden="true">${mechanicCaption(a)}</span>` : ''}</button>`;
  }).join('');
  card.innerHTML = street(sites, state, esc) + orders;
  deck = { items, civ: state.civId, age: state.age, buttons: card.querySelectorAll('.build-site, .cmd-btn') };
  scheduleRegions();
  return true;
}

// The age tile stands for all the ways to the next age: one price, enabled when any of them is.
function ageTile(ages) {
  const target = commandSubject(ages[0]).id;
  return { id: 'age', target, cost: ages[0].cost, enabled: ages.some(a => a.enabled),
    label: `晋升${AGE_ZH[target] ?? target}`, hotkey: ages.find(a => a.hotkey)?.hotkey };
}

// ── Age chooser: one card per branch, advancing in place or by raising its landmark ─────────────────
function renderAgeChooser() {
  const ages = (state.actions ?? []).filter(a => a.kind === 'advance_age');
  if (!ages.length) return closeAgeChooser();
  const target = commandSubject(ages[0]).id;
  const action = (a, text) => `<button type="button" class="age-act${a.id.endsWith('/landmark') ? ' landmark' : ''}" data-id="${esc(a.id)}"${a.enabled ? '' : ' aria-disabled="true"'}>${esc(text)}</button>`;
  const branches = ages.filter(a => !a.id.endsWith('/landmark')).map(a => {
    const landmark = ages.find(l => l.id === a.id + '/landmark');
    const name = a.label.split('・')[1] ?? a.label;
    return `<section class="age-branch"><strong class="age-branch-name">${esc(name)}</strong>
      <div class="age-acts">${action(a, '就地晋升')}${landmark ? action(landmark, landmark.label) : ''}</div></section>`;
  }).join('');
  putHtml($('age-chooser'), `<header class="age-head"><span class="age-mark">${subjectIcon('age', target)}</span>
      <h3>${AGE_ROMAN[target] ?? ''} · 晋升至${esc(AGE_ZH[target] ?? target)}</h3>
      <button type="button" class="age-close" aria-label="收起" data-age-close>${hudIcon('close')}</button></header>
    <div class="age-price"><span>晋升费用</span>${costHtml(ages[0].cost, state.resources)}${shortfall(ages[0].cost)}</div>
    <div class="age-branches">${branches}</div>`);
}
function openAgeChooser(tile) {
  const chooser = $('age-chooser');
  renderAgeChooser();
  hideTip();
  chooser.hidden = false;
  placeAbove(chooser, tile, $('orders-dock'));
  tile.classList.add('active');
}
function closeAgeChooser() {
  $('age-chooser').hidden = true;
  document.querySelector('[data-age-open].active')?.classList.remove('active');
}

// ── Tooltip (command-card.ts setTip) ────────────────────────────────────────────────────────────────
const tooltip = $('cmd-tooltip');
let tipButton;
function hideTip() {
  if (tipButton?.matches('.build-site')) estimate.clear();
  tipButton?.removeAttribute('aria-describedby');
  tipButton = null;
  tooltip.classList.add('hidden');
}
function showTip(button) {
  if (!button.isConnected || !$('age-chooser').hidden || !$('tech-index').hidden || state?.matchEnded) return hideTip();
  const ages = (state?.actions ?? []).filter(a => a.kind === 'advance_age');
  const action = button.hasAttribute('data-age-open') ? ages.length && ageTile(ages)
    : (state?.actions ?? []).find(a => a.id === button.dataset.id);
  if (!action) return hideTip();
  const moved = tipButton !== button;
  if (moved) {
    if (tipButton?.matches('.build-site')) estimate.clear();
    tipButton?.removeAttribute('aria-describedby');
    tipButton = button;
    button.setAttribute('aria-describedby', tooltip.id);
  }
  const build = action.kind === 'build';
  tooltip.classList.toggle('estimate', build);
  const content = build ? estimate.quote(action, state) : orderTip(action);
  const changed = putHtml(tooltip, content);
  if (!changed && !moved) return;
  tooltip.classList.remove('hidden');
  // With a selection, the category row can sit below the street instead of above it.
  placeAbove(tooltip, button, card, $('vil-build-tabs'));
}
function orderTip(action) {
  const effect = action.id.startsWith('exchange/') ? '按成交时市价结算'
    : action.kind === 'research' && book.description(commandSubject(action)?.id);
  const key = action.hotkey && action.enabled ? `<kbd class="cmd-tip-key">${esc(action.hotkey)}</kbd>` : '';
  const price = costHtml(action.cost, state.resources);
  const cost = price ? `<div class="tip-cost">${price}${key}</div>` : '';
  const description = effect ? `<div class="tip-desc">${esc(effect)}</div>` : '';
  const why = action.enabled ? '' : `<div class="tip-desc">${shortfall(action.cost) || '条件未满足'}</div>`;
  return `<strong>${esc(action.label)}${price ? '' : key}</strong>${description}${why}${cost}`;
}
// Keep the centre of a preview on the button even as its text changes.
function placeAbove(panel, button, ...rows) {
  const anchor = button.getBoundingClientRect();
  const width = panel.offsetWidth;
  const x = (anchor.left + anchor.width / 2) / fieldScale - width / 2;
  const top = Math.min(...rows.filter(row => !row.hidden).map(row => row.getBoundingClientRect().top));
  const y = top / fieldScale - panel.offsetHeight - 10;
  panel.style.left = Math.max(8, Math.min(innerWidth / fieldScale - width - 8, x)) + 'px';
  panel.style.top = Math.max(8, y) + 'px';
}
const card = $('command-grid');
const estimate = createEstimate({ card, hudIcon, esc, refresh: showTip });
// WebView can hold a normal mouseover for a compositor frame. Use the
// earliest hit for the quote, never for orders. One render per button edge,
// not per sample (including travel across the SVG inside a single button).
let overTile;
function followTip(e) {
  if (e.buttons) return;
  const button = e.target.closest('.cmd-btn, .build-site');
  if (button === overTile) return;
  overTile = button;
  if (button) showTip(button); else hideTip();
}
card.addEventListener('pointerrawupdate', followTip, { passive: true });
card.addEventListener('mouseover', followTip);
card.addEventListener('focusin', e => {
  if (e.target.matches(':is(.cmd-btn, .build-site):focus-visible')) showTip(e.target);
});
card.addEventListener('focusout', hideTip);
card.addEventListener('mouseleave', () => { overTile = null; hideTip(); });
window.addEventListener('blur', hideTip);
window.addEventListener('resize', hideTip);
document.addEventListener('keydown', e => { if (e.key === 'Escape') hideTip(); });

const onOrder = e => {
  const age = e.target.closest('[data-age-open]');
  if (age) return $('age-chooser').hidden ? openAgeChooser(age) : closeAgeChooser();
  if (e.target.closest('[data-age-close]')) return closeAgeChooser();
  const button = e.target.closest('[data-id]');
  if (!button || button.getAttribute('aria-disabled') === 'true') return;
  if (button.matches('.build-site')) hideTip();
  // A click can move focus off the previous quote after pointerover.
  // Keep the current lot under inspection while its price changes.
  if (button.dataset.id.startsWith('exchange/') && button.matches(':hover, :focus-visible')) showTip(button);
  send({ type: 'action', actionId: button.dataset.id });
  if (button.matches('.cmd-btn, .build-site')) pulse(button, [
    { transform: 'scale(.97)', boxShadow: 'inset 0 0 0 1px var(--gold-hi)' }, { transform: 'none' },
  ], 125);
  if (button.closest('#age-chooser')) closeAgeChooser();
};
$('orders-dock').addEventListener('click', onOrder);
$('age-chooser').addEventListener('click', onOrder);
$('idle-rail').addEventListener('click', onOrder);

// ── Idle rail (hud-controller.ts updateIdleCount): the count on each button, lit while anyone waits ──
// Keep the hover path open across any special measures below population.
const population = $('res-pop').closest('.population');
const citizens = population.closest('.citizens');
population.addEventListener('pointerenter', () => citizens.classList.add('inspect-idle'));
citizens.addEventListener('pointerleave', () => citizens.classList.remove('inspect-idle'));
population.addEventListener('focus', () => {
  if (population.matches(':focus-visible')) citizens.classList.add('tab-idle');
});
citizens.addEventListener('focusout', e => {
  if (e.relatedTarget !== population && !$('idle-rail').contains(e.relatedTarget)) {
    citizens.classList.remove('tab-idle');
  }
});

function renderIdle() {
  const rail = $('idle-rail');
  if (rail.hidden !== !state.idle) rail.hidden = !state.idle;
  const tabIndex = rail.hidden ? -1 : 0;
  if (population.tabIndex !== tabIndex) population.tabIndex = tabIndex;
  if (!state.idle) return;
  for (const [id, count] of [['vil', state.idle.villagers], ['mil', state.idle.military]]) {
    const button = $(`btn-idle-${id}`);
    const action = (state.actions ?? []).find(a => a.id === button.dataset.id);
    put($(`idle-${id}-count`), String(count));
    button.classList.toggle('has-idle', count > 0);
    button.toggleAttribute('disabled', !action?.enabled);
    const title = `${button.getAttribute('aria-label')} · 当前空闲 ${count}${action?.hotkey ? ` (${action.hotkey})` : ''}`;
    if (button.title !== title) button.title = title;
  }
}

// ── Drag-select: the host sends the box in physical pixels while the left button sweeps the field ────────
function drawMarquee(rect) {
  let box = $('selection-box');
  if (!rect) { if (box) box.hidden = true; return; }
  if (!box) { box = document.createElement('div'); box.id = 'selection-box'; box.setAttribute('aria-hidden', 'true'); document.body.append(box); }
  const [l, t, r, b] = rect.map(v => v / devicePixelRatio);
  Object.assign(box.style, { left: `${l}px`, top: `${t}px`, width: `${r - l}px`, height: `${b - t}px` });
  box.hidden = false;
}

const { scheduleRegions, refreshRegions } = observeHitRegions(send);
const chronicle = createChronicle({ put, putHtml, onOrder, tps: SIM_TPS, onLayout: scheduleRegions });
const court = createCourt({ ages: AGE_ORDER, roman: AGE_ROMAN, names: AGE_ZH });
const book = createIndex({ send, esc, hudIcon, subjectIcon, costHtml, ages: AGE_ORDER, names: AGE_ZH,
  roman: AGE_ROMAN, tps: SIM_TPS, live: !!host, onLayout: scheduleRegions });

function render(next) {
  const previous = state;
  const reset = !previous || next.playerId !== previous.playerId || next.civId !== previous.civId
    || next.tick < previous.tick || next.matchEnded !== previous.matchEnded;
  if (reset && previous) {
    hideTip();
    closeAgeChooser();
    deck = undefined;
  }
  court.render(next, state);
  book.render(next, state);
  state = next;
  renderTopBar(previous);
  renderSelection();
  renderCommands();
  renderIdle();
  chronicle.render(state);
  city.render(state);
  session.render(state);
  forecast.render(state);
  hegemony.render(state);
  diplomacy.render(state);
  mechanics.render(state);
  realm.render(state);
  minimap.setRegions(state.regions);
  if (reset) refreshRegions();
}

for (const k of ['food', 'wood', 'gold', 'stone', 'pop']) $(`ico-${k}`).innerHTML = hudIcon(k);
const city = createCity({ hudIcon, esc, put, putHtml, send });
const roster = createRoster({ hudIcon, portrait, nameOf, esc, put, putHtml, send, resources: RESOURCE_ZH });
const forecast = createForecast({ esc, putHtml });
const hegemony = createHegemony({ esc, send, onLayout: scheduleRegions });
const mechanics = createMechanics({ esc, send, onLayout: scheduleRegions, icon: (set, name) => generated(set, name, 'hud-svg') });
const diplomacy = createDiplomacy({ esc, send, onLayout: scheduleRegions,
  crest: civ => seal(civ, 32) });
const realm = createRealm({ esc, send, onLayout: scheduleRegions, icon: (set, name) => generated(set, name, 'hud-svg'),
  crest: civ => seal(civ, 32) });
const session = createSession({ hudIcon, esc, send, live: !!host, onLayout: scheduleRegions });
$('ico-idle').innerHTML = hudIcon('idle');
$('ico-idle-mil').innerHTML = hudIcon('sword');

// ── Minimap (minimap.js) and its back-home button ─────────────────────────────────────────────────────
const minimap = createMinimap($('minimap-canvas'), send);
$('btn-center-tc').innerHTML = hudIcon('home');
$('btn-center-tc').addEventListener('click', () => {
  const home = minimap.home();
  if (home) send({ type: 'jump', x: home[0], y: home[1] });
});

if (host) {
  host.addEventListener('message', e => {
    if (e.data?.type === 'map' || e.data?.type === 'chart') {
      minimap.receive(e.data);
      // A generated map's name is an id and seed; the atlas then keeps its own title.
      if (e.data.type === 'map') {
        refreshRegions();
        const name = /[一-鿿]/.test(e.data.name ?? '') ? e.data.name : '战场舆图';
        putHtml($('map-name'), esc(name).replace(/(\s+#\d+)$/, '<span>$1</span>'));
      }
    } else if (e.data?.type === 'state') { minimap.setPlayer(e.data.playerId); render(e.data); }
    else if (e.data?.type === 'marquee') drawMarquee(e.data.rect);
    else if (e.data?.type === 'research_index') {
      book.receive(e.data);
      if (tipButton) showTip(tipButton);
    }
    else if (e.data?.type === 'ui' && book.shortcut(e.data.action)) { hideTip(); return; }
    else if (e.data?.type === 'ui' && e.data.action === 'build_category') cycleBuildPage();
    else if (e.data?.type === 'ui' || e.data?.type === 'graphics' || e.data?.type === 'settings') {
      if (e.data.type === 'ui') hideTip();
      session.receive(e.data);
    }
    else if (e.data?.type === 'blur') { hideTip(); document.activeElement?.blur(); }
    // A press on the battlefield never reaches the page: it stands in as an outside press for every sheet
    // that closes on one (realms, hegemony, ages, deputies).
    else if (e.data?.type === 'field') document.body.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }));
  });
  // The host hands keyboard focus back to the game after every HUD click, except while a text field
  // (the save name) is being typed into: say when that starts and ends.
  const typing = el => el?.matches?.('input:not([type=button], [type=checkbox], [type=radio]), textarea');
  document.addEventListener('focusin', e => { if (typing(e.target)) send({ type: 'editing', active: true }); });
  document.addEventListener('focusout', e => { if (typing(e.target) && !typing(e.relatedTarget)) send({ type: 'editing', active: false }); });
  // Tell the host this page is listening (a hot reload replaces the page mid-session).
  send({ type: 'ready' });
  refreshRegions();
} else {
  // Design review in a plain browser. `?bg=<image>` lays a battlefield shot under the HUD.
  const backdrop = new URLSearchParams(location.search).get('bg');
  if (backdrop) document.head.insertAdjacentHTML('beforeend', `<style>:root{background:url("${encodeURI(backdrop)}") center/cover no-repeat!important}body,main{background:transparent!important}</style>`);
  const act = (id, kind, label, cost, hotkey, enabled = true) => ({ id, kind, label, cost, hotkey, enabled });
  const base = { tick: 340, playerId: 0, age: 'dark', resources: { food: 325, wood: 300, gold: 150, stone: 200 }, population: 5, populationCap: 10,
    matchEnded: false, defeated: false, names: { aegis_kingdom: '圣盾王国', town_center: '城镇中心', villager: '村民', spearman: '长枪兵', archer: '弓手' },
    civId: 'aegis_kingdom', idle: { villagers: 3, military: 1 } };
  const demoRegions = [
    { id: 'capital', name: '王都平原', captureTile: { x: 18, y: 20 }, values: [{ kind: 'core_resource' }], ownerPlayerId: 0 },
    { id: 'north_gold', name: '北岭金矿', captureTile: { x: 52, y: 14 }, values: [{ kind: 'rich_mine' }], ownerPlayerId: 0,
      capture: { playerId: 2, progressPermille: 620, contested: false } },
    { id: 'ford', name: '渡口', captureTile: { x: 46, y: 46 }, values: [{ kind: 'trade_chokepoint' }, { kind: 'strategic_pass' }],
      capture: { playerId: 0, progressPermille: 380, contested: false } },
    { id: 'shrine', name: '白塔圣所', captureTile: { x: 80, y: 28 }, values: [{ kind: 'sacred_site' }], capture: { progressPermille: 500, contested: true } },
    { id: 'jade_pass', name: '金穹关', captureTile: { x: 18, y: 76 }, values: [{ kind: 'strategic_pass' }], ownerPlayerId: 1 },
    { id: 'steppe_pasture', name: '苍原牧场', captureTile: { x: 78, y: 78 }, values: [{ kind: 'core_resource' }], ownerPlayerId: 2 },
  ];
  const demos = {
    'demo-unit': { ...base,
      selection: [{ entityId: 10, ownerId: 0, defId: 'villager', kind: 'unit', hpPermille: 1000 }],
      inspect: { attack: 3, meleeArmor: 0, pierceArmor: 0, speedMilli: 85, carry: { resource: 'wood', amount: 7, capacity: 10 }, task: 'gather' },
      productionQueue: [], actions: ['house', 'lumber_camp', 'mill', 'mining_camp', 'farm', 'barracks', 'palisade_wall', 'outpost', 'dock', 'blacksmith']
        .map((b, i) => act(`build/${b}`, 'build', b, { wood: 50 }, 'QWERADFGZX'[i])).concat([act('target/attack_move', 'target', '攻击移动', null, 'A')]) },
    'demo-one': { ...base,
      selection: [{ entityId: 1, ownerId: 0, defId: 'town_center', kind: 'building', hpPermille: 1000 }],
      productionQueue: [{ buildingId: 1, index: 0, item: { kind: 'unit', id: 'villager', progressTicks: 60, totalTicks: 250 } },
                        { buildingId: 1, index: 1, item: { kind: 'unit', id: 'villager', progressTicks: 0, totalTicks: 250 } }],
      actions: [act('train/1/villager', 'train', '村民', { food: 50 }), act('research/1/loom', 'research', '织布机', { gold: 50 }),
        act('target/bell', 'target', '城镇警备', null), act('advance/1/Feudal/pioneer', 'advance_age', '晋升封建时代・拓荒宪章', { food: 400 }, undefined, false),
        act('advance/1/Feudal/pioneer/landmark', 'advance_age', '兴建拓荒会馆', { food: 400 }, undefined, false),
        act('advance/1/Feudal/council', 'advance_age', '晋升封建时代・战备议会', { food: 400 }, undefined, false),
        act('advance/1/Feudal/council/landmark', 'advance_age', '兴建议政厅', { food: 400 }, undefined, false),
        act('target/rally', 'target', '设置集结点', null, 'G'),
        act('cancel/1/0/a', 'cancel_train', '取消队列第 1 项', null), act('cancel/1/1/b', 'cancel_train', '取消队列第 2 项', null)] },
    'demo-many': { ...base,
      selection: [...Array(5)].map((_, i) => ({ entityId: 10 + i, ownerId: 0, defId: 'villager', kind: 'unit', hpPermille: 1000 - i * 150 })),
      productionQueue: [], actions: [act('build/house', 'build', '建造房屋', { wood: 25 }, 'Q'), act('build/lumber_camp', 'build', '建造伐木场', { wood: 100 }, 'W'),
        act('build/mill', 'build', '建造磨坊', { wood: 100 }, 'E'), act('build/mining_camp', 'build', '建造采矿营地', { wood: 100 }, 'R'), act('target/attack_move', 'target', '攻击移动', null, 'A')] },
  };
  const summary = { durationMs: 1_423_000, resourcesCollected: { food: 9840, wood: 7210, gold: 3120, stone: 1460 }, unitsTrained: 64, unitsLost: 27, buildingsBuilt: 31, buildingsLost: 4 };
  demos['demo-victory'] = { ...demos['demo-one'], tick: 28_460, speed: 1, paused: false, outcome: { result: 'victory', reason: 'surrender', tick: 28_460 }, summary };
  demos['demo-defeat'] = { ...demos['demo-many'], tick: 19_220, speed: 1, paused: false, outcome: { result: 'defeat', reason: 'conquest', tick: 19_220 },
    summary: { ...summary, durationMs: 961_000, unitsTrained: 41, unitsLost: 41, buildingsBuilt: 18, buildingsLost: 18 } };
  // The resident city (desktop_v1): a farm short of hands, a house waiting on a market.
  const cityDemo = { prosperity: 640, needGaps: [{ need: 'market', houses: 3 }, { need: 'food', houses: 1 }],
    residentCounts: { idle: 1, working: 14, hauling: 4, drafted: 0, sheltered: 0 } };
  demos['demo-farm'] = { ...base, ...cityDemo, names: { ...base.names, farm: '农田' },
    selection: [{ entityId: 40, ownerId: 0, defId: 'farm', kind: 'building', hpPermille: 1000,
      workers: { assigned: 2, slots: 4, priority: 'high' }, output: 'slowed', stopReason: 'no_workers' }],
    productionQueue: [], actions: ['slots/3', 'slots/5', 'priority/low', 'priority/normal', 'priority/high']
      .map(t => act(`workers/40/${t}`, 'workplace', t, null)) };
  demos['demo-house'] = { ...base, ...cityDemo, names: { ...base.names, house: '民居' },
    selection: [{ entityId: 41, ownerId: 0, defId: 'house', kind: 'building', hpPermille: 1000,
      houseTier: 2, residents: 5, capacity: 6, unmetNeeds: ['market'] }], productionQueue: [], actions: [] };
  demos['demo-raid'] = { ...demos['demo-farm'], residentCounts: { ...cityDemo.residentCounts, working: 6, sheltered: 9 },
    selection: [{ ...demos['demo-farm'].selection[0], output: 'stopped', stopReason: 'sheltered', workers: { assigned: 0, slots: 4, priority: 'high' } }] };
  demos['demo-fast'] = { ...demos['demo-one'], speed: 4, paused: false };
  demos['demo-paused'] = { ...demos['demo-one'], speed: 2, paused: true };
  // The match around the field: news arriving, a raid on two fronts, a refusal; the menu and the sheet.
  const news = [{ id: 1, kind: 'built', text: '民居已建成', at: { x: 24000, y: 30000 } }, { id: 2, kind: 'research_done', text: '织布机研究完成' },
    { id: 3, kind: 'under_attack', text: '我方正在遭受攻击', at: { x: 40000, y: 22000 } }, { id: 4, kind: 'under_attack', text: '我方正在遭受攻击', at: { x: 12000, y: 50000 } },
    { id: 5, kind: 'rejected', text: '资源不足' }];
  demos['demo-news'] = { ...demos['demo-many'], speed: 1, paused: false, notices: news };
  demos['demo-menu'] = { ...demos['demo-one'], tick: 15_380, speed: 1, paused: true };
  demos['demo-help'] = demos['demo-one'];
  const spears = { ...base, names: { ...base.names, spearman: '长枪兵' },
    selection: [...Array(8)].map((_, i) => ({ entityId: 30 + i, ownerId: 0, defId: 'spearman', kind: 'unit', hpPermille: 1000 })), productionQueue: [], actions: [] };
  demos['demo-forecast'] = { ...spears, engagementForecast: { verdict: 'advantage', reason: 'counter', ourArchetype: 'spear', theirArchetype: 'heavy_cavalry' } };
  demos['demo-forecast-bad'] = { ...spears, engagementForecast: { verdict: 'disadvantage', reason: 'numbers', ourArchetype: 'spear', theirArchetype: 'archer' } };
  // Hegemony (blackwood thresholds): our trade halfway there, a rival's diplomatic clock running, an ally's economy.
  const heg = { targets: { routes: 3, wealth: 20000, economyHold: 7200, regionPermille: 750, diplomacyHold: 9600 },
    clocks: [{ playerId: 2, civ: '苍穹汗国', relation: 'enemy', diplomacy: 3_840 }, { playerId: 1, civ: '玄曜皇朝', relation: 'ally', economy: 6_120 }] };
  const hegProgress = { economy: { guardedTradeRoutes: 2, wealth: 13_480, heldTicks: 0 }, diplomacy: { controlledRegions: 3, totalRegions: 8 } };
  demos['demo-hegemony'] = { ...demos['demo-one'], speed: 1, paused: false, tick: 21_400, hegemony: heg, hegemonyProgress: hegProgress };
  demos['demo-hegemony-own'] = { ...demos['demo-hegemony'], hegemony: { ...heg, clocks: [{ playerId: 0, civ: '圣盾王国', relation: 'own', economy: 5_020 }] },
    hegemonyProgress: { economy: { guardedTradeRoutes: 3, wealth: 21_960, heldTicks: 2_180 }, diplomacy: { controlledRegions: 4, totalRegions: 8 } } };
  demos['demo-hegemony-quiet'] = { ...demos['demo-hegemony'], hegemony: { ...heg, clocks: [] } };
  demos['demo-hegemony-border'] = { ...demos['demo-hegemony'], playerId: 0,
    hegemony: { targets: { routes: 1, wealth: 14000, economyHold: 2400, regionPermille: 428, diplomacyHold: 26400 },
      clocks: [{ playerId: 0, relation: 'own', diplomacy: 25140 }] },
    hegemonyProgress: { ...hegProgress, diplomacy: { controlledRegions: 2, controlledRegionMilli: 2500, totalRegions: 5 } },
    regions: [{ id: 'pass', name: '黑林隘口', ownerPlayerId: 1, controllerPlayerId: 0, occupiedValuePermille: 500,
      captureTile: { x: 34, y: 29 }, values: [{ kind: 'trade_chokepoint' }] }] };
  demos['demo-hegemony-win'] = { ...demos['demo-hegemony-own'], outcome: { result: 'victory', reason: 'economic_hegemony', tick: 28_460 }, summary };
  // Realms and regions: at war with the khanate, allied with the dynasty; one of our regions under siege.
  const term = (who, key, enabled = true) => ({ id: `terms/${who}/${key}`, kind: 'terms', label: key, enabled });
  const realms = { ...demos['demo-hegemony'], regions: demoRegions, actions: [term(2, 'peace'), term(2, 'vassal'), term(2, 'demand', false), term(2, 'yield')],
    diplomacy: { weariness: 34, power: 4_820, locked: false,
      seats: [{ playerId: 0, civ: '圣盾王国' }, { playerId: 1, civ: '玄曜皇朝' }, { playerId: 2, civ: '苍穹汗国' }],
      rivals: [{ playerId: 1, civId: 'xuanyao_dynasty', civ: '玄曜皇朝', relation: 'ally', weariness: 12, power: 3_900, defeated: false },
        { playerId: 2, civId: 'steppe_khanate', civ: '苍穹汗国', relation: 'war', weariness: 71, power: 5_310, defeated: false }],
      offers: [] } };
  demos['demo-realms'] = realms;
  // Limited war: the khanate sits on our gold field but has walked off, so it is coming home; we sit on
  // its pasture at half yield, and its riders are back to reclaim it. Fealty would sign the pasture over.
  const occupiedRegions = demoRegions.map(g => g.id === 'north_gold' ? { ...g, controllerPlayerId: 2, occupiedValuePermille: 500, capture: { playerId: 0, progressPermille: 340, contested: false } }
    : g.id === 'steppe_pasture' ? { ...g, controllerPlayerId: 0, occupiedValuePermille: 500, capture: { playerId: 2, progressPermille: 180, contested: false } }
    : g.id === 'capital' || g.id === 'jade_pass' ? { ...g, controllerPlayerId: g.ownerPlayerId } : g);
  demos['demo-occupied'] = { ...realms, regions: occupiedRegions };
  // Ages and mechanics: the khanate two thirds of the way to feudal on plunder and food, herds and a camp
  // on the move, the economy handed to the deputy; Aegis ready to advance on prosperity with a branch.
  demos['demo-steppe'] = { ...demos['demo-hegemony'], civId: 'steppe_khanate', delegation: { economy: true, military: false, diplomacy: false },
    mechanics: { plunderBalance: 820, pastures: [{ pastureId: 1, livestockCount: 9, capacity: 12 }, { pastureId: 2, livestockCount: 12, capacity: 12 }],
      ageProgress: { targetAge: 'feudal', current: 1_220, threshold: 1_800, sources: [{ kind: 'plunder', points: 820 }, { kind: 'food', points: 400 }] },
      packedBuildingCount: 2 } };
  // A camp on the move: the khan's tent as a cart, ready to unpack; then a camp coming down, and one going up.
  const caravanNames = { ...base.names, khan_ger_fort: '汗帐', stable: '马厩', ovoo_pasture: '敖包牧场', steppe_camp_wagon: '迁营车队' };
  demos['demo-caravan'] = { ...demos['demo-steppe'], names: caravanNames,
    selection: [{ entityId: 77, ownerId: 0, defId: 'steppe_camp_wagon', kind: 'unit', hpPermille: 820, camp: { phase: 'packed', permille: 1000, buildingDefId: 'khan_ger_fort' } }],
    inspect: { meleeArmor: 0, pierceArmor: 0, speedMilli: 65, task: 'move' }, productionQueue: [],
    actions: [act('target/unpack', 'target', '展开', null, 'U'), act('target/attack_move', 'target', '攻击移动', null, 'A')] };
  demos['demo-caravan-unpacking'] = { ...demos['demo-caravan'],
    selection: [{ ...demos['demo-caravan'].selection[0], camp: { phase: 'unpacking', permille: 640, buildingDefId: 'khan_ger_fort' } }],
    inspect: { meleeArmor: 0, pierceArmor: 0, speedMilli: 65, task: 'idle' }, actions: [] };
  demos['demo-caravan-packing'] = { ...demos['demo-caravan'],
    selection: [{ entityId: 78, ownerId: 0, defId: 'stable', kind: 'building', hpPermille: 1000, camp: { phase: 'packing', permille: 350, buildingDefId: 'stable' } }],
    inspect: { meleeArmor: 1, pierceArmor: 6 }, actions: [] };
  demos['demo-pasture'] = { ...demos['demo-caravan'],
    selection: [{ entityId: 79, ownerId: 0, defId: 'ovoo_pasture', kind: 'building', hpPermille: 1000 }], inspect: { meleeArmor: 1, pierceArmor: 6 },
    actions: [act('target/pack', 'target', '收拢成车队', null, 'P'), act('target/slaughter_1', 'target', '宰杀一头', null), act('target/slaughter_5', 'target', '宰杀五头', null, undefined, false)] };
  demos['demo-aegis-ready'] = { ...demos['demo-hegemony'], delegation: { economy: false, military: false, diplomacy: false }, age: 'feudal',
    mechanics: { plunderBalance: 0, pastures: [], packedBuildingCount: 0,
      ageProgress: { targetAge: 'castle', current: 2_400, threshold: 2_400, sources: [{ kind: 'prosperity', points: 2_400 }] },
      pendingAgeBranch: { targetAge: 'castle', choices: [{ id: 'knights', displayName: '骑士团' }, { id: 'monastic', displayName: '修道会' }] } } };
  Object.assign(demos, realmDemos(demos['demo-hegemony']));
  demos['demo-terms'] = { ...realms, regions: occupiedRegions, diplomacy: { ...realms.diplomacy, offers: [
    { id: 41, from: 2, civId: 'steppe_khanate', kind: 'vassalage', theyYield: false, cede: ['north_gold'], tribute: [{ regionId: 'ford', gold: 120, seconds: 60 }], ratePct: 15, expiresTick: 21_400 + 22 * 20 },
    { id: 40, from: 2, civId: 'steppe_khanate', kind: 'peace', theyYield: false, cede: ['ford'], expiresTick: 21_400 + 9 * 20 }] } };
  demos['demo-terms-favour'] = { ...realms, regions: occupiedRegions, diplomacy: { ...realms.diplomacy, offers: [
    { id: 52, from: 2, civId: 'steppe_khanate', kind: 'peace', theyYield: true, cede: ['steppe_pasture'], expiresTick: 21_400 + 27 * 20 }] } };
  // The archive: a quick save, two autosaves and two named saves; the list arrives after opening.
  const day = Date.parse('2026-12-04T09:00:00+08:00');
  const saves = [
    { slot: 'quick', name: '快速存档', savedAt: day + 5_400_000, tick: 21_400, mapName: '黑林', civs: ['aegis_kingdom', 'steppe_khanate'], autosave: false },
    { slot: 'auto-1', name: '自动存档', savedAt: day + 5_100_000, tick: 19_800, mapName: '黑林', civs: ['aegis_kingdom', 'steppe_khanate'], autosave: true },
    { slot: 'auto-2', name: '自动存档', savedAt: day + 4_500_000, tick: 13_800, mapName: '黑林', civs: ['aegis_kingdom', 'steppe_khanate'], autosave: true },
    { slot: 'manual-a1', name: '封建时代前的布局', savedAt: day + 2_700_000, tick: 9_200, mapName: '黑林', civs: ['aegis_kingdom', 'steppe_khanate'], autosave: false },
    { slot: 'manual-a0', name: '河口试打', savedAt: day - 86_400_000, tick: 74_600, mapName: '双河口', civs: ['aegis_kingdom', 'xuanyao_dynasty', 'steppe_khanate'], autosave: false },
  ];
  const civNames = { aegis_kingdom: '圣盾王国', steppe_khanate: '苍穹汗国', xuanyao_dynasty: '玄曜皇朝' };
  demos['demo-archive'] = { ...demos['demo-one'], tick: 21_400, speed: 1, paused: false };
  demos['demo-archive-load'] = demos['demo-archive'];
  demos['demo-archive-empty'] = demos['demo-archive'];
  const pick = () => {
    const name = location.hash.slice(1);
    render(demos[name] ?? demos['demo-one']);
    if (name === 'demo-menu') session.open.menu();
    if (name === 'demo-help') session.open.help();
    if (name.startsWith('demo-archive')) {
      session.open.archive(name === 'demo-archive-load' ? 'load' : 'save');
      render({ ...demos[name], paused: true, saves: name === 'demo-archive-empty' ? [] : saves, civNames });
    }
    if (name.startsWith('demo-hegemony') && name !== 'demo-hegemony-win') document.getElementById('hegemony-chip').click();
    if (name === 'demo-realms' || name === 'demo-occupied') document.getElementById('realms-chip').click();
    if (name === 'demo-steppe') mechanics.open.deputy();
    if (name === 'demo-aegis-ready') mechanics.open.ledger();
    if (name in realmDemos.names) realm.open();
  };
  addEventListener('hashchange', pick);
  pick();
  // A 96-tile demo chart: meadow and forest bands, a river, the home corner explored.
  const n = 96, terrain = [], elevation = [], fog = [];
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const river = Math.abs(x - y - 8 + 6 * Math.sin(y / 9)) < 2.2;
    terrain.push(river ? 6 : (x * 3 + y * 5) % 23 < 6 ? 1 : (x + y) % 17 < 2 ? 2 : 0);
    elevation.push(Math.max(0, Math.min(35, Math.round(3 + 2 * Math.sin(x / 11) + 2 * Math.cos(y / 13)))).toString(36));
    const d = Math.hypot(x - 18, y - 20);
    fog.push(d < 13 ? 2 : d < 26 ? 1 : 0);
  }
  // Regions: each tile to its nearest capture point.
  const tiles = [];
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    let best = 0;
    demoRegions.forEach((g, i) => { if (Math.hypot(x - g.captureTile.x, y - g.captureTile.y) < Math.hypot(x - demoRegions[best].captureTile.x, y - demoRegions[best].captureTile.y)) best = i; });
    tiles.push(best.toString(36));
  }
  minimap.receive({ type: 'map', name: '', w: n, h: n, terrain: terrain.join(''), elevation: elevation.join(''), models: ['town_center', 'villager', 'gold_mine'],
    regions: tiles.join(''), regionIds: demoRegions.map(g => g.id) });
  minimap.receive({ type: 'chart', fog: fog.join(''), marks: [180, 200, 0, 20, 0, 160, 220, 0, 3, 1, 210, 180, 0, 3, 1], neutral: [240, 150, 0, 10, 2],
    memory: [], view: [100, 90, 300, 90, 330, 300, 70, 300] });
  minimap.setPlayer(0);
}
