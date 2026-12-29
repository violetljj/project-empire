import { workbench, productionDesk, paintQuote } from './duties.js';
import { street, markShortage } from './street.js';
import { tacticalShelf } from './tactics.js';
import { guardNames, orderKey, reading, stanceSize, stances } from './field-reading.js';
export { orderKey };

const PAGES = [
  ['eco', '经济', '经济建筑'], ['tech', '技艺', '工艺、学术与宗教建筑'], ['mil', '军事', '军事训练建筑'],
  ['def', '城防', '城防工事'], ['civ', '特色', '本国特色建筑'],
];
const pageGlyph = { eco:'ecoTab', tech:'techTab', mil:'swords', def:'garrison', civ:'councilCrown' };
const GROUP = { train: 0, draft: 0, research: 1, advance_age: 2 };
const field = {
  'relief/wood': ['wood', '应急购木', '城镇中心按当前市价买入 100 木。仅在失去伐木场后可用一次，买入后仍需选址重建。'],
  'target/attack_move': ['attackMove', '攻击移动', '向目标地点推进，沿途接敌。'],
  'target/attack_ground': ['attackGround', '轰击地面', '只有可对地开火的单位响应。左键指定地点，Esc 取消。'],
  'target/patrol': ['patrol', '巡逻', '沿途接敌，再返回出发地。只往返一次。'],
  'target/deploy_line': ['deployLine', '两点布阵', '先后点选阵线两端。交换两点可反转朝向，Esc 取消。'],
  'order/stop': ['stop', '停止', '停止当前行动，同时取消后续命令和护卫。'],
  'stance/aggressive': ['pursue', '追击', '主动追击敌人。'],
  'stance/defensive': ['shield', '防御', '迎战身边的敌人，不随全队追击。'],
  'stance/stand_ground': ['guard', '坚守', '原地交战，仍可手动调动。'],
  'stance/no_attack': ['cease', '停火', '不主动攻击。'],
  'formation/box': ['formationBox', '方阵', '护甲更厚，行军稍慢。'],
  'formation/staggered': ['formationStaggered', '散阵', '疏开间距，减轻溅射伤害。'],
  'formation/flank': ['formationFlank', '包抄阵', '行军更快，适合从侧后切入。'],
  'formation/line': ['formationLine', '横队', '横向展开，拉宽接敌正面。'],
};
export const orderGlyph = id => field[id]?.[0];
const fieldRoles = {
  manor_bill: '拦截骑兵，守住谷院和田埂，别追着远射兵跑。',
  herd_outrider: '骑马投枪，绕到侧面打完就走。训练消耗马匹。',
  ward_bow: '从后排射击，隔着前排守街巷。',
  caravan_warden: '抗箭，贴身压制远射兵，适合沿商路护送。',
  fjord_axe: '短程投斧，优先打轻甲目标。',
  cistern_guard: '长盾抗箭，站在队伍前列掩护后排。',
  sun_snare: '追猎俘获，记得把俘虏押回金字塔。',
  rail_maul: '不用武备即可出战，贴身拆除前哨。',
};
export const orderEffect = id => field[id]?.[2] ?? (id.startsWith('train/') ? fieldRoles[id.split('/')[2]] : undefined);
function group(a) {
  if (a.id.startsWith('exchange/')) return 6;
  if (a.id.startsWith('formation/')) return 5;
  if (a.kind === 'stance') return 4;
  return GROUP[a.kind] ?? 3;
}
function title(a) {
  const [verb, , side, mode] = a.id.split('/');
  if (field[a.id]) return field[a.id][1];
  if (verb === 'exchange') return (side === 'buy' ? '买' : '卖') + ({ food: '粮', wood: '木', stone: '石' }[mode] ?? mode);
  if (verb === 'redeem') return mode === 'labor' ? '劳役' : '换物资';
  const short = { hire: '雇佣', district: '征召', refit: '改装', subvert: '收买', reinforce: '补员' };
  return short[verb] ?? a.label.replace(/^(建造|训练|研究|晋升)(?=.)/, '').replace(/^设置集结点$/, '集结点');
}

