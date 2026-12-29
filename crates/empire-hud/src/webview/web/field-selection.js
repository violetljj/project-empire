import { ageOrder } from './court.js';
import { ticksPerSecond } from './race-reading.js';
import { cameo } from './cameo.js';
import { createRoster } from './roster.js';
import { wildSubject } from './wild-subject.js';
import { hudIcon, RESOURCE_ZH } from './field-subjects.js';

const tiles = milli => (milli / 1000).toFixed(1).replace(/\.0$/, '');
const CAMP_STAGE = { packing: '收拢中', packed: '车队', unpacking: '展开中' };
const TASK_ZH = { idle: '待命', gather: '采集中', build: '建造中', repair: '修理中', attack: '交战中', move: '行军中', garrison: '驻守中' };
const OWNER = { war: '敌方', ally: '同盟', peace: '和平', vassal: '藩属', overlord: '宗主' };

// Reserve 100% for a full bar and 0% for an empty one. Preserve the
// fractional width of a small wound or a job that is about to finish.
const fieldPct = value => value > 0 && value < 100 ? Math.min(99, Math.max(1, Math.round(value))) : value;
function workLine(label, permille) {
  const done = Math.max(0, Math.min(100, permille / 10));
  return `<div class="camp-progress"><span>${label}</span>
    <span class="building-health-track" aria-hidden="true"><i style="width:${done}%"></i></span>
    <strong>${fieldPct(done)}%</strong></div>`;
}
function durability(first, scenery) {
  const hp = Math.max(0, Math.min(100, first.hpPermille / 10));
  const tone = hp > 55 ? '' : hp > 28 ? 'warn' : 'crit';
  if (scenery && (hp === 100 || hp === 0)) return '';
  return `<div class="sel-durability ${tone}" role="meter" aria-label="${first.kind === 'unit' || first.wildlife ? '生命' : '耐久'}" aria-valuenow="${hp}"
      aria-valuemin="0" aria-valuemax="100"${hp === 100 ? ' data-full' : ''}>
      <span class="vital-line"><i style="width:${hp}%"></i></span>${hp < 100 ? '<strong>' + fieldPct(hp) + '%</strong>' : ''}</div>`;
}

