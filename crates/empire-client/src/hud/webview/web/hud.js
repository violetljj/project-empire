// Desktop battlefield HUD binding (TASK-242). The markup and styles are the browser client's battlefield
// HUD, ported; this script fills them from DesktopHudState, following packages/client/src/app
// (hud-controller.ts, selection-panel.ts, command-card.ts) for structure, classes and wording.
import { ICONS, SELECTION_ART } from './icon-data.js';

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
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const put = (el, text) => { if (el.textContent !== text) el.textContent = text; };
const putHtml = (el, html) => { if (el.dataset.html !== html) { el.dataset.html = html; el.innerHTML = html; } };

const AGE_ORDER = ['dark', 'feudal', 'castle', 'imperial'];
const AGE_ROMAN = { dark: 'Ⅰ', feudal: 'Ⅱ', castle: 'Ⅲ', imperial: 'Ⅳ' };
const AGE_ZH = { dark: '黑暗时代', feudal: '封建时代', castle: '城堡时代', imperial: '帝王时代' };
const COST_GLYPHS = [['food', '食'], ['wood', '木'], ['gold', '金'], ['stone', '石']];

// ── Icons (generated-ui-art.ts, svg-icons.ts, command-icon-art.ts) ──────────────────────────────────
const ink = (path, cls = 'hud-svg') => `<span class="${cls} ui-ink-image" aria-hidden="true" style="--ui-art-image:url('${UI}${path}')"></span>`;
const has = (set, name) => ICONS[set]?.includes(name);
const generated = (set, name, cls) => ink(`/ui/generated/${set}/${name}.png`, cls);
const CONTROL_ALIASES = { statAtk: 'sword', stopTab: 'stop' };
const hudIcon = (key, cls = 'hud-svg') => generated('controls', CONTROL_ALIASES[key] ?? key, cls);
const CARD = 'hud-svg field-command-icon';

function subjectIcon(kind, id) {
  if (kind === 'building') return generated('buildings', has('buildings', id) ? id : 'house', CARD);
  if (kind === 'unit') {
    if (SELECTION_ART[id]) return ink(`/hud/selection/${SELECTION_ART[id]}.png`, CARD);
    return has('units', id) ? generated('units', id, CARD) : ink('/hud/selection/infantry.png', CARD);
  }
  if (kind === 'tech') return has('technology', id) ? generated('technology', id, CARD) : hudIcon('research', CARD);
  if (kind === 'age') return has('technology', 'age-' + id) ? generated('technology', 'age-' + id, CARD) : ink(`/hud/era/${id}.png`, CARD);
  return hudIcon('research', CARD);
}

function portrait(defId, kind) {
  const image = SELECTION_ART[defId];
  if (image) return `<img class="selection-art" src="${UI}/hud/selection/${image}.png" alt="">`;
  return subjectIcon(kind === 'building' ? 'building' : 'unit', defId);
}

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
const TARGET_ICONS = { rally: 'rally', attack_move: 'attackMove', patrol: 'patrol', bell: 'bell', garrison: 'garrison' };
function commandIcon(action) {
  const subject = commandSubject(action);
  if (subject) return subjectIcon(subject.kind, subject.id);
  const order = action.id.split('/')[1];
  return hudIcon(TARGET_ICONS[order] ?? (action.label.includes('警') ? 'bell' : 'move'), CARD);
}

function costHtml(cost, resources) {
  if (!cost) return '';
  const parts = COST_GLYPHS.filter(([k]) => cost[k] > 0).map(([k, glyph]) =>
    `<span class="cost-item${cost[k] > (resources?.[k] ?? 0) ? ' lack' : ''}" data-resource="${k}" aria-label="${cost[k]}${glyph}">${hudIcon(k, 'hud-svg cost-glyph')}${cost[k]}</span>`);
  return parts.length ? `<span class="cmd-cost">${parts.join('')}</span>` : '';
}
const affordable = (cost, r) => !cost || COST_GLYPHS.every(([k]) => (cost[k] ?? 0) <= (r?.[k] ?? 0));

