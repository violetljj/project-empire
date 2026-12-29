// One unit here is one thousandth of a province. Keep the unrounded
// requirement beside the displayed percent: two flags are not 42.8% of five.
export const province = milli => String(milli / 1000);
export const DEFAULT_TPS = 20;
export const ticksPerSecond = s => [s?.tps, s?.diplomacy?.tps, s?.settlement?.tps]
  .find(rate => Number.isSafeInteger(rate) && rate > 0) ?? DEFAULT_TPS;
export function timeAt(ticks, state, remaining = false) {
  const seconds = Math.max(0, (remaining ? Math.ceil : Math.floor)(ticks / ticksPerSecond(state)));
  return `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`;
}

// The referee supplies the score and lead. Do not infer either from fogged flags.
export function battleStanding(rule, report, held, total) {
  const { troops = 0, buildings = 0, flags = 0, points = 0, leading } = report ?? {};
  const need = rule.regionPermille * total;
  const next = !troops ? '击溃敌方军队' : !buildings && !flags ? '夺敌旗或攻毁军事建筑'
    : points < rule.target ? '还差 ' + (rule.target - points) + ' 战功'
    : held < need ? '再夺 ' + province(need - held) + ' 区旗权'
    : !leading ? '超过最强对手' : '守住领先';
  return { points, next, record: `歼敌 ${troops} × ${rule.unit}　破营 ${buildings} × ${rule.building}　夺旗 ${flags} × ${rule.flag}` };
}

export function controlReport(state, s, active) {
  const { t, held, needRegions: need, bank, convened } = s;
  const r = state.raceReading;
  const byVassals = r?.vassalMilli ? ` · 含藩属 ${province(r.vassalMilli)}` : '';
  const advantage = r?.lead || (active ? 'ahead' : 'unknown');
  const quota = `需 ${province(need)} 区${byVassals}`;
  const fast = convened ? ' ×2' : '';
  let status = '';
  if (held < need) {
    status = `还差 ${province(need - held)} 区`;
    if (bank > 0 && t.leadDecay) status += ` · 回退 ×${t.leadDecay}`;
  } else if (!t.leadDecay) status = '已达门槛';
  else if (advantage === 'ahead') status = `独占领先 · 累计中${fast}`;
  else if (advantage === 'tied') status = `旗权持平 · ${bank ? '回退 ×1' : '未计时'}`;
  else if (advantage === 'behind') status = `旗权落后 · ${bank ? `回退 ×${t.leadDecay}` : '未计时'}`;
  else status = '还须领先';
  // Above the line the race depends on the lead, not another fraction
  // of a province. Keep the raw figure available for comparison.
  if (t.leadDecay && need > 0 && held >= need) return { quota, status, met: '份额达标' + byVassals };
  return { quota, status };
}

export function tradeBreak(state) {
  const item = state.raceReading?.interruption;
  if (!item) return '';
  const why = { route: '有效线路中断，核对商车与两端市场', guard: '沿途缺守', weight: '商路折算不足',
    stopped: '商车停运', queue: '停留超过缓冲期' }[item.route];
  const facts = [item.stock && '库存不足', why].filter(Boolean);
  const lost = item.lostTicks >= ticksPerSecond(state) ? ` · 已清零 ${timeAt(item.lostTicks, state)}` : '';
  return `${timeAt(item.tick, state)} 断商 · ${facts.join('、') || '重新计时'}${lost}`;
}

// Route eligibility is assessed once by the simulation, not by counting
// carts, visible flags or cash receipts in the HUD.
export function tradeAdvice(reading) {
  if (reading?.unconfirmedPost) return '沿线有旧报，先侦察失去视野的旗位。';
  return {
    waiting: '商车未动。检查路口，调开挡路的闲兵。',
    stopped: '商车没有后续路点。检查通路与两端市场。',
    weighted: '占领地折算后不足。争取割让，或另开商路。',
    distinct: '增开连接其他地区的商路。同一对地区只算一条。',
    first: '首段尚未走完。等商车到站，再查沿途旗位。',
    local: '上一段没出本区。选远处的商驿或盟友市场。',
  }[reading?.routeState] || '选商车，右键外地商驿或盟友市场，沿途驻军守旗。';
}

export function guardPosts(state) {
  return (state.regions ?? []).flatMap((r, index) => {
    const guarded = r.capture?.tradeGuarded;
    if (typeof guarded !== 'boolean') return [];
    const guards = state.flagGuards?.[r.id] ?? 0;
    const occupied = r.ownerPlayerId !== r.controllerPlayerId;
    const who = guards ? `我军 ${guards}` : '有守军';
    const watching = state.observing || state.review;
    const text = guarded
      ? who + (occupied && r.occupiedValuePermille != null ? ` · 折 ${r.occupiedValuePermille / 10}%` : '')
      : r.controllerPlayerId === state.playerId ? watching ? '缺守' : '缺守 · 旗下停兵'
      : watching ? '未控旗' : '未控旗 · 先夺旗';
    return [{ index, name: r.name, guarded, text }];
  }).sort((a, b) => Number(a.guarded) - Number(b.guarded));
}