// Keep the roster's in-flight clicks and the queue's arrival animation local
// to this dock. Only the current snapshot decides what is actually selected.
export function createSelection({ $, esc, put, putHtml, pulse, send, city, subjects }) {
  const { portrait, nameOf, subjectIcon } = subjects;
  const roster = createRoster({ hudIcon, portrait, nameOf, esc, put, putHtml, send, resources: RESOURCE_ZH });
  const dock = $('orders-dock'), panel = $('selection-panel');
  const inspector = $('sel-inspector'), box = $('sel-queue');
  const title = $('sel-title'), sub = $('sel-sub');
  let singleId, queueSize = 0, queueOwner = null;

  function revealSelection() {
    for (const section of dock.children) {
      if (section.matches('section:not([hidden])')) pulse(section, { opacity: [.82, 1] }, 75);
    }
  }

  const chip = (icon, label, value, note, detail = '') => `<span class="stat-chip" data-stat="${icon}" tabindex="0" role="group"
  aria-label="${label} ${esc(value)}" data-note="${esc(note)}" data-detail="${esc(detail)}">
  ${hudIcon(icon)}<small class="stat-label">${label}</small><span>${esc(value)}</span></span>`;
  function statChips(state, wagon) {
    const { inspect } = state;
    if (!inspect) return '';
    const chips = [];
    if (inspect.attack != null) chips.push(chip('statAtk', '攻击', inspect.attack, `主武器攻击力 ${inspect.attack}`, '不含兵种克制加成'));
    if (inspect.range > 1500) chips.push(chip('statRange', '射程', tiles(inspect.range), `最远射程 ${tiles(inspect.range)} 格`));
    // A packed camp is a cart with the camp's health: armour figures would only say 0/0.
    if (!wagon) {
      const { meleeArmor: melee, pierceArmor: pierce } = inspect;
      chips.push(chip('shield', '近战甲', melee, `近战甲 ${melee}`, melee < 0 ? '增加近战伤害' : '抵减近战伤害'));
      chips.push(chip('pierceShield', '穿刺甲', pierce, `穿刺甲 ${pierce}`, pierce < 0 ? '增加穿刺伤害' : '抵减箭矢伤害'));
    }
    if (inspect.speedMilli) {
      const speed = tiles(inspect.speedMilli * ticksPerSecond(state));
      chips.push(chip('speed', '移速', speed, `每秒移动 ${speed} 格`));
    }
    return chips.join('');
  }

  function unitOrder(inspect, resident) {
    const load = inspect?.carry;
    const carry = load ? `<span data-stat="carry" tabindex="0" role="group" aria-label="携带${RESOURCE_ZH[load.resource] ?? '资源'} ${load.amount}" data-note="${RESOURCE_ZH[load.resource] ?? '资源'} · 单趟最多携带 ${load.capacity}">
    ${hudIcon(RESOURCE_ZH[load.resource] ? load.resource : 'carry')}<b>${load.amount}<small>/${load.capacity}</small></b></span>` : '';
    const task = inspect?.task && !(resident && inspect.task === 'idle')
      ? `<div class="sel-status-line" data-task="${inspect.task}"><strong>${esc(TASK_ZH[inspect.task] ?? inspect.task)}</strong></div>` : '';
    return resident || task || carry ? `<div class="sel-unit-order">${resident}${task}${carry}</div>` : '';
  }

  function inspectSubject(state, first, same) {
    if (inspector.dataset.kind !== first.kind) inspector.dataset.kind = first.kind;
    const own = first.ownerId === state.playerId;
    const camp = first.camp;
    const name = nameOf(camp?.buildingDefId ?? first.defId, first.ownerId);
    put(title, name);
    title.parentElement.classList.toggle('long-name', name.length > 4 && !camp);
    const relation = !own && state.diplomacy?.rivals?.find(r => r.playerId === first.ownerId)?.relation;
    const scenery = first.kind === 'resource' || first.kind === 'gaia';
    const wild = scenery ? wildSubject(first, RESOURCE_ZH, tiles, state.regions, esc) : null;
    put(sub, own ? (camp?.phase === 'packed' ? CAMP_STAGE.packed : '') : OWNER[relation] ?? (first.ownerId < 0 ? wild?.label ?? '' : '他国'));
    const faction = wild?.danger ? 'faction-badge at-risk'
      : relation === 'war' ? 'faction-badge enemy' : own || relation === 'ally' ? 'faction-badge ally' : 'faction-badge';
    if (sub.className !== faction) sub.className = faction;
    const unit = first.kind === 'unit';
    const work = camp && camp.phase !== 'packed' ? workLine(CAMP_STAGE[camp.phase], camp.permille)
      : first.buildPermille != null && first.buildPermille < 1000 ? workLine('建造中', first.buildPermille) : '';
    const cityInfo = city.dossier(first, state);
    const stats = statChips(state, camp && camp.phase !== 'packing');
    const details = durability(first, scenery) + (wild?.readout ?? '') + (stats ? '<div class="sel-stat-grid">' + stats + '</div>' : '') + work;
    const workplace = own && first.kind === 'building' && first.workers;
    const keepStat = same && document.activeElement?.getAttribute('data-stat');
    const icon = portrait(first);
    let changed = putHtml(inspector, `
      <div class="sel-portrait-frame">${unit && !camp ? cameo(first.defId, icon) : icon}</div>
      <div class="sel-detail-col">${workplace ? '' : details + (unit ? '' : cityInfo)}</div>
      ${workplace ? cityInfo : unit ? unitOrder(state.inspect, cityInfo) : ''}`);
    if (workplace) changed = city.syncWorkplace(inspector, first, state, details) || changed;
    // HP and load can change under the reader's fingers. Restore only a
    // passive stat on that same unit, never a queue cancellation button.
    if (changed && keepStat) {
      inspector.querySelector(`[data-stat="${keepStat}"]`)?.focus({ preventScroll: true });
    }
  }

  // Queue progress updates in place; a job can be cancelled only through
  // an enabled action from the host, never through the age progress meter.
  function renderQueue(state) {
    const queue = state.productionQueue ?? [];
    const cancels = new Map();
    for (const a of state.actions ?? []) {
      if (!state.observing && !state.review && a.enabled && a.kind === 'cancel_train') cancels.set(a.id.slice(0, a.id.lastIndexOf('/')), a.id);
    }
    function job({ item, buildingId, index }, position) {
      const id = item.kind === 'age' ? undefined : cancels.get(`cancel/${buildingId}/${index}`);
      const name = esc(item.kind === 'age' ? `晋升 · ${ageOrder(state, item)}` : nameOf(item.id));
      const note = position ? `等候 ${position}/${queue.length - 1} · ${name}` : name;
      const attrs = id ? `type="button" data-id="${esc(id)}" data-cancel-queue-index="${index}" data-building-id="${buildingId}" data-queue-item="${esc(item.id)}" data-queue-kind="${item.kind}" aria-label="取消${name}" data-note="${note}" data-detail="点击取消此项"`
        : `tabindex="0" role="group" aria-label="${name}" data-note="${note}"`;
      const tag = id ? 'button' : position ? 'span' : 'div';
      const icon = subjectIcon(item.kind === 'tech' || item.kind === 'age' ? item.kind : 'unit', item.id);
      if (position) return `<${tag} class="queue-chip" ${attrs}>${icon}</${tag}>`;
      return `<${tag} class="queue-head" ${attrs}>
      <span class="queue-icon">${icon}</span>
      <span class="queue-body"><span class="queue-row"><b>${name}</b><span class="queue-pct"></span></span>
      <span class="queue-track"><i></i></span></span>
    </${tag}>`;
    }

    const head = queue[0];
    const current = head ? job(head, 0) : '';
    const waiting = queue.length > 1 ? `<div class="queue-rest"><small>等候 <b>${queue.length - 1}</b></small>
    <div class="queue-rank">${queue.slice(1).map((q, i) => job(q, i + 1)).join('')}</div></div>` : '';
    const owner = head?.buildingId ?? null;
    const changed = putHtml(box, current + waiting);
    if (head) {
      const done = Math.min(100, 100 * head.item.progressTicks / Math.max(1, head.item.totalTicks));
      const fill = box.querySelector('.queue-track > i');
      const scale = `scaleX(${+(done / 100).toFixed(3)})`;
      if (fill.style.transform !== scale) fill.style.transform = scale;
      put(box.querySelector('.queue-pct'), `${done < 100 ? Math.min(99, Math.round(done)) : 100}%`);
    }
    if (changed && owner !== null && owner === queueOwner && queue.length > queueSize) {
      box.querySelector('.queue-chip:last-child')?.classList.add('fresh');
    }
    queueSize = queue.length;
    queueOwner = owner;
  }

  function render(state) {
    const sel = state.selection ?? [];
    if (!sel.length && panel.hidden) return;
    const next = sel.length === 1 ? sel[0].entityId : undefined;
    const same = next === singleId;
    singleId = next;
    if (panel.hidden !== !sel.length) panel.hidden = !sel.length;
    if (!same) panel.tabIndex = singleId != null && sel[0].kind === 'unit' ? 0 : -1;
    if (sel.length < 2) roster.clear();
    if (!sel.length) {
      // Even reselecting the same building must not finish a previous press.
      if (inspector.querySelector('[data-worksite]')) putHtml(inspector, '');
      return;
    }
    // Producers and builders share the wider production desk.
    const producing = (state.actions ?? []).some(a => a.kind === 'train' || a.kind === 'research' || a.kind === 'build');
    dock.classList.toggle('production-orders', producing);
    if (sel.length === 1) {
      if (!same) revealSelection();
      inspectSubject(state, sel[0], same);
      if (state.productionQueue?.length || queueOwner !== null) renderQueue(state);
    } else {
      delete inspector.dataset.kind;
      putHtml(inspector, '');
      putHtml(box, '');
      queueOwner = null;
      // A casualty within the same squads shouldn't make the dock fade or jump.
      if (roster.render(state)) revealSelection();
    }
  }
  return { render, orders: roster.orders };
}