// ── State ───────────────────────────────────────────────────────────────────────────────────────────
let state = null;
const nameOf = id => state?.names?.[id] ?? id;

function renderTopBar() {
  const r = state.resources ?? {};
  for (const k of ['food', 'wood', 'gold', 'stone']) tickValue($(`res-${k}`), r[k] ?? 0);
  tickValue($('res-pop'), state.population, `${state.population} / ${state.populationCap}`);
  const remaining = state.populationCap - state.population;
  const pop = $('res-pop').closest('.population');
  pop.classList.toggle('capped', remaining <= 0);
  pop.classList.toggle('near-cap', remaining > 0 && remaining <= 2);
  put($('age-badge'), `${AGE_ROMAN[state.age] ?? 'Ⅰ'} ${AGE_ZH[state.age] ?? state.age}`);
  const ageIndex = AGE_ORDER.indexOf(state.age);
  document.querySelectorAll('#age-pips > i').forEach((pip, i) => pip.classList.toggle('on', i <= ageIndex));
  const s = Math.floor((state.tick ?? 0) / 20);
  put($('match-clock'), `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`);
}

// Counters flash up or down when they change (hud-controller.ts setTickingValue).
function tickValue(el, value, text = String(value)) {
  const prev = el.dataset.value;
  if (prev !== undefined && Number(prev) !== value) {
    el.classList.remove('tick-up', 'tick-down');
    void el.offsetWidth;
    el.classList.add(value > Number(prev) ? 'tick-up' : 'tick-down');
  }
  el.dataset.value = String(value);
  put(el, text);
}

