// The report is post-match instrumentation. Never send it to the controllers.
export const reason = {
  diplomatic_hegemony: '控地', economic_hegemony: '商贸', conquest: '征服',
  sacred: '圣地', wonder: '奇观', score: '比分', resignation: '投降',
};
export function time(tick, tps = 20) {
  const seconds = Math.floor(tick / tps);
  return Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0');
}
export function verdict(data) {
  if (!data.result) return data.draw ? '平局' : '到时未决';
  const winners = data.players.filter(s => s.team === data.result.winnerTeam);
  return (winners.map(p=>'P'+(p.playerId+1)).join('+') || '队伍' + data.result.winnerTeam) + ' · ' +
    (reason[data.result.reason] ?? data.result.reason);
}

export function summarize({ id, title, fingerprint, input, external, bundled, source, limit }, data) {
  const { log, seed, ticks, hash, opening, result, checksums, verification } = data;
  const outcome = verdict(data);
  const flags = log.field.flags;
  const count = (...kinds) => log.events.filter(e => kinds.includes(e.type)).length;
  const timestamps = log.events.filter(e =>
    ['lead', 'break', 'route', 'contact', 'age', 'invalid_guard'].includes(e.type) ||
    (e.type === 'flag' && e.tick > 0));
  const leaders = new Map();
  for (const e of timestamps) {
    const key = e.seat + '/' + e.route;
    if (e.type === 'lead') leaders.set(key, e);
    if (e.type === 'break') leaders.delete(key);
  }
  const route = { economic_hegemony: 'economy', diplomatic_hegemony: 'diplomacy' }[result?.reason];
  const winner = result && data.players.find(s => s.team === result.winnerTeam &&
    leaders.has(s.playerId + '/' + route))?.playerId;
  const clock = route && leaders.get(winner + '/' + route);
  const diagnosis = [];
  if (clock) {
    const held = clock.left + 1;
    const resumed = clock.resumed ?? (held < log.field.goals?.[route]);
    const council = route === 'diplomacy' && ticks > (log.field.goals?.councilTick ?? Infinity);
    const pause = ticks - clock.tick + 1 - held;
    const duration = held % (60 * data.tps) === 0 ? held / (60 * data.tps) + ' 分钟' : +(held / data.tps).toFixed(2) + ' 秒';
    const trigger = timestamps.filter(e => e.type === 'flag' && e.seat === winner && e.tick === clock.tick)
      .map(e => flags[e.flag][0]).join('、');
    diagnosis.push(time(clock.tick) + (trigger ? ' 拿下' + trigger + '，' : ' 起，') +
      (route === 'economy' ? '商贸' : '控地') + (resumed ? '恢复，' : '') +
      (council ? '本段用时 ' : resumed ? '最后计入 ' : '计满 ') + duration +
      (council ? '（含会盟加速）' : '') +
      (pause > 0 ? '（另有 ' + +(pause / data.tps).toFixed(2) + ' 秒未计时）' : ''));
  }
  // A clock expiring with no winner can mean a live contest or a quiet map.
  // Give the reviewer the evidence, not a claim that the engine deadlocked.
  let tail;
  if (!result && !data.draw && ticks >= 10*60*data.tps) {
    const since = ticks - 5*60*data.tps;
    const last = log.events.filter(e => e.tick > since);
    tail = { since, flags:last.filter(e => e.type === 'flag').length,
      losses:last.filter(e => e.type === 'loss').length };
    diagnosis.push('末 5 分钟：地权变动 '+tail.flags+' 次，损失 '+tail.losses);
  }
  const invalid = Object.values(log.invalidGuards ?? {}).reduce((a, b) => a + b, 0);
  if (invalid) diagnosis.push(invalid + ' 条护卫指向非单位');
  const rejected = Object.values(log.rejections).reduce((n, v) =>
    n + Object.values(v).reduce((a, b) => a + b, 0), 0);
  if (rejected) diagnosis.push('拒令 ' + rejected);
  const alerts = log.alerts ?? {counts:{},samples:[]};
  const tallies = Object.values(alerts.counts);
  const motions = tallies.reduce((n,s)=>n+(s.motion??0),0);
  const peak = Math.max(0,...(alerts.samples ?? []).filter(e=>e.type==='crowd').map(e=>e.count));
  const foundations = tallies.reduce((n,s)=>n+(s.foundation??0),0);
  if (motions || foundations) diagnosis.push('待排查：' +
    [motions && '滞留 '+motions, peak && '局部峰值 '+peak, foundations && '停工 '+foundations].filter(Boolean).join('、'));
  const contact = log.events.find(e => e.type === 'contact' || e.type === 'loss');
  if (!contact && !result) diagnosis.push('该段无受袭警报或损失记录');
  // A fixed tape ends at the recorded tick. Scripted inputs beyond that
  // horizon must still count as missed, even if the whole recording ran.
  const missing = new Set(input.tape.slice(data.appliedBatches).map(bundle => bundle.tick));
  for (const { tick } of external ?? []) if (tick >= ticks) missing.add(tick);
  if (missing.size) diagnosis.push('未抵达 ' + missing.size + ' 组指令');
  return {
    id, title, fingerprint, bundled, source, seed, map: log.field.id, duel:input.duel, limit: limit ?? input.ticks, ticks, hash, opening,
    outcome, result, draw: data.draw, players: data.players, tape: external ?? input.tape, checksums, verification,
    commands: log.commands, rejections: log.rejections, invalid, rejected, losses: count('loss'),
    firstContact: contact?.tick ?? null, firstLead: timestamps.find(e => e.type === 'lead')?.tick ?? null,
    unreached: missing.size, changes: count('break'), final: log.frames.at(-1).stats, totals: data.totals,
    alerts, diagnosis, tail, events: timestamps, simMs: data.millis,
  };
}

