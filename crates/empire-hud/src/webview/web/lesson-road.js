// Optional second act. Only the host knows who is on a flag, which command
// an escort obeys and when a cart actually unloaded. Clicking a guide link
// just moves the camera; it never issues orders or completes an objective.
import { ticksPerSecond } from './race-reading.js';
import { caravanPlan, delivered } from './city-streets.js';
import { blockedOrder } from './lesson-plan.js';

const HOLD_SECONDS = 6;
const jump = (site, label) => ({ point: [site[1] / 1000, site[2] / 1000], label });
const locate = (r, label) => ({ point: [r.captureTile.x + .5, r.captureTile.y + .5], label });
const inspect = { open: 'victory', label: '查看霸业', target: 'hegemony-chip' };

function scouting(lesson) {
  const edge = lesson?.frontier;
  return {
    part: 1, title: '沿路探旗',
    text: edge ? '派小队沿路探到雾边，发现旗位后再调主力。'
      : '在小地图找到视野边缘，先派一支小队探路。',
    note: edge ? '落点可见 · 前路待探' : '',
    ...(edge ? { point: [edge[0] + .5, edge[1] + .5], label: '定位雾边' } : inspect),
  };
}

function legal(state, r) {
  const seat = r.controllerPlayerId;
  if (seat == null || seat === state.playerId) return true;
  const rival = state.diplomacy?.rivals?.find(row => row.playerId === seat);
  return rival?.relation === 'war' && !rival.defeated && !rival.truceEnds;
}

function pickFlag(state, lesson, home, target) {
  const regions = (state.regions ?? []).filter(r => r.captureTile && legal(state, r));
  const priority = r => {
    const own = r.controllerPlayerId === state.playerId;
    if (own && home.has(r.id)) return Infinity;
    if (r.capture && (r.capture.playerId === state.playerId || (own && state.flagGuards?.[r.id]))) return 0;
    if (r.id === target) return 1;
    if (!r.capture) return 3;
    if (r.controllerPlayerId == null) return 2;
    return own ? 4 : 5;
  };
  const score = r => priority(r) * 10_000 + (lesson?.soldier ? Math.hypot(
    lesson.soldier.x / 1000 - r.captureTile.x, lesson.soldier.y / 1000 - r.captureTile.y) : 0);
  return regions.filter(r => Number.isFinite(priority(r))).sort((a, b) => score(a) - score(b))[0];
}

function flagOrder(state, lesson, r) {
  if (!r) return scouting(lesson);
  if (!r.capture) return {
    part: 1, title: '复查' + r.name, text: '派人恢复视野，再决定是否进攻。',
    note: '旧旗色不代表当前守军', ...locate(r, '上次位置'),
  };
  const aim = locate(r, '定位旗位');
  if (r.capture.contested) return {
    ...aim, part: 2, title: r.name + ' · 争夺中', sketch: 'contested',
    text: '两军争旗，进度暂停。先击退对方，再停兵。',
  };
  if (lesson?.treaty > 0) return {
    ...aim, part: 2, title: '先侦察，再夺旗', text: '先探明附近地形，在旗旁集结。', sketch: 'scout',
    note: '保护期内不计占领进度',
  };
  const ours = r.capture.playerId === state.playerId;
  const value = Math.floor(r.capture.progressPermille / 10);
  const present = state.flagGuards?.[r.id] > 0;
  const note = ours ? '我方进度 ' + value + '% · ' + (present ? '保持驻军' : '军队离岗后进度会回落')
    : '在旗边停步才算驻守';
  return {
    ...aim, part: 2, title: (ours ? '进驻' : '争取') + r.name, meter: ours ? value : 0,
    text: ours && present ? '留下守军，别让全队追敌离旗。'
      : '右键点旗旁空地。进度不涨时，查看附近的守军和野兽。',
    note,
  };
}

