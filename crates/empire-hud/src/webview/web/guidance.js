import { ageOrder } from './court.js';
import { hegemonyClocks } from './hegemony.js';
import { ticksPerSecond } from './race-reading.js';
import { marchTracker, openingPlan, placementPlan } from './lesson-plan.js';
import { createExpedition } from './lesson-road.js';
import { household, postFor, postStatus, selectedRoute } from './city-facts.js';
import { marketPlan, siteImpact } from './city-streets.js';
import { firstReturnTracker, hunterRecruitment } from './realm-start.js';
import { lessonScene, miniature, siteProgress } from './first-light.js';

// Resolve each signpost against the actual command desk. The player may
// change tabs, select a building, or use a shortcut while the clock is paused.
function route(action, state) {
  if (action.kind === 'workplace') {
    return { tile: document.querySelector('#sel-inspector [data-id="' + CSS.escape(action.id) + '"]') };
  }
  const card = document.getElementById('command-grid');
  const tile = card.querySelector('[data-id="' + CSS.escape(action.id) + '"]');
  if (tile) return { tile };
  if (action.id === 'relief/wood' || action.id.startsWith('exchange/')) {
    const tile = document.querySelector('#vil-build-tabs:not([hidden]) [data-return-desk]')
      ?? card.querySelector('[data-duty="trade"]');
    if (tile) return { tile, label: tile.textContent };
  }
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
  if (!item.residents && item.capacity) {
    const room = household(state, item);
    return { ...home, title: room.short, text: room.text };
  }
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

export function fieldPlan(state, advice, cartStay = 0, homeKey = 'H') {
  const item = state.selection.length === 1 && state.selection[0];
  const ours = item && item.ownerId === state.playerId;
  const race = hegemonyClocks(state).find(c => c.relation === 'enemy');
  if (race?.route === 'battle') return { title: '打断战场征服',
    text: '对方已凭战功和旗权进入倒计时。夺旗追平，或让对方跌破旗权线，计时就会清零。',
    target: 'hegemony-chip', open: 'victory', label: '查看争夺点' };
  if (race) return { title: race.route === 'economy' ? '打断敌方商路' : '争回控制区',
    text: race.route === 'economy' ? '敌方经济称霸已开始计时。截击商车，或压低对方库存。'
      : '对手正累计控地时间。收复失地或夺旗，留下守军保住旗权。追平可让对手进度回退。',
    target: 'hegemony-chip', open: 'victory', label: '查看倒计时' };
  const retreat = retreatPlan(state);
  if (retreat) return retreat;
  if (ours && item.buildPermille != null) {
    const progress = item.buildPermille > 0 ? Math.min(99, Math.max(1, Math.round(item.buildPermille / 10))) : 0;
    return {
      title: '查看施工进度', text: '建筑完工后再选中它，就能管理生产或查看住户。',
      note: '施工 ' + progress + '%', progress, sketch: 'work', building: item.defId,
    };
  }
  if (advice?.key === 'rebuild') return advice;
  if (ours && advice?.templeId != null && advice.templeId === item.entityId) return advice;
  const head = state.productionQueue?.[0];
  if (ours && item.kind === 'building' && head?.buildingId === item.entityId && head?.item.kind === 'age') return {
    title: '晋升中 · ' + ageOrder(state, head.item), text: '切换选择不影响晋升进度。', building: item.defId,
  };
  const market = marketPlan(state, cartStay);
  if (market) return market;
  if (ours && item.houseTier != null) return housePlan(state, item);
  if (ours && item.workers && advice.action?.kind !== 'workplace') {
    const status = postStatus(postFor(state, item.entityId), state);
    if (status) return { title: status.title, text: status.text, note: status.short, building: item.defId };
  }
  if (ours && item.workers && advice.action?.kind !== 'workplace' && !item.stopReason) return {
    title: '安排工人', building: item.defId, text: '点工位旁的「＋」「−」调整人数。选「优先」可以从别处调人。',
    note: '已上工 ' + item.workers.assigned + ' / ' + item.workers.slots,
  };
  if (ours && item.residentState) return selectedRoute(state) ?? {
    title: '居民可以自动上工', text: '选中工场，点「＋」增开工位。急需某种物资，可把对应工场设为「优先」。',
    note: 'Alt + 拖框优先选居民 · ' + homeKey + ' 回城',
  };
  if (state.actions.some(a => a.id === 'target/attack_move') && !state.selection.some(s => s.residentState)) return {
    title: '调动军队', sketch: 'move', text: '右键空地移动，右键敌人攻击。按 A 再左键点地面，部队会沿途接敌。',
    note: 'Ctrl + 1 编队 · 双按 1 定位', open: 'victory', label: '查看霸业',
  };
  if (ours && item.kind === 'building' && state.actions.some(a => a.id.startsWith('exchange/'))) return {
    title: '在市场调剂库存', text: '现货只改变库存，不算跑商。征募商车，再右键点商驿往返。',
    note: '成交以实际下令时的报价为准。', building: item.defId,
  };
  if (ours && item.kind === 'building' && state.productionQueue?.some(q => q.item.kind === 'unit')) return {
    title: '新兵训练中', text: '查看左下方队列。等新兵出营后，拖框选中他们，右键点空地出发。',
    building: item.defId, note: '不必重复下令，切换选择不影响训练。',
  };
  if (ours && item.kind === 'building' && state.actions.some(a => a.kind === 'train')) {
    const hunt = hunterRecruitment(state);
    return hunt ? { ...hunt, building: item.defId } : {
      title: '从这里征募', text: '悬停查看费用，再点击兵种加入队列。选中部队后，用右键下令。',
      note: '训练进度显示在左下角。', building: item.defId,
    };
  }
  const action = advice.site ? state.actions.find(a => a.enabled && a.id === 'build/' + advice.site) : advice.action;
  return { ...advice, action, note: advice.short ?? advice.note,
    building: action?.kind === 'build' ? action.id.slice(6) : null };
}

export function createGuidance({ $, put, putHtml, send, session, city, hudIcon, chooseAdvancement }) {
  const box = $('field-guide'), help = $('help-guide'), body = $('guide-body');
  const guide = $('advisor-guide'), fold = $('guide-fold'), track = $('guide-track'), control = $('guide-switch');
  const focus = $('guide-focus'), age = $('guide-age'), victory = $('guide-victory');
  const branch = $('guide-path'), skip = $('guide-skip');
  const impact = document.createElement('p');
  impact.className = 'site-impact';
  impact.hidden = true;
  guide.append(impact);
  const progress = body.querySelector('.guide-progress'), cost = body.querySelector('.guide-price');
  const story = body.querySelector('.guide-miniature'), more = $('guide-more');
  const forward = '<svg class="hud-svg" viewBox="0 0 24 24" aria-hidden="true" fill="currentColor"><path d="M4 4L16 12L4 20ZM18 4H20V20H18Z"/></svg>';
  function symbol(button, image, label) {
    putHtml(button, image);
    if (button.title === label) return;
    button.title = label;
    button.setAttribute('aria-label',label);
  }
  control.insertAdjacentHTML('afterbegin',hudIcon('advisor'));
  symbol(more,hudIcon('helpBar'),'查看这一步');
  symbol(age,hudIcon('ageUp'),'晋升');
  symbol(victory,hudIcon('councilCrown'),'霸业');
  let cut, detailKey, explain = false;
  more.addEventListener('click', () => { explain = !explain; draw(); });
  const march = marchTracker(), expedition = createExpedition();
  const firstReturn = firstReturnTracker();
  let state, pending, lesson, tool, current, lit, marched, finished;
  const preference = 'empire.fieldGuide.enabled';
  let enabled = false, practiceGame = false;
  try {
    const saved = localStorage.getItem(preference);
    enabled = saved === '1';
    control.toggleAttribute('data-intro', saved === null);
  } catch { /* per-match only */ }
  const openers = { home: 'btn-center-tc', ledger: 'age-line', victory: 'hegemony-chip',
    alarm: 'btn-under-attack', deputy: 'deputy-chip', realm: 'realm-chip' };

  function toggle(value) {
    enabled = value;
    control.removeAttribute('data-intro');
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
    if (!current || focus.hidden || !enabled) return;
    const { point, open } = current;
    if (point) send({ type: 'jump', x: point[0], y: point[1] });
    else if (open === 'chooser') chooseAdvancement();
    else if (open) $(openers[open]).click();
  });
  branch.addEventListener('click', () => {
    if (!current?.branch || !lesson || branch.hidden) return;
    expedition.choose(current.branch === 'trade' ? 'flag' : 'trade', state);
    expedition.sample(state, lesson);
    draw();
  });
  skip.addEventListener('click', () => {
    if (!lesson || skip.hidden || !enabled) return;
    if (!finished) {
      finished = true;
      expedition.choose('flag', state);
      expedition.sample(state, lesson);
    } else {
      expedition.choose('skip', state);
      session.toast(current.done ? '练习完成 · 继续这场对战' : '已跳过练习 · 继续这场对战');
    }
    draw();
  });
  $('hegemony-chip').addEventListener('click', () => {
    if (current?.step !== 7 || !enabled || $('hegemony-ledger').hidden) return;
    finished = true;
    expedition.choose('flag', state);
    expedition.sample(state, lesson);
    session.toast('立城完成 · 接下来可选争旗或通商');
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
        ? { title: '先守住居民', text: '居民会自动避难。框选军队，右键点敌人迎击。战后检查复工。' }
        : { title: '查看遇袭位置', text: '框选援军，右键点敌人。若寡不敌众，先退回防线。' });
      return { ...response, target: alarm ? 'btn-under-attack' : null,
        note: c.sheltered ? c.sheltered + ' 人正在避难' : '连续点「遇袭」切换战线',
        open: alarm ? 'alarm' : 'home', label: alarm ? '定位战线' : '回城查看' };
    }
    if (tool?.building) return placementPlan(state, tool, finished ? null : lesson);
    if ((state.delegation?.economy || state.delegation?.military) && (!state.selection.length || (lesson && !finished))) return {
      title: '副官正在协助', text: '副官会替你下令。想亲自练习，可收回分工。',
      open: 'deputy', label: '调整分工', target: 'deputy-chip',
    };
    if (lesson && !finished) {
      const next = openingPlan(state, lesson, marched);
      const relief = city.recovery?.find(item => item.highlight);
      if (relief) return { ...relief, step: next.step };
      // If the disabled order itself explains the supply problem keep the
      // price, location and lesson together. The register still lists damage.
      if (!city.recovery?.length || next.target === 'wood' || state.selection.length) return next;
    }
    if (!state.selection.length && city.recovery?.length && city.advice?.templeId == null
      && !hegemonyClocks(state).some(c => c.relation === 'enemy')) {
      const first = city.recovery[0];
      return { ...first, note: city.recovery.length > 1 ? '另有 ' + (city.recovery.length - 1) + ' 处待复工' : '城内待复工' };
    }
    const regular = fieldPlan(state, city.advice, city.cartStay, session.label('focus_town'));
    const pressing = hegemonyClocks(state).some(c => c.relation === 'enemy'
      && c.left <= 90 * ticksPerSecond(state));
    if (pressing || retreatPlan(state)) return regular;
    if (lesson && expedition.active) return expedition.plan(state, lesson, city.cartStay);
    if (marched && state.actions.some(a => a.id === 'target/attack_move')) {
      return expedition.objective(state, lesson) ?? {
        ...regular, title: '选择下一处战线',
        text: '查看已知地区。守住正在争夺的旗位，或派一小队往雾边探路。', note: '',
      };
    }
    return regular;
  }

  function draw() {
    if (!state) return;
    guide.classList.toggle('on-trial', !!state.trial);
    const available = !state.trial && !guide.hidden && !!state.residentCounts && !state.observing;
    help.toggleAttribute('hidden', !available);
    control.toggleAttribute('hidden', !available);
    if (control.getAttribute('aria-checked') !== String(enabled)) control.setAttribute('aria-checked', String(enabled));
    put(help, enabled ? '关闭局内引导' : '开启局内引导');
    const active = available && !!enabled;
    const preview = !active && available && tool?.building && siteImpact(state, tool);
    impact.toggleAttribute('hidden', !preview);
    if (preview) put(impact, preview);
    guide.classList.toggle('coaching', active);
    box.toggleAttribute('hidden', !active);
    if (!active) return highlight(null);
    current = plan();
    const { title, text, step, action, target, building, note, open, point, receipt } = current;
    const practice = lesson && (!finished || expedition.active);
    guide.classList.toggle('practice', !!practice);
    const chapter = current.chapter;
    const stage = step ?? (chapter && current.part);
    const count = chapter ? 3 : 7;
    const key = [chapter,current.branch,stage,title].join('/');
    if (detailKey !== key) { detailKey = key; explain = false; }
    put($('guide-caption'),stage ? stage + ' / ' + count : '');
    put($('guide-title'),title);
    $('guide-title').hidden = !body.hidden && !!current.trip && !explain;
    fold.title = title;
    more.setAttribute('aria-expanded',String(explain));
    if (body.hidden) return highlight(null);
    body.toggleAttribute('data-advance', open === 'chooser' || !!current.ageGoal);
    body.toggleAttribute('data-first-gain', !!current.firstGain);
    track.toggleAttribute('hidden', !stage);
    const sites = chapter ? [] : siteProgress(lesson);
    const routeKey = chapter ? current.branch : 'opening';
    const meter = current.meter ?? current.progress;
    const phase = [routeKey, stage, current.done, meter, ...sites].join('/');
    if (stage && track.dataset.step !== phase) {
      track.dataset.step = phase;
      if (track.dataset.route !== routeKey) {
        track.dataset.route = routeKey;
        putHtml(track, '<i></i>'.repeat(count));
      }
      Array.from(track.children).forEach((bar, i) => {
        const complete = i < sites.length ? sites[i] === 100 : i + 1 < stage;
        bar.className = current.done || complete ? 'done' : i + 1 === stage ? 'now' : '';
        const percent = sites[i] ?? (i + 1 === stage ? meter : null);
        const measuring = Number.isFinite(percent) && percent >= 0 && !complete && !current.done;
        bar.toggleAttribute('data-work', measuring);
        if (measuring) bar.style.setProperty('--built', percent + '%');
      });
    }
    const scene = lessonScene(current);
    const trip = current.trip;
    const nextCut = [scene, state.civId, state.age, building, trip?.resource, trip?.amount, trip?.bonusFood].join('/');
    if (cut !== nextCut) {
      cut = nextCut;
      const image = miniature(scene, state.civId, state.age, building, trip);
      story.hidden = !image;
      putHtml(story, image);
    }
    if (scene === 'work' && story.dataset.progress !== String(current.progress)) {
      story.dataset.progress = current.progress;
      story.style.setProperty('--remaining', (100 - current.progress) + '%');
    }
    const amount = Number.isFinite(current.progress);
    progress.hidden = !amount;
    if (amount) put(progress, current.progress + '%');
    const price = ['food','wood','gold','stone'].filter(k => current.price?.[k] > 0 && Number.isFinite(current.price[k]));
    cost.toggleAttribute('hidden', !price.length || amount);
    if (!cost.hidden) {
      const labels = { food: '粮食', wood: '木材', gold: '黄金', stone: '石材' };
      putHtml(cost, price.map(k => '<span aria-label="' + labels[k] + ' ' + current.price[k] + '">' +
        hudIcon(k) + current.price[k] + '</span>').join(''));
    }
    const suggested = action ?? current.highlight;
    const { tile, label } = suggested ? route(suggested, state) : {};
    const button = target && ($(target) ?? $('res-' + target)?.closest('.resource'));
    highlight(tile ?? button);
    const verb = action?.kind === 'build' ? '点下方「' + action.label.replace(/^建造/, '') + '」。'
      : action?.kind === 'workplace' ? '点左下方金色标记，' + current.label + '。' : '';
    const direct = label ? '先点下方「' + label + '」。' : tile && !scene ? verb : '';
    const description = $('guide-direction');
    // Pictures replace the paragraph. Details are a deliberate request,
    // except for urgent warnings that require immediate action.
    const urgent = !$('btn-under-attack').hidden || !!state.residentCounts?.sheltered;
    description.hidden = !urgent && !explain;
    if (!description.hidden) put(description, direct + text);
    more.hidden = urgent || !(text || note);
    const hint = explain ? '收起说明' : '查看这一步';
    if (more.title !== hint) {
      more.title = hint;
      more.setAttribute('aria-label',hint);
    }
    if (!story.hidden && story.getAttribute('aria-label') !== text) story.setAttribute('aria-label',text);
    const extra = state.paused ? ($('speed-group').dataset.room === 'guest' ? '已暂停 · 等待房主继续' : '已暂停 · 按 ' + session.label('pause') + ' 继续')
      : [receipt, amount ? '' : note].filter(Boolean).join('　');
    const priority = state.paused || receipt || tool?.issue || current.sketch === 'jam'
      || (chapter && current.part === 2 && !state.settlement?.destination && current.branch === 'trade');
    $('guide-why').hidden = !extra || !(explain || priority);
    if (extra) put($('guide-why'), extra);
    focus.toggleAttribute('hidden', !point && (!open || (open !== 'chooser' && ($(openers[open])?.hidden || $(openers[open])?.disabled))));
    if (!focus.hidden) {
      const glyph = point ? 'aim' : ({home:'home',victory:'councilCrown',chooser:'ageUp',ledger:'ageUp',realm:'realms'})[open] ?? 'signalPin';
      symbol(focus,hudIcon(glyph),current.label ?? title);
    }
    age.toggleAttribute('hidden', !!practice || open === 'ledger' || $('age-line').disabled);
    victory.toggleAttribute('hidden', !!practice || open === 'victory' || $('hegemony-chip').hidden);
    branch.toggleAttribute('hidden', !chapter);
    if (chapter) symbol(branch, hudIcon(current.branch === 'trade' ? 'rally' : 'caravan'), '改走' + current.other);
    skip.toggleAttribute('hidden', !practice);
    if (practice) symbol(skip,current.done ? hudIcon('check') : forward,
      current.done ? '完成' : chapter ? '跳过' : finished ? '结束练习' : '跳过立城');
  }

  return {
    sample(next) { pending = next; },
    tool(next) { tool = next; draw(); },
    refresh() { if (enabled) draw(); },
    render(next, reset) {
      if (reset) {
        explain = false;
        finished = false;
        expedition.reset();
        if (state) tool = null;
      }
      state = next;
      const message = firstReturn(state, reset);
      if (message && !guide.hidden && !state.trial) session.toast(message);
      lesson = pending?.tick === state.tick && pending.playerId === state.playerId ? pending : null;
      pending = null;
      if (!practiceGame && lesson) { practiceGame = true; enabled = true; }
      marched = march(lesson?.soldier, reset);
      expedition.sample(state, lesson);
      draw();
    },
  };
}
