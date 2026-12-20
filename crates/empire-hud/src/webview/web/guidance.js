import { facade } from './facades.js';
import { hegemonyClocks } from './hegemony.js';
import { marchTracker, openingPlan, placementPlan } from './lesson-plan.js';

// Resolve each signpost against the actual command desk. The player may
// change tabs, select a building, or use a shortcut while the clock is paused.
function route(action, state) {
  if (action.kind === 'workplace') {
    return { tile: document.querySelector('#sel-inspector [data-id="' + CSS.escape(action.id) + '"]') };
  }
  const card = document.getElementById('command-grid');
  const tile = card.querySelector('[data-id="' + CSS.escape(action.id) + '"]');
  if (tile) return { tile };
  if (action.kind === 'build') {
    const page = state.buildPages?.[action.id.slice(6)] ?? 'eco';
    const tile = card.querySelector('[data-duty="build"]')
      ?? document.querySelector('#vil-build-tabs:not([hidden]) [data-build-page="' + CSS.escape(page) + '"]');
    if (tile) return { tile, label: tile.dataset.duty ? '建造' : tile.textContent };
  }
  if (action.kind === 'train') {
    const tile = document.querySelector('#vil-build-tabs:not([hidden]) [data-return-desk]')
      ?? card.querySelector('[data-duty="recruit"]');
    if (tile) return { tile, label: tile.textContent };
  }
  return {};
}

function retreatPlan(state) {
  const wavering = state.regiments?.find(r => ['routing', 'withdrawing', 'wavering'].includes(r.state)
    && state.selection.some(s => s.ownerId === state.playerId && s.regimentId === r.id));
  if (wavering) return wavering.state === 'routing'
    ? { title: '引导溃兵撤离', text: '溃退的部队暂时无法进攻。右键点己方防线后的空地，指定撤离方向。' }
    : { title: '拉开距离再接战', text: '右键点远离敌军的空地，让部队后撤。原地反复下令不能稳住阵脚。' };
  if (state.engagementForecast?.verdict === 'disadvantage') return {
    title: '避开不利交战', text: '看下方交战预判。可以换兵种，或右键点身后空地先撤回，等援军赶到。',
  };
}

function housePlan(state, item) {
  const needs = item.unmetNeeds ?? [];
  const home = { building: item.defId, open: 'ledger', label: '查看晋升',
    note: item.capacity != null ? '住户 ' + (item.residents ?? 0) + ' / ' + item.capacity : '' };
  if (needs.includes('food')) return { ...home, title: '给这户补粮',
    text: '先检查产粮工场的人手，再看送货道路是否畅通。只增加房屋不能解决缺粮。' };
  if (needs.includes('protection')) return { ...home, title: '补上住宅防护',
    text: '检查房屋和城防的距离。在附近修建哨站、塔楼或城墙可以提供防护。' };
  if (needs.includes('market')) {
    const action = state.actions.find(a => a.id === 'build/market' && a.enabled);
    return { ...home, action, title: '这户离市场太远', text: action ? '在房屋附近选址，给商车留出通路。'
      : '先给商车留出通路。等市场可建时，在这户附近选址。' };
  }
  return { ...home, title: item.residents ? '住户需求已满足' : '等待居民迁入',
    text: '迁入需要空床、人口名额和用工需求。想吸引居民搬来，可以在附近增开工位。' };
}