export function rallyRange(state, r) {
  return directRange(state.hegemony?.march?.[r.id]);
}

export function directRange(range) {
  if (!range) return '';
  const [min, max] = range;
  return ` · 直线 ${min === max ? min : `${min}–${max}`} 秒`;
}

export function counterFlag(state, row) {
  if (!['diplomacy', 'battle'].includes(row.route) || row.relation !== 'enemy') return;
  const candidates = (state.regions ?? []).filter(r => r.controllerPlayerId === row.playerId);
  const rank = r => (r.capture ? 0 : 4) + (r.ownerPlayerId === state.playerId ? 0 : 1);
  return candidates.sort((a,b) => rank(a) - rank(b) ||
    (state.hegemony.march?.[a.id]?.[0] ?? 0) - (state.hegemony.march?.[b.id]?.[0] ?? 0))[0];
}

// A public clock is not a route trace. Pick one place to scout among
// reported posts only. An old report of our occupation may no longer hold.
export function tradeLead(state, row, linked) {
  if (row.relation !== 'enemy' || row.route !== 'economy' || !state.hegemony?.targets?.routes) return;
  let best;
  for (const [i, r] of (state.regions ?? []).entries()) {
    if (linked?.has(r)) continue;
    const held = r.controllerPlayerId === row.playerId;
    if (!held && (r.capture || r.ownerPlayerId !== row.playerId)) continue;
    const market = r.values?.some(v => v.kind === 'neutral_city');
    if (!market && !r.values?.some(v => v.kind === 'trade_chokepoint')) continue;
    // Prefer a trading post, then a pass; within each, favour a current report.
    const rank = (market ? 0 : 3) + (r.capture ? 0 : held ? 1 : 2);
    if (!best || rank < best.rank) best = { i, rank, r, market };
  }
  return best;
}

// Clicking inspects a location; it does not order an attack. Resolve the
// same id against the newest frame, never a new cart in the old button.
export function trader(state, row, id) {
  if (row.relation !== 'enemy' || row.route !== 'economy' || !state.hegemony?.targets?.routes) return;
  const cart = state.hegemony.contacts?.[row.playerId];
  if (cart && (id == null || cart.id === id)) return cart;
}

export function lastWatch(state) {
  const ids = state.hegemony?.exposedPosts;
  if (!ids?.length) return '';
  const flags = (state.regions ?? []).filter(r => ids.includes(r.id) && r.capture &&
    r.controllerPlayerId === state.playerId);
  if (!flags.length) return '';
  const burden = flags.find(r => r.capture.tradeGuarded);
  const where = (burden ?? flags[0]).name;
  return burden ? `调走所选部队，${where}将无我军护路。`
    : `调走所选部队，${where}将无我军驻旗。`;
}

export function underPeace(state, row) {
  return row.relation === 'enemy' &&
    state.diplomacy?.rivals?.find(r => r.playerId === row.playerId)?.relation === 'peace';
}

// Keep our own unguarded route on the local pin. A rival's clock calls
// for a counter, never a dangling warning about the player's own caravan.
export function raceCounter(state, row, leadFront) {
  if (row.relation !== 'enemy' || state.observing || state.review) return;
  if (underPeace(state, row)) return { verb: '和平中 · 警戒' };
  if (row.route === 'diplomacy' || row.route === 'battle') {
    const r = counterFlag(state, row);
    if (!r) return { verb: '侦察旗位' };
    // The first right-hand alert already names this live flag. Keep the
    // clock for the consequence, not a second report from the same place.
    if (r === leadFront?.g && leadFront.moving && r.capture?.playerId === state.playerId) {
      return { verb: r.capture.contested ? '增援旗位' : '留兵夺旗' };
    }
    const verb = !r.capture ? '复探' : r.ownerPlayerId === state.playerId ? '收复' : '争夺';
    return { verb, name: r.name };
  }
  if (!state.hegemony?.targets?.routes) return;
  if (trader(state, row)) return { verb: '商车现身' };
  const clue = tradeLead(state, row);
  return clue ? { verb: clue.r.capture ? '侦察' : '复探', name: clue.r.name } : { verb: '侦察商路' };
}

// Only share the heading for adjacent clocks. A third seat with a closer
// deadline stays in order, even if both countries use the same crest.
export function clockGroups(rows) {
  const groups = [];
  for (const row of rows) {
    const last = groups.at(-1);
    if (row.playerId != null && last?.[0].playerId === row.playerId) last.push(row);
    else groups.push([row]);
  }
  return groups;
}

// A long place name without its final characters can point to the wrong
// crossing. Keep it on the map link and use the actual objective on the dial.
export function dialAction(move, route) {
  if (!move) return '';
  if (!move.name || Array.from(move.name).length <= 5) return move.verb + (move.name ?? '');
  if (route === 'economy') return move.verb + '商路';
  return move.verb + (move.verb === '收复' ? '本土' : '旗位');
}