// Keep one passive explanation inside the current native panel. Neither
// scrollable queue entries nor transient notes publish a new hit rectangle.
function deckNotes(dock) {
  const note = document.createElement('div');
  note.id = 'deck-note';
  note.setAttribute('role', 'tooltip');
  const line = document.createElement('strong'), detail = document.createElement('small');
  note.append(line, detail);
  let source, quietStat, quietHover, owner;
  function clear() {
    if (!source) return false;
    source.removeAttribute('aria-describedby');
    source = null;
    note.remove();
    return true;
  }
  function read(target) {
    // HP updates replace the inspector and cause a synthetic pointerover
    // at the same pixel. Esc stays in effect until the reader moves on.
    if (quietStat && target?.dataset.stat === quietStat) return;
    quietStat = null;
    if (source === target) return;
    clear();
    if (!target) return;
    source = target;
    line.textContent = source.dataset.note;
    detail.textContent = source.dataset.detail ?? '';
    source.closest('.dock-card').append(note);
    source.setAttribute('aria-describedby', note.id);
  }
  dock.addEventListener('pointerover', event => {
    const target = event.target.closest('[data-note]');
    // Esc on a keyboard-focused stat may be pressed with the pointer
    // elsewhere. A new hover should work without another round trip.
    if (!quietHover) quietStat = null;
    if (!event.buttons && !target?.contains(event.relatedTarget)) read(target);
  });
  dock.addEventListener('pointerout', event => {
    if (source?.contains(event.target) && !source.contains(event.relatedTarget)) clear();
  });
  dock.addEventListener('pointerleave', () => { quietStat = null; });
  dock.addEventListener('focusin', event => {
    if (event.target.matches(':focus-visible')) read(event.target.closest('[data-note]'));
  });
  dock.addEventListener('focusout', event => {
    if (event.relatedTarget) quietStat = null;
    if (source === event.target) clear();
  });
  addEventListener('blur', clear);
  return {
    dismiss() {
      if (source) {
        quietStat = source.dataset.stat;
        quietHover = source.matches(':hover');
      }
      return clear();
    },
    sync(id) {
      if (owner !== id) { owner = id; quietStat = null; }
      if (source && (!source.isConnected || source.closest('[hidden]'))) clear();
    },
    clear,
  };
}