function homePlan(state, lesson) {
  const market = lesson?.sites?.market;
  const back = { open: 'home', label: '回城查看' };
  if (!market) {
    const action = state.actions.find(a => a.id === 'build/market');
    if (action?.enabled) return {
      ...back, part: 1, title: '开一条商街', action, building: 'market', price: action.cost,
      text: '让车道朝向城外，给马车留出进出的路。',
    };
    if (state.age === 'dark') return {
      part: 1, ...marketAge(state, lesson),
    };
    if (action) return { part: 1, note: '筹建市场', ...blockedOrder(state, action, lesson.sites) };
    return {
      ...back, part: 1, title: '筹建市场',
      text: '点空地取消选择，在建造栏查看市场。',
    };
  }
  const aim = { point: [market.x / 1000, market.y / 1000], label: '定位市场', building: 'market', part: 1 };
  if (market.built < 100 || market.training != null) return {
    ...aim, title: market.built < 100 ? '商街施工中' : '市场正在训练',
    text: '等待时可先派兵寻找商驿。',
    progress: market.training ?? market.built, sketch: market.built < 100 ? 'work' : 'market',
  };
  const train = state.actions.find(a => a.id === 'train/' + market.id + '/trade_cart');
  if (train && !train.enabled) {
    if (state.population >= state.populationCap) return {
      ...back, part: 1, title: '给商车留个名额',
      text: '人口已满。检查住宅和本局人口上限，腾出位置再征募。',
    };
    return { part: 1, note: '征募商车', ...blockedOrder(state, train, lesson.sites) };
  }
  return {
    ...aim, title: '备一辆商车', action: train, sketch: 'market', price: train?.cost,
    text: train ? '在市场征募贸易马车，现货买卖不算跑商。' : '选中市场，查看商车费用。',
  };
}

function marketAge(state, lesson) {
  const progress = state.mechanics?.ageProgress;
  const options = state.actions.filter(a => a.kind === 'advance_age');
  if (lesson.aging || state.productionQueue?.some(q => q.item.kind === 'age')) return {
    title: '晋升中', text: '派小队探路，提前找到商驿。', sketch: 'upgrade',
  };
  if (options.some(a => a.enabled)) return {
    title: '先晋升，再建市场', open: 'chooser', label: '查看晋升',
    text: options.length === 1 && !options[0].id.endsWith('/landmark')
      ? '点「查看晋升」→「就地晋升」。'
      : '晋升条件已满足。查看路线、确认晋升，再给商路留出入口。',
  };
  const ledger = { title: '先晋升，再建市场', open: 'ledger', label: '查看晋升', target: 'age-line' };
  if (progress && progress.current >= progress.threshold) {
    const pending = options[0];
    if (pending) return { ...ledger, text: state.orderNotes?.[pending.id] ?? '查看城镇中心的队列和晋升条件。' };
    return {
      title: '先晋升，再建市场', open: 'home', label: '回城查看', sketch: 'upgrade',
      text: '进度已满。回城后左键选中城镇中心，查看晋升选项。',
    };
  }
  return { ...ledger, text: '检查房屋的供粮与防护，积累繁荣。晋升后，在城边留一条开阔的商路。' };
}

function caravanOrder(state, lesson, cartStay) {
  const carts = state.settlement?.carts ?? [];
  if (!carts.length) return homePlan(state, lesson);
  const active = caravanPlan(state, cartStay);
  if (active && (active.delayed || state.settlement.caravan.loaded)) return {
    ...active, part: 3, sketch: active.delayed ? 'jam' : 'return',
  };
  const cart = (active && carts.find(c => c[0] === state.settlement.caravan.id))
    || carts.find(c => lesson.trading?.includes(c[0])) || carts[0];
  const aimed = jump(cart, '定位商车');
  const station = state.settlement?.destination;
  const guarded = lesson.escorts?.includes(cart[0]);
  if (!active && !lesson.trading?.includes(cart[0])) {
    if (!station) {
      const edge = lesson.outskirts;
      return {
        part: 2, title: '找一处商驿',
        text: '沿城外小路侦察。留兵在路旁保持视野，别挡车道。',
        ...(edge ? { point: [edge[0] + .5, edge[1] + .5], label: '定位探路点',
          note: '商驿位置待查' }
          : { open: 'home', label: '回城查看', note: '换条岔路，避开山岩和密林' }),
      };
    }
    const selected = state.selection.length === 1 && state.selection[0].entityId === cart[0]
      && state.selection[0].ownerId === state.playerId;
    return {
      ...(selected ? jump(station, '定位商驿') : aimed), part: 2, title: '派车上路',
      sketch: selected ? 'dispatch' : 'choose-cart',
      text: selected ? '定位后，右键点商驿本身，别点旁边的路。'
        : '先定位，再左键单独选中贸易马车。',
      note: '回到市场才算收款',
    };
  }
  return {
    ...aimed, part: 3, title: guarded ? '护送商车回城' : '给商车配护卫',
    sketch: guarded ? 'convoy' : 'escort',
    text: guarded ? '护卫已跟车。留兵守住沿路旗位。'
      : '选中军队，右键点商车护送。',
    note: guarded ? '' : '护路另需驻军守旗',
  };
}