// Compare only like-for-like inputs. An engine hash change is expected during iteration.
export function compare(row, baseline) {
  const previous = baseline?.rows?.find(b => b.id === row.id);
  if (!previous || previous.fingerprint !== row.fingerprint || previous.opening !== row.opening) {
    throw Error(row.id + '：缺少同一开局的基线，或地图、种子、指令、规则、回合上限不同；拒绝伪对照');
  }
  const changes = {};
  for (const key of ['ticks', 'losses', 'invalid', 'rejected', 'changes']) {
    changes[key] = row[key] - previous[key];
  }
  const observations = item => item?.alerts?.counts && Object.values(item.alerts.counts)
    .reduce((a,b)=>{ for(const [k,n] of Object.entries(b)) a[k]=(a[k]??0)+n; return a; },{});
  const same = row.ticks === previous.ticks && row.hash === previous.hash;
  const prefix = Math.min(row.checksums.length,previous.checksums.length);
  const changed = row.checksums.find((check,i)=>i<prefix &&
    (check.tick !== previous.checksums[i].tick || check.stateHash !== previous.checksums[i].stateHash));
  // A truncated series cannot certify a strict regression pass.
  const divergedAt = changed?.tick ?? row.checksums[prefix]?.tick ?? previous.checksums[prefix]?.tick;
  return {
    outcome: previous.outcome, ticks: previous.ticks, hash: previous.hash, invalid: previous.invalid,
    same, divergedAt: divergedAt ?? null, changes, events: previous.events,
    firstContact:previous.firstContact, losses:previous.losses, observations:observations(previous),
    reversals:previous.alerts?.reversals,
  };
}


// Keep fixture order (army A/B), not seat order, in mirrored trials.
// A tick limit is not a draw or a victory for the current leader.
export function series(rows) {
  if (!rows.length || rows.some(r=>!r.duel)) return null;
  const first = rows[0];
  const flipped = row=>row.id.endsWith('-b');
  const ordered = (row,key) => flipped(row) ? [...row.duel[key]].reverse() : row.duel[key];
  const result = { civs:ordered(first,'civs'),levels:ordered(first,'levels'), wins:[0,0],
    seatWins:[0,0], pending:0, draws:0, pairs:0, games:rows.length, routes:{} };
  const legs = new Map();
  for (const r of rows) {
    const rematch = flipped(r);
    const fixture = r.id.slice(0,-2);
    legs.set(fixture,(legs.get(fixture)??0)|(rematch?2:1));
    if (!r.result) {
      if (r.draw) ++result.draws;
      else ++result.pending;
      continue;
    }
    const seat = [...new Set(r.players.map(p=>p.team))].indexOf(r.result.winnerTeam);
    if (seat<0) throw Error('无法识别胜方：'+r.id);
    ++result.seatWins[seat];
    ++result.wins[rematch?1-seat:seat];
    const why = r.result.reason;
    result.routes[why]=(result.routes[why]??0)+1;
  }
  result.pairs=[...legs.values()].filter(n=>n===3).length;
  return result;
}