// Button order belongs to the host. The DOM stays keyed by action; a price
// tick, a new stance or a shortcut change must not eat a pointer-up.
export function createOrders({ $, esc, commandIcon, subjectIcon, hudIcon, resources, pulse, refresh, layout }) {
  const panel = $('command-panel'), tabs = $('vil-build-tabs'), card = $('command-grid');
  const shelf = tacticalShelf(card, layout);
  const notes = deckNotes($('orders-dock'));
  let page = 'eco', sections = [], last, placing;
  let subject = '', duty = '', inBuild = false, autoBack = false;
  let buildPages;
  const pageOf = id => buildPages?.[id] ?? 'eco';
  function pages(actions, state) {
    buildPages = state.buildPages;
    // The centre anchor is shared by every selection, even the empty one.
    const available = new Set();
    for (const a of actions) {
      if (a.kind === 'build') available.add(pageOf(a.id.slice(6)));
    }
    if (!available.size) inBuild = autoBack = false;
    if (available.size && !available.has(page)) page = available.keys().next().value;
    const next = PAGES.filter(([id]) => available.has(id));
    tabs.toggleAttribute('hidden', subject ? !inBuild : next.length < 2);
    if (next.length !== sections.length || next.some((p, i) => p !== sections[i]) ||
        !!tabs.querySelector('[data-return-desk]') !== inBuild) {
      sections = next;
      const lead = inBuild ? '<button type="button" class="return-desk" data-return-desk>返回</button>'
        : '<span class="street-title" aria-hidden="true">建造</span>';
      tabs.innerHTML = lead + sections.map(([id, label, tip]) => `<button type="button" class="cmd-seg-btn"
        data-build-page="${id}" aria-label="${label} · ${tip}" data-note="${tip}" data-detail="B 切换分类">${hudIcon(pageGlyph[id])}<span>${label}</span></button>`).join('');
      tabs.dataset.active = '';
    }
    if (tabs.dataset.active === page) return;
    tabs.dataset.active = page;
    for (const btn of tabs.querySelectorAll('[data-build-page]')) {
      btn.setAttribute('aria-pressed', String(btn.dataset.buildPage === page));
    }
  }
  function switchPage(next) {
    if (next && next !== page) { page = next; refresh(); }
  }
  function showBuild(open, keyboard) {
    inBuild = open;
    autoBack = false;
    refresh();
    if (keyboard) {
      const target = open ? tabs.querySelector('[aria-pressed=true]') : card.querySelector('[data-duty="build"]');
      target?.focus({ preventScroll: true });
    }
  }
  tabs.addEventListener('click', e => {
    if (e.target.closest('[data-return-desk]')) showBuild(false, e.detail === 0);
    else switchPage(e.target.closest('[data-build-page]')?.dataset.buildPage);
  });
  card.addEventListener('click', e => {
    const next = e.target.closest('[data-duty]')?.dataset.duty;
    if (!next || duty === next) return;
    if (next === 'build') return showBuild(true, e.detail === 0);
    duty = next;
    refresh();
    if (!e.detail) card.querySelector('.work-pages [aria-pressed=true]')?.focus({ preventScroll: true });
  });
  function cycle() {
    if (subject && !inBuild && sections.length) return showBuild(true, false);
    if (sections.length < 2) return;
    switchPage(sections[(sections.findIndex(([id]) => id === page) + 1) % sections.length][0]);
  }
  function paintPlacement() {
    for (const btn of card.querySelectorAll('.build-site')) {
      btn.setAttribute('aria-pressed', String(btn.dataset.id === 'build/' + placing));
    }
  }
  function placement(id) {
    // Moving the same footprint across a boundary only changes its warning.
    if (placing === id) return;
    placing = id;
    // A building shortcut can start a placement without opening the street.
    // Only return automatically if it was the shortcut that opened it.
    if (id && sections.some(([key]) => key === pageOf(id))) {
      if (subject && !inBuild) inBuild = autoBack = true;
      page = pageOf(id);
      refresh();
    } else if (!id && autoBack) showBuild(false, false);
    paintPlacement();
  }

  function tile(a) {
    const key = a.age ? 'data-age-open aria-controls="age-chooser"' : `data-id="${esc(a.id)}"`;
    const icon = a.age ? subjectIcon('age', a.target) : commandIcon(a);
    return `<button type="button" class="cmd-btn${a.age && !$('age-chooser').hidden ? ' active' : ''}"
      ${key} aria-label="${esc(a.label)}"><span class="cmd-icon-frame">${icon}</span>
      <span class="cmd-btn-title">${esc(title(a))}</span></button>`;
  }
  function switcher(id, label, actions) {
    const key = id === 4 ? 'stances' : 'formations';
    return `<div class="order-band tactics" data-group="${id}">
      <button type="button" class="order-pick" aria-controls="${key}" aria-expanded="false">
        <span class="cmd-icon-frame"></span>
        <span class="pick-label"><span class="cmd-btn-title"></span>
          <svg class="order-cue" aria-hidden="true" viewBox="0 0 20 12">
            <path d="M2 10 10 2 18 10" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </span>
      </button>
      <div class="order-fan hit" id="${key}" role="group" aria-label="${label}" hidden>
        ${actions.map(tile).join('')}
      </div>
    </div>`;
  }
  function readSwitch(band) {
    const pick = band.querySelector('.order-pick');
    const selected = band.querySelector('[aria-pressed=true]');
    const mixed = !selected && band.querySelector('.cmd-btn:not([aria-disabled=true])');
    const kind = selected?.dataset.id ?? (mixed ? 'mixed' : 'locked');
    if (pick.dataset.current === kind) return;
    pick.dataset.current = kind;
    // Reuse the same engraving at both sizes. Do not invent a current
    // stance when the selected regiments have different orders.
    const holder = pick.querySelector('.cmd-icon-frame');
    if (selected) holder.replaceChildren(selected.querySelector('.cmd-icon-frame').firstElementChild.cloneNode(true));
    else if (mixed) holder.innerHTML = hudIcon(band.dataset.group === '4' ? 'mixedStances' : 'mixedRanks');
    else holder.textContent = '—';
    const group = band.querySelector('.order-fan').getAttribute('aria-label');
    const label = selected?.querySelector('.cmd-btn-title').textContent ?? (mixed ? `${group}不一` : group);
    pick.querySelector('.cmd-btn-title').textContent = label;
    pick.setAttribute('aria-label', `${group}：${label}`);
  }
  function deck(sites, tiles, state, plan) {
    shelf.close();
    panel.hidden = !(sites.length || tiles.length || plan?.canBuild);
    const fielded = tiles.some(a => group(a) === 4);
    // A single fieldwork belongs with the orders, not on its own street.
    const inline = fielded && sites.length === 1 && tabs.hidden;
    panel.classList.toggle('settlement', !!sites.length && !inline);
    panel.classList.toggle('fielded', fielded);
    panel.classList.toggle('stacked', !!sites.length && !!tiles.length && !inline);
    if (plan) {
      card.innerHTML = productionDesk(plan, { tile, hudIcon, resources, esc });
      layout();
      return;
    }
    const bands = [];
    for (const a of tiles) {
      const id = group(a);
      if (bands.at(-1)?.id !== id) bands.push({ id, actions: [] });
      bands.at(-1).actions.push(a);
    }
    const row = ({ id, actions }) => {
      const heading = { 0: '征募', 1: '研究', 2: '晋升', 3: '指令', 4: '交战姿态', 5: '阵型', 6: '交易' }[id];
      if (id === 4 || id === 5) return switcher(id, id === 4 ? '姿态' : heading, actions);
      return `<div role="group" class="order-band" aria-label="${heading}" data-group="${id}">${actions.map(tile).join('')}</div>`;
    };
    const orders = bands.map((band, i) => {
      if (band.id === 4 && bands[i + 1]?.id === 5) {
        return `<div class="tactical-pair">${row(band)}${row(bands[i + 1])}</div>`;
      }
      return band.id === 5 && bands[i - 1]?.id === 4 ? '' : row(band);
    }).join('');
    const works = street(sites, state, esc, inline ? title(sites[0]) : '');
    card.innerHTML = (inline ? '' : works) + (orders ? `<div class="command-ranks">${inline ? works : ''}${orders}</div>` : '');
    if (sites.length) paintPlacement();
    layout();
  }
  function update(actions, age, state) {
    const selected = state.selection ?? [];
    const next = selected.length && selected.every(item => item.kind === 'building')
      ? selected.map(item => item.entityId).join('/') : '';
    if (next !== subject) {
      subject = next;
      duty = '';
      inBuild = autoBack = false;
    }
    pages(actions, state);
    const working = subject && !inBuild;
    const sites = [], tiles = [];
    for (const a of actions) {
      if (a.kind === 'build') {
        if (!working && pageOf(a.id.slice(6)) === page) sites.push(a);
      } else if (!inBuild && a.kind !== 'advance_age') tiles.push(a);
    }
    if (age && !inBuild) tiles.push({ age: true, kind: 'advance_age', ...age });
    tiles.sort((a, b) => group(a) - group(b));
    const plan = working ? workbench(tiles, duty, sections.length > 0) : null;
    if (plan) duty = plan.key;
    const items = plan ? plan.items : sites.concat(tiles);
    const replaced = !last || last.subject !== subject || last.layout !== plan?.layout ||
      last.civ !== state.civId || last.age !== state.age || last.items.length !== items.length
      || items.some((a, i) => {
        const old = last.items[i];
        return old.id !== a.id || old.kind !== a.kind || old.target !== a.target || old.age !== a.age;
      });
    if (replaced) {
      // Layout is immediate. Only the drawn symbols settle on a page change,
      // never on a live reprice, cooldown or queue edit within the same page.
      const leaf = plan?.key ?? (sites.length ? 'build/' + page : 'orders');
      panel.classList.toggle('turning', !!last && last.leaf !== leaf);
      deck(sites, tiles, state, plan);
      last = { subject, leaf, layout: plan?.layout, items: [], civ: state.civId, age: state.age, buttons: card.querySelectorAll('.build-site, .cmd-btn'),
        switches: card.querySelectorAll('.tactics') };
    }
    // A whole read-only group is disabled. A single disabled choice among
    // active siblings is what this entire selection is already doing.
    const choices = new Set(tiles.filter(a => a.enabled).map(group));
    let changed = replaced;
    const counts = stances(reading.field.counts);
    items.forEach((a, i) => {
      const old = last.items[i], button = last.buttons[i];
      if (a.kind === 'build') markShortage(button, a, state.resources, hudIcon);
      if (button.matches('.quote')) paintQuote(button, a, state.marketBid, pulse);
      else if (old && old.label !== a.label) {
        button.setAttribute('aria-label', a.label);
        const caption = button.querySelector('.cmd-btn-title');
        if (caption) caption.textContent = title(a);
      }
      if (!old || old.enabled !== a.enabled || old.hotkey !== a.hotkey) {
        if (a.enabled) button.removeAttribute('aria-disabled');
        else button.setAttribute('aria-disabled', 'true');
        if (a.enabled && a.hotkey) button.setAttribute('aria-keyshortcuts', a.hotkey);
        else button.removeAttribute('aria-keyshortcuts');
      }
      const g = group(a);
      if (a.id === 'target/patrol' || a.id === 'order/stop') {
        if (a.enabled) button.setAttribute('aria-keyshortcuts', orderKey(a));
        else button.removeAttribute('aria-keyshortcuts');
      }
      if (g === 4) {
        // A change in membership need not replace the deck or the focused button.
        const n = counts.length > 1 ? stanceSize(a.id, reading.field.counts) : 0;
        const caption = button.querySelector('.cmd-btn-title');
        if (!n) caption.removeAttribute('data-members');
        else if (caption.dataset.members !== String(n)) caption.dataset.members = n;
        const name = n ? a.label + '，当前 ' + n + ' 人' : a.label;
        if (button.getAttribute('aria-label') !== name) button.setAttribute('aria-label', name);
      }
      if (g === 4 || g === 5) {
        const pressed = String(!a.enabled && choices.has(g));
        if (button.getAttribute('aria-pressed') !== pressed) {
          changed = true;
          button.setAttribute('aria-pressed', pressed);
        }
      }
    });
    if (changed) last.switches.forEach(readSwitch);
    const pick = card.querySelector('[data-group="4"] .order-pick');
    if (pick) {
      const hold = counts.length > 1 ? 'D 统一坚守' : reading.field.counts?.[0] ? 'D 切换追击' : 'D 坚守';
      const stops = guardNames(reading.field);
      const note = [counts.length ? counts.join(' · ') + ' · ' + hold : '',
        stops.length ? '守商：' + stops.join('、') : ''].filter(Boolean).join('；');
      if (note) pick.setAttribute('aria-label', '姿态：' + note);
      else pick.setAttribute('aria-label', '姿态：' + pick.querySelector('.cmd-btn-title').textContent);
    }
    notes.sync(selected.length === 1 ? selected[0].entityId : null);
    last.items = items;
    return replaced;
  }
  function reset() {
    shelf.close();
    notes.clear();
    subject = duty = '';
    last = placing = undefined;
    inBuild = autoBack = false;
  }
  return { update, cycle, placement, reset, dismissFan: () => shelf.dismiss() || notes.dismiss(),
    revealSubject() { if (inBuild) showBuild(false, false); } };
}