export function fieldPlan(state, advice) {
  const item = state.selection.length === 1 && state.selection[0];
  const ours = item && item.ownerId === state.playerId;
  const race = hegemonyClocks(state).find(c => c.relation === 'enemy');
  if (race) return { title: race.route === 'economy' ? '打断敌方商路' : '争回控制区',
    text: race.route === 'economy' ? '敌方经济称霸已开始计时。截击商车，或压低对方库存。'
      : '对方正在争取外交胜利。派部队驻守争夺中的地区，赶走守军。',
    target: 'hegemony-chip', open: 'victory', label: '查看倒计时' };
  const retreat = retreatPlan(state);
  if (retreat) return retreat;
  if (ours && item.buildPermille != null) return {
    title: '查看施工进度', text: '建筑完工后再选中它，就能管理生产或查看住户。',
    note: '施工 ' + Math.floor(item.buildPermille / 10) + '%', building: item.defId,
  };
  if (ours && item.houseTier != null) return housePlan(state, item);
  if (ours && item.workers && advice.action?.kind !== 'workplace' && !item.stopReason) return {
    title: '安排工人', building: item.defId, text: '点工位旁的「＋」「−」调整人数。选「优先」可以从别处调人。',
    note: '已上工 ' + item.workers.assigned + ' / ' + item.workers.slots,
  };
  if (ours && item.residentState) return {
    title: '居民可以自动上工', text: '不用逐个安排工作。想临时补资源，选中居民后右键点树木、果丛或矿脉。',
    note: 'Alt + 拖框优先选居民 · H 回城',
  };
  if (state.actions.some(a => a.id === 'target/attack_move') && !state.selection.some(s => s.residentState)) return {
    title: '调动军队', text: '右键空地移动，右键敌人攻击。按 A 再左键点地面，部队会沿途接敌。',
    note: 'Ctrl + 1 编队 · 双按 1 定位', open: 'victory', label: '查看霸业',
  };
  if (ours && item.kind === 'building' && state.actions.some(a => a.id.startsWith('exchange/'))) return {
    title: '在市场调剂库存', text: '悬停查看一手的净收支。买入要花黄金，卖出会扣除对应物资。',
    note: '成交以实际下令时的报价为准。', building: item.defId,
  };
  if (ours && item.kind === 'building' && state.productionQueue?.some(q => q.item.kind === 'unit')) return {
    title: '新兵训练中', text: '查看左下方队列。等新兵出营后，拖框选中他们，右键点空地出发。',
    building: item.defId, note: '不必重复下令，切换选择不影响训练。',
  };
  if (ours && item.kind === 'building' && state.actions.some(a => a.kind === 'train')) return {
    title: '从这里征募', text: '悬停查看费用，再点击兵种加入队列。选中部队后，用右键下令。',
    note: '训练进度显示在左下角。', building: item.defId,
  };
  const action = advice.site ? state.actions.find(a => a.enabled && a.id === 'build/' + advice.site) : advice.action;
  return { ...advice, action, note: advice.short ?? advice.note,
    building: action?.kind === 'build' ? action.id.slice(6) : null };
}