function renderSelection() {
  const panel = $('selection-panel');
  const sel = state.selection ?? [];
  panel.hidden = sel.length === 0;
  if (!sel.length) return;
  const first = sel[0];
  const pct = p => Math.max(0, Math.min(100, Math.round(p / 10)));
  // A building that trains or researches lays the dossier and the orders out as a production desk.
  const producing = sel.length === 1 && first.kind === 'building' &&
    (state.actions ?? []).some(a => a.kind === 'train' || a.kind === 'research');
  $('orders-dock').classList.toggle('production-orders', producing);
  if (sel.length === 1) {
    $('sel-inspector').dataset.kind = first.kind;
    delete $('sel-grid').dataset.kind;
    const own = first.ownerId === state.playerId;
    put($('sel-title'), nameOf(first.defId));
    put($('sel-sub'), own ? (first.kind === 'building' ? '建筑' : '单位') : '敌方');
    $('sel-sub').className = `faction-badge ${own ? 'ally' : 'enemy'}`;
    const hp = pct(first.hpPermille);
    const tone = hp > 55 ? '' : hp > 28 ? 'warn' : 'crit';
    const health = first.kind === 'building'
      ? `<div class="sel-durability building-health ${tone}"><span>生命</span><strong>${hp}%</strong><span class="building-health-track" aria-hidden="true"><i style="width:${hp}%"></i></span></div>`
      : `<div class="sel-durability ${tone}"><span>生命</span><strong>${hp}%</strong></div>`;
    const building = first.buildPermille != null && first.buildPermille < 1000
      ? `<div class="sel-status-line" data-tone="march">建造进度：<strong>${pct(first.buildPermille)}%</strong></div>` : '';
    putHtml($('sel-inspector'), `
      <div class="sel-portrait-frame">${portrait(first.defId, first.kind)}</div>
      <div class="sel-detail-col">${health}<div class="sel-stat-grid"></div>${building}</div>`);
    renderQueue();
    putHtml($('sel-grid'), '');
  } else {
    delete $('sel-inspector').dataset.kind;
    const buildings = sel.every(e => e.kind === 'building');
    $('sel-grid').dataset.kind = buildings ? 'buildings' : 'group';
    put($('sel-title'), buildings ? '已选建筑' : '已选队伍');
    put($('sel-sub'), buildings ? `${sel.length} 座` : `${sel.length} 个目标`);
    $('sel-sub').className = 'faction-badge ally';
    putHtml($('sel-inspector'), '');
    putHtml($('sel-queue'), '');
    const counts = new Map();
    for (const e of sel) counts.set(e.defId, (counts.get(e.defId) ?? 0) + 1);
    const filters = counts.size > 1 ? `<div class="sel-type-filters" role="group" aria-label="按兵种筛选">${[...counts].map(([id, n]) =>
      `<span class="sel-type-chip">${esc(nameOf(id))} ×${n}</span>`).join('')}</div>` : '';
    putHtml($('sel-grid'), filters + sel.map(u => {
      const hp = pct(u.hpPermille);
      return `<button type="button" class="unit-tile" aria-label="${esc(nameOf(u.defId))}">${portrait(u.defId, u.kind)}
        ${u.kind === 'building' ? `<span class="sel-building-name">${esc(nameOf(u.defId))}</span>` : `<div class="unit-tile-hp"><div class="${hp <= 28 ? 'crit' : hp <= 55 ? 'warn' : ''}" style="width:${hp}%"></div></div>`}</button>`;
    }).join(''));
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
      <span class="queue-body"><span class="queue-row"><b>${esc(nameOf(head.item.id))}</b><span>${Math.round(100 * head.item.progressTicks / Math.max(1, head.item.totalTicks))}%</span></span>
      <span class="queue-track"><i style="width:${(100 * head.item.progressTicks / Math.max(1, head.item.totalTicks)).toFixed(1)}%"></i></span></span>
    </${tag(head)}>` : '';
  const waiting = queue.length > 1 ? `<div class="queue-rest"><small>等候</small>${queue.slice(1).map(q =>
    `<${cancelId(q) ? 'button' : 'span'} class="queue-chip" ${attrs(q)}>${subjectIcon(kindOf(q.item), q.item.id)}</${cancelId(q) ? 'button' : 'span'}>`).join('')}</div>` : '';
  putHtml($('sel-queue'), current + waiting);
}

// The command card (command-card.ts): icon tiles with the hotkey in the corner; title, state and cost
// in the tooltip. Cancelling lives on the queue, diplomacy outside the card.
function renderCommands() {
  const actions = (state.actions ?? []).filter(a => a.kind !== 'terms' && a.kind !== 'cancel_train');
  $('command-panel').hidden = actions.length === 0;
  putHtml($('command-grid'), actions.slice(0, 15).map(a => {
    const cant = !affordable(a.cost, state.resources);
    const age = a.kind === 'advance_age';
    return `<button type="button" class="cmd-btn${commandSubject(a) ? '' : ' cmd-action'}${cant ? ' cant-afford' : ''}${age ? ' cmd-unique' : ''}"
      data-id="${esc(a.id)}"${a.enabled ? '' : ' aria-disabled="true"'}${a.hotkey && a.enabled ? ` aria-keyshortcuts="${esc(a.hotkey)}"` : ''} aria-label="${esc(a.label)}">
      <span class="cmd-icon-frame">${commandIcon(a)}</span><span class="cmd-btn-title">${esc(a.label)}</span></button>`;
  }).join(''));
}

// ── Tooltip (command-card.ts setTip) ────────────────────────────────────────────────────────────────
const tooltip = $('cmd-tooltip');
function showTip(button) {
  const action = (state?.actions ?? []).find(a => a.id === button.dataset.id);
  if (!action) return;
  const key = action.hotkey && action.enabled ? `<kbd class="cmd-tip-key">${esc(action.hotkey)}</kbd>` : '';
  const cost = action.cost ? `<div class="tip-cost"><span>花费</span>${costHtml(action.cost, state.resources)}</div>` : '';
  const why = action.enabled ? '' : `<div class="tip-desc">${affordable(action.cost, state.resources) ? '条件未满足' : '资源不足'}</div>`;
  tooltip.innerHTML = `${key}<strong>${esc(action.label)}</strong>${why}${cost}`;
  tooltip.classList.remove('hidden');
  const bounds = tooltip.getBoundingClientRect();
  tooltip.style.left = `${Math.max(8, Math.min(innerWidth - bounds.width - 8, button.getBoundingClientRect().left))}px`;
  tooltip.style.top = `${Math.max(8, $('orders-dock').getBoundingClientRect().top - bounds.height - 7)}px`;
}
$('command-grid').addEventListener('mouseover', e => { const b = e.target.closest('.cmd-btn'); if (b) showTip(b); });
$('command-grid').addEventListener('mouseleave', () => tooltip.classList.add('hidden'));

$('orders-dock').addEventListener('click', e => {
  const button = e.target.closest('[data-id]');
  if (button && button.getAttribute('aria-disabled') !== 'true') send({ type: 'action', actionId: button.dataset.id });
});

// ── Hit regions: the top bar and the order dock, whatever their current size ───────────────────────
function publish() {
  const rects = [...document.querySelectorAll('.hit')].map(el => el.getBoundingClientRect())
    .filter(r => r.width > 0 && r.height > 0)
    .map(r => [r.left, r.top, r.right, r.bottom].map(v => Math.round(v * devicePixelRatio)));
  send({ type: 'regions', rects });
}
new ResizeObserver(publish).observe(document.body);
document.querySelectorAll('.hit').forEach(el => new ResizeObserver(publish).observe(el));

function render(next) {
  state = next;
  renderTopBar();
  renderSelection();
  renderCommands();
  requestAnimationFrame(publish);
}

for (const k of ['food', 'wood', 'gold', 'stone', 'pop']) $(`ico-${k}`).innerHTML = hudIcon(k);

if (host) {
  host.addEventListener('message', e => {
    if (e.data?.type === 'state') render(e.data);
    else if (e.data?.type === 'blur') document.activeElement?.blur();
  });
} else {
  // Design review in a plain browser.
  const act = (id, kind, label, cost, hotkey, enabled = true) => ({ id, kind, label, cost, hotkey, enabled });
  const base = { tick: 340, playerId: 0, age: 'dark', resources: { food: 325, wood: 300, gold: 150, stone: 200 }, population: 5, populationCap: 10,
    matchEnded: false, defeated: false, names: { town_center: '城镇中心', villager: '村民', spearman: '长枪兵', archer: '弓手' } };
  const demos = {
    'demo-one': { ...base,
      selection: [{ entityId: 1, ownerId: 0, defId: 'town_center', kind: 'building', hpPermille: 1000 }],
      productionQueue: [{ buildingId: 1, index: 0, item: { kind: 'unit', id: 'villager', progressTicks: 60, totalTicks: 250 } },
                        { buildingId: 1, index: 1, item: { kind: 'unit', id: 'villager', progressTicks: 0, totalTicks: 250 } }],
      actions: [act('train/1/villager', 'train', '村民', { food: 50 }), act('research/1/loom', 'research', '织布机', { gold: 50 }),
        act('target/bell', 'target', '城镇警备', null), act('advance/1/Feudal/pioneer', 'advance_age', '晋升封建时代・拓荒宪章', { food: 400 }, undefined, false),
        act('advance/1/Feudal/council', 'advance_age', '晋升封建时代・战备议会', { food: 400 }, undefined, false),
        act('target/rally', 'target', '设置集结点', null, 'G'),
        act('cancel/1/0/a', 'cancel_train', '取消队列第 1 项', null), act('cancel/1/1/b', 'cancel_train', '取消队列第 2 项', null)] },
    'demo-many': { ...base,
      selection: [...Array(5)].map((_, i) => ({ entityId: 10 + i, ownerId: 0, defId: 'villager', kind: 'unit', hpPermille: 1000 - i * 150 })),
      productionQueue: [], actions: [act('build/house', 'build', '建造房屋', { wood: 25 }, 'Q'), act('build/lumber_camp', 'build', '建造伐木场', { wood: 100 }, 'W'),
        act('build/mill', 'build', '建造磨坊', { wood: 100 }, 'E'), act('build/mining_camp', 'build', '建造采矿营地', { wood: 100 }, 'R'), act('target/attack_move', 'target', '攻击移动', null, 'A')] },
  };
  const pick = () => render(demos[location.hash.slice(1)] ?? demos['demo-one']);
  addEventListener('hashchange', pick);
  pick();
}
addEventListener('resize', publish);