export function createExpedition() {
  let branch, target, since, finished, started, last, watched, completed;
  let home;

  function choose(mode, state) {
    branch = mode;
    target = since = finished = last = undefined;
    // A choice can be made while paused on the delivery frame itself. Never
    // claim the receipt already on screen as a result of this decision.
    started = Math.max(state.tick, (state.harvest?.lastTrip?.tick ?? -1) + 1);
    watched = new Set();
    completed = mode === 'skip';
  }
  function reset() {
    branch = target = since = finished = last = completed = undefined;
    home = undefined;
  }

  function sample(state, lesson) {
    if (!lesson) return;
    home ??= new Set((state.regions ?? []).filter(r => r.controllerPlayerId === state.playerId).map(r => r.id));
    if (!branch || completed || finished) return;
    if (branch === 'trade') {
      for (const id of lesson.escorts ?? []) watched.add(id);
      const paid = state.harvest?.lastTrip;
      if (paid && paid.tick >= started && paid.tick <= state.tick && (paid.amount > 0 || paid.bonusFood > 0)) {
        const value = delivered(paid);
        const title = watched.has(paid.cart) ? '护送归来' : '商车归来';
        const direction = paid.crossed ? '商路跨了区，沿途留兵守旗。' : '短途补库存，跨区通商才能争经济胜。';
        finished = {
          title, text: '实收 ' + value + '。' + direction,
          trip: {resource:paid.resource, amount:paid.amount, bonusFood:paid.bonusFood},
          ...inspect,
        };
      }
      return;
    }
    const r = pickFlag(state, lesson, home, target);
    const tps = ticksPerSecond(state);
    if (!r || target !== r.id || !r.capture || r.controllerPlayerId !== state.playerId
        || r.capture.contested || !state.flagGuards?.[r.id] || state.tick - last > tps * 2) since = undefined;
    target = r?.id;
    last = state.tick;
    if (!r?.capture || r.controllerPlayerId !== state.playerId || r.capture.contested || !state.flagGuards?.[r.id]) return;
    since ??= state.tick;
    if (state.tick - since >= HOLD_SECONDS * tps) finished = {
      title: '守住了' + r.name,
      text: '留下守军，余部可护送商车或继续夺旗。',
      note: r.ownerPlayerId === state.playerId ? '已归我方 · 留意敌方反扑' : '只占未割 · 部队撤走后原主可收回',
      ...locate(r, '回看旗位'),
    };
  }

  function plan(state, lesson, cartStay = 0) {
    if (!branch || completed) return;
    const trade = branch === 'trade';
    const other = trade ? '争旗' : '通商';
    const details = { chapter: '驿路抉择', other, branch };
    if (finished) return { ...details, ...finished, part: 3, done: true };
    if (trade) return { ...details, ...caravanOrder(state, lesson, cartStay) };
    const r = state.regions?.find(row => row.id === target);
    if (r?.capture && r.controllerPlayerId === state.playerId && !r.capture.contested) {
      const observed = since == null ? 0 : Math.floor((state.tick - since) / ticksPerSecond(state));
      return {
        ...details, part: 3, title: '守住' + r.name, ...locate(r, '定位旗位'),
        meter: Math.floor(100 * observed / HOLD_SECONDS),
        text: '让军队在旗边坚守。离岗、失去视野或再遇争夺都要重新计时。',
        note: since == null ? '等待驻军到位' : '留兵观察 · 还需 ' + (HOLD_SECONDS - observed) + ' 秒',
      };
    }
    return { ...details, ...flagOrder(state, lesson, r) };
  }

  return {
    choose, sample, plan, reset,
    get active() { return !!branch && !completed; },
    objective(state, lesson) {
      const r = pickFlag(state, lesson, home ?? new Set(), undefined);
      if (!r && lesson?.frontier) return scouting(lesson);
      if (r?.controllerPlayerId === state.playerId && r.capture) return {
        ...locate(r, '定位旗位'), title: '巩固' + r.name,
        text: '留兵守旗，余部可以继续侦察。也可以回城建市场，护送商车跑一趟。',
      };
      return r ? flagOrder(state, lesson, r) : undefined;
    },
  };
}