export function createGuidance({ $, put, putHtml, send, session, city, hudIcon, chooseAdvancement }) {
  const box = $('field-guide'), help = $('help-guide'), body = $('guide-body');
  const guide = $('advisor-guide'), fold = $('guide-fold'), track = $('guide-track'), control = $('guide-switch');
  const focus = $('guide-focus'), age = $('guide-age'), victory = $('guide-victory');
  const march = marchTracker();
  let state, pending, lesson, tool, current, lit, marched, finished;
  const preference = 'empire.fieldGuide.enabled';
  let enabled = false, practiceGame = false;
  try { enabled = localStorage.getItem(preference) === '1'; } catch { /* per-match only */ }
  const openers = { home: 'btn-center-tc', ledger: 'age-line', victory: 'hegemony-chip',
    alarm: 'btn-under-attack', deputy: 'deputy-chip', realm: 'realm-chip' };
  track.innerHTML = '<i></i>'.repeat(7);

  function toggle(value) {
    enabled = value;
    if (!practiceGame) {
      try { localStorage.setItem(preference, enabled ? '1' : '0'); } catch { /* storage unavailable */ }
    }
    body.hidden = false;
    fold.setAttribute('aria-expanded', 'true');
    city.endPeek();
    draw();
  }
  help.addEventListener('click', () => {
    toggle(!enabled);
    session.shortcut('help');
  });
  control.addEventListener('click', () => toggle(!enabled));
  fold.addEventListener('click', () => {
    body.hidden = !body.hidden;
    fold.setAttribute('aria-expanded', String(!body.hidden));
    draw();
  });
  age.addEventListener('click', () => $('age-line').click());
  victory.addEventListener('click', () => $('hegemony-chip').click());
  focus.addEventListener('click', () => {
    const { point, open } = current;
    if (point) send({ type: 'jump', x: point[0], y: point[1] });
    else if (open === 'chooser') chooseAdvancement();
    else if (open) $(openers[open]).click();
  });
  $('hegemony-chip').addEventListener('click', () => {
    if (current?.step !== 7 || !enabled || $('hegemony-ledger').hidden) return;
    finished = true;
    session.toast('入门完成 · 继续经营、练兵或争夺地区');
    draw();
  });

  function highlight(tile) {
    if (lit === tile) return;
    lit?.classList.remove('guide-target');
    tile?.classList.add('guide-target');
    lit = tile;
  }

  function plan() {
    const c = state.residentCounts;
    const alarm = !$('btn-under-attack').hidden;
    if (alarm || c.sheltered) {
      // A skirmish outside town need not have interrupted any work. Never
      // tell a routed regiment to counterattack just because the alert is live.
      const response = retreatPlan(state) ?? (c.sheltered
        ? { title: '先守住居民', text: '居民会自动避难。拖框选军队，右键点敌人迎击。敌人撤走后再检查工场是否复工。' }
        : { title: '查看遇袭位置', text: '定位战线，拖框选援军，右键点敌人支援。敌人太多时，先退到己方防线。' });
      return { ...response, target: alarm ? 'btn-under-attack' : null,
        note: c.sheltered ? c.sheltered + ' 人正在避难' : '连续点「遇袭」切换战线',
        open: alarm ? 'alarm' : 'home', label: alarm ? '定位战线' : '回城查看' };
    }
    if (tool?.building) return placementPlan(state, tool);
    if ((state.delegation?.economy || state.delegation?.military) && (!state.selection.length || (lesson && !finished))) return {
      title: '副官正在协助', text: '副官会替你下令。想亲自练习，可以在副官面板收回分工。',
      open: 'deputy', label: '调整分工', target: 'deputy-chip',
    };
    return lesson && !finished ? openingPlan(state, lesson, marched) : fieldPlan(state, city.advice);
  }

  function draw() {
    if (!state) return;
    const available = !guide.hidden && !!state.residentCounts && !state.observing;
    help.toggleAttribute('hidden', !available);
    control.toggleAttribute('hidden', !available);
    if (control.getAttribute('aria-checked') !== String(enabled)) control.setAttribute('aria-checked', String(enabled));
    put(help, enabled ? '关闭局内引导' : '开启局内引导');
    const active = available && !!enabled;
    guide.classList.toggle('coaching', active);
    box.toggleAttribute('hidden', !active);
    if (!active) return highlight(null);
    current = plan();
    const { title, text, step, action, target, building, note, open, point, receipt } = current;
    const practice = lesson && !finished;
    put($('guide-caption'), body.hidden ? title : step ? '隘口立城　' + step + ' / 7' : practice ? '隘口立城' : '局内引导');
    if (body.hidden) return highlight(null);
    track.toggleAttribute('hidden', !step);
    if (step && track.dataset.step !== String(step)) {
      track.dataset.step = step;
      Array.from(track.children).forEach((bar, i) => bar.className = i + 1 < step ? 'done' : i + 1 === step ? 'now' : '');
    }
    const art = building && facade(building, state.civId, state.age);
    putHtml($('guide-mark'), art || hudIcon(step === 7 ? 'councilCrown' : step >= 5 ? 'swords' : 'advisor'));
    put($('guide-title'), title);
    const { tile, label } = action ? route(action, state) : {};
    const button = target && ($(target) ?? $('res-' + target)?.closest('.resource'));
    highlight(tile ?? button);
    const verb = action?.kind === 'build' ? '点下方高亮的「' + action.label.replace(/^建造/, '') + '」。'
      : action?.kind === 'workplace' ? '点左下方高亮处' + current.label + '。' : '';
    const direct = label ? '先点下方「' + label + '」。' : tile ? verb : '';
    put($('guide-direction'), direct + text);
    const extra = state.paused ? ($('speed-group').dataset.room === 'guest' ? '已暂停 · 等待房主继续' : '已暂停 · 按 P 继续')
      : [receipt, note].filter(Boolean).join('　');
    $('guide-why').toggleAttribute('hidden', !extra);
    if (extra) put($('guide-why'), extra);
    focus.toggleAttribute('hidden', !point && (!open || (open !== 'chooser' && ($(openers[open])?.hidden || $(openers[open])?.disabled))));
    if (!focus.hidden) put(focus, current.label);
    age.toggleAttribute('hidden', !!practice || open === 'ledger' || $('age-line').disabled);
    victory.toggleAttribute('hidden', !!practice || open === 'victory' || $('hegemony-chip').hidden);
  }

  return {
    sample(next) { pending = next; },
    tool(next) { tool = next; draw(); },
    refresh() { if (enabled) draw(); },
    render(next, reset) {
      if (reset) {
        finished = false;
        if (state) tool = null;
      }
      state = next;
      lesson = pending?.tick === state.tick && pending.playerId === state.playerId ? pending : null;
      pending = null;
      if (!practiceGame && lesson) { practiceGame = true; enabled = true; }
      marched = march(lesson?.soldier, reset);
      draw();
    },
  };
}
