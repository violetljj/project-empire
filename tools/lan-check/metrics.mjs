// BEGIN and END delimit one successful lan-latency run. T = a new host
// publication (not a rendered frame); A = an order seen in a synchronized
// turn (not a pathfinding result); R = sampled RTT estimates, not every ping.
function stats(samples) {
  if (!samples.length) return null;
  const sorted = [...samples].sort((a, b) => a - b);
  const n = sorted.length;
  return {
    n, min: sorted[0],
    median: (sorted[Math.floor((n - 1) / 2)] + sorted[Math.floor(n / 2)]) / 2,
    mean: Number((sorted.reduce((sum, x) => sum + x, 0) / n).toFixed(1)),
    p95: sorted[Math.ceil(n * 0.95) - 1], p99: sorted[Math.ceil(n * 0.99) - 1], max: sorted[n - 1],
  };
}

function seatMetrics(rows, seat, result) {
  const { warmMs: warm, intervalMs, sent, acknowledged, committed } = result;
  const times = [], ticks = [], delays = [], rtt = [], pending = new Set();
  let submissions = 0;
  for (const [tag, ms, who, value] of rows) {
    if (seat !== who || ms < warm) continue;
    if (tag === 'T') {
      times.push(ms);
      ticks.push(value);
    } else if (tag === 'S') {
      submissions++;
      pending.add(ms);
    } else if (tag === 'A') {
      if (!pending.delete(ms - value)) throw Error('回合确认无法匹配本席的发令记录');
      delays.push(value);
    } else if (tag === 'R') {
      rtt.push(value);
    }
  }
  if (!delays.length || sent?.[seat] !== submissions || (acknowledged && acknowledged[seat] !== delays.length)
    || (committed && (committed[seat] < delays.length || committed[seat] > submissions))) {
    throw Error('回合确认与发令或录像数量不符');
  }
  const gaps = times.slice(1).map((ms, i) => ms - times[i]);
  const wallMs = times.at(-1) - times[0];
  const gameMs = (ticks.at(-1) - ticks[0]) * 50;
  if (!(wallMs > 0 && gameMs > 0)) throw Error('缺少有效的模拟推进样本');
  // Keep first/last-sample speed comparable with the existing reports, but
  // expose an initial/final freeze even if no T event fell inside that gap.
  const headMs = times[0] - warm;
  const tailMs = Math.max(0, warm + intervalMs - times.at(-1));
  return {
    lastRTTChangesMs: rtt, heartbeatRTTms: stats(rtt), ackMs: stats(delays),
    ackAbove500ms: delays.filter(ms => ms > 500).length,
    ackAbove1000ms: delays.filter(ms => ms > 1000).length,
    wallMs, gameMs, speed: Number((gameMs / wallMs).toFixed(3)), gapMs: stats(gaps),
    above500ms: gaps.filter(gap => gap > 500).length,
    above1000ms: gaps.filter(gap => gap > 1000).length,
    ticks: [ticks[0], ticks.at(-1)], headMs, tailMs, longestGapMs: Math.max(headMs, tailMs, ...gaps),
    sent: submissions, acknowledged: delays.length, unacknowledged: pending.size,
    committed: committed?.[seat] ?? null, disconnects: result.disconnects?.[seat] ?? 0,
  };
}

/** Optional external ping pairs are [ms since BEGIN, RTT ms]. */
export function summarize(raw, pingSamples = []) {
  if (!raw[0]?.startsWith('BEGIN ') || !raw.at(-1)?.startsWith('END ')) {
    throw Error('联机测量未完整结束');
  }
  const options = JSON.parse(raw[0].slice(6));
  const result = { hashKind: 'checkpoint', ...JSON.parse(raw.at(-1).slice(4)), ...options };
  const { warmMs, intervalMs, turns, hash } = result;
  if (!Number.isSafeInteger(warmMs) || warmMs < 0 || !Number.isSafeInteger(intervalMs) || intervalMs <= 0
    || !Number.isSafeInteger(turns) || turns <= 0 || !Number.isSafeInteger(hash)) {
    throw Error('缺少测量窗口或共同回合校验');
  }
  if (!['world', 'checkpoint'].includes(result.hashKind)) throw Error('无法识别回合校验类型');
  const { finalWorldHashes: worlds, finalTicks: ticks } = result;
  if (worlds !== undefined || ticks !== undefined || result.hashKind === 'world') {
    if ([ticks, worlds].some(pair => !Array.isArray(pair) || pair.length !== 2 ||
      pair.some(n => !Number.isInteger(n) || n < 0 || n > 0xffffffff))) {
      throw Error('缺少同版双端截止世界校验');
    }
    // The exports are sequential, so the faster peer may have stepped on.
    // The shorter tape must still end on the last jointly verified turn.
    const earlier = ticks[0] <= ticks[1] ? 0 : 1;
    const simultaneous = ticks[0] === ticks[1];
    if ((simultaneous && worlds[0] !== worlds[1]) ||
        (result.hashKind === 'world' && worlds[earlier] !== hash)) {
      throw Error('同一时刻世界校验不一致');
    }
    result.commonTick = ticks[earlier];
    // A historical checkpoint alone is not evidence of either world's state
    // at that tick. A pair of simultaneous full exports is sufficient.
    result.commonWorldHash = result.hashKind === 'world' || simultaneous ? worlds[earlier] : null;
  }
  let lastMs = 0;
  const rows = raw.slice(1, -1).map(line => {
    const [tag, ...fields] = line.trim().split(/\s+/);
    const numbers = fields.map(Number);
    const [ms, seat, value] = numbers;
    if (!/^[TSAR]$/.test(tag) || fields.length !== (tag === 'R' ? 3 : 4)
      || !numbers.every(Number.isSafeInteger) || ms < lastMs || ![0, 1].includes(seat) || value < 0) {
      throw Error('联机测量记录格式或时序异常');
    }
    lastMs = ms;
    return [tag, ...numbers];
  });
  const probes = pingSamples.filter(([ms]) => ms >= warmMs && ms + 2000 < warmMs + intervalMs);
  return {
    ...result, probeRTTms: stats(probes.map(([, rtt]) => rtt)),
    host: seatMetrics(rows, 0, result), guest: seatMetrics(rows, 1, result),
  };
}
