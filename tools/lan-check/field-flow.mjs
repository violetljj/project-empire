// Two independent field-test processes; no links, seat identifiers, display
// names or raw process output in the records. The transport stays native.
export const flowCase = 'network::tests::teams::field::interrupted_duel';
// Only throw this for fixed local explanations, never process output,
// file names, invitation data, or unchecked strings from a report.
export class ComparisonIssue extends Error {
  constructor(message, detail) {
    super(message);
    if (detail) this.detail = detail;
  }
}
const roles = ['duelhost', 'duelguest', 'longhost', 'longguest'];

export function fieldRole(mode) {
  const index = roles.indexOf(mode);
  return index < 0 ? null : { minutes: index < 2 ? 1 : 20, seat: index % 2 };
}

const ms = n => Number.isSafeInteger(n) && n >= 0;
const digest = text => typeof text === 'string' && /^[0-9a-f]{64}$/.test(text);
const word = n => ms(n) && n <= 0xffffffff;
const pair = row => Array.isArray(row) && row.length === 2;

// Parse an allowlist, not unvalidated JSON supplied by a peer or a child.
export function fieldReceipt(point, mode) {
  const role = fieldRole(mode);
  if (!role || !point || point.seat !== role.seat || point.victory !== Boolean(role.seat) ||
      point.target !== 1200 * role.minutes || !word(point.tick) || point.tick < point.target ||
      !digest(point.orders) || !digest(point.tag) || point.hashKind !== 'world' ||
      !word(point.hash) || !Array.isArray(point.worlds) || !point.worlds.every(word) ||
      point.worlds.length * 3 !== point.tick || point.worlds.at(-1) !== point.hash ||
      new Set(point.worlds).size < 2 || !ms(point.elapsedMs)) return;
  const { seat, victory, tick, target, hash, hashKind, worlds, orders, tag, elapsedMs,
    schedule, restoredMs, eastMilli, receipts, gaps } = point;
  if (!Array.isArray(schedule) || schedule.length !== 81 || schedule.at(-1)?.[1] !== 0 ||
      !schedule.every((row, i) => pair(row) && word(row[0]) && row[0] % 3 === 0 &&
        row[0] < tick && (i === 0 || row[0] >= schedule[i - 1][0]) && [0, 1].includes(row[1])) ||
      schedule.filter(row => row[1] === 1).length !== 40 ||
      !Array.isArray(restoredMs) || restoredMs.length !== 3 ||
      !restoredMs.every((n, i) => ms(n) && n > 0 && (i === 0 || n >= restoredMs[i - 1])) ||
      !word(eastMilli) || eastMilli <= 500 ||
      !Array.isArray(gaps) || gaps.length !== 4 || !gaps.every(ms) || !gaps[0] ||
      gaps[2] > gaps[0] || gaps[3] > gaps[2] || (gaps[1] > 500) !== (gaps[2] > 0) ||
      (gaps[1] > 1000) !== (gaps[3] > 0) ||
      !Array.isArray(receipts) || receipts.length !== 40 ||
      !receipts.every(row => pair(row) && ms(row[0]) && (row[1] === null || ms(row[1])))) return;
  const report = { seat, victory, tick, target, hash, hashKind, worlds, orders, tag, elapsedMs, schedule, restoredMs, eastMilli, receipts, gaps };
  // Optional on earlier probes. Each pair is [retained, authoritative]
  // in whole turns, never an endpoint, room code or seat credential.
  const { restoredTurns } = point;
  if (restoredTurns !== undefined) {
    if (!Array.isArray(restoredTurns) || restoredTurns.length > 8 ||
        !restoredTurns.every((row, i) => pair(row) && row.every(word) && row[0] <= row[1] &&
          row[1] <= worlds.length && (!i || row[1] >= restoredTurns[i - 1][1]))) return;
    report.restoredTurns = restoredTurns;
  }
  // Reports predating the tick audit have neither field. A half-upgraded
  // record, or one contradicting its independent turn samples, is invalid.
  const { inputs, tickHashes } = point;
  if (inputs === undefined && tickHashes === undefined) return report;
  if (!Array.isArray(inputs) || inputs.length !== schedule.length || !inputs.every(digest) ||
      !Array.isArray(tickHashes) || tickHashes.length !== tick || !tickHashes.every(word) ||
      !worlds.every((hash, i) => tickHashes[3 * i + 2] === hash)) return;
  return { ...report, inputs, tickHashes };
}

export function parseFieldLine(line, mode) {
  const payload = line.split('LAN FIELD RECEIPT ')[1];
  if (!payload) return;
  try {
    return fieldReceipt(JSON.parse(payload), mode);
  } catch {
    return undefined;
  }
}

function tail(values) {
  const sorted = values.filter(ms).sort((a, b) => a - b);
  const samples = sorted.length;
  return { samples, maxMs: sorted.at(-1) ?? null, p95Ms: sorted[Math.ceil(samples * .95) - 1] ?? null,
    over500: sorted.filter(v => v > 500).length, over1000: sorted.filter(v => v > 1000).length };
}

// Only the local portable trial issues both players' orders on identical
// simulation ticks, with a second controlled cut after the 30th order.
// Equal world hashes alone miss permanent extra turns of input latency.
export function portablePacing(records) {
  const peers = records.map(r => r.checkpoints[0]).sort((a, b) => a.seat - b.seat);
  const steps = peers.map(p => p.schedule.slice(0, -1).filter(([, id]) => id === p.seat).map(([t]) => t));
  return [[0, 20], [20, 30], [30, 40]].map(([first, end]) => {
    const shifts = steps[0].slice(first, end).map((tick, i) => (tick - steps[1][first + i]) / 3);
    return {
      first: first + 1, last: end,
      sameTurn: shifts.filter(n => n === 0).length,
      hostLate: shifts.filter(n => n > 0).length, guestLate: shifts.filter(n => n < 0).length,
      maxShift: Math.max(...shifts.map(Math.abs)),
      ackMedianMs: peers.map(p => {
        const ordered = p.receipts.slice(first, end).map(([ms]) => ms).sort((a, b) => a - b);
        return (ordered[ordered.length / 2 - 1] + ordered[ordered.length / 2]) / 2;
      }),
    };
  });
}

function describeInput(p, i) {
  if (i < 0) return '尚无玩家输入';
  const [tick, seat] = p.schedule[i];
  const ordinal = p.schedule.slice(0, i + 1).filter(([, id]) => id === seat).length;
  const label = i === 80 ? '认输' : '第 ' + ordinal + ' 道移动令';
  return '第 ' + tick + ' 刻 · ' + (seat ? '访客' : '房主') + label;
}

function verifyHistory(host, guest) {
  const exact = !!host.tickHashes;
  if (exact !== !!guest.tickHashes) throw new ComparisonIssue('逐刻与逐回合记录不可混比，请使用同一份复核包。');
  const i = host.schedule.findIndex(([tick, seat], n) =>
    tick !== guest.schedule[n][0] || seat !== guest.schedule[n][1] ||
    (exact && host.inputs[n] !== guest.inputs[n]));
  const left = host.tickHashes ?? host.worlds;
  const right = guest.tickHashes ?? guest.worlds;
  const diff = left.findIndex((hash, j) => j < right.length && hash !== right[j]);
  const details = {}, messages = [];
  if (i >= 0) {
    const sameTurn = host.schedule[i][0] === guest.schedule[i][0];
    const sameSeat = host.schedule[i][1] === guest.schedule[i][1];
    const why = !sameTurn ? '执行刻不同' : !sameSeat ? '席位次序不同' : '指令内容不同';
    details.input = { number: i + 1, host: host.schedule[i], guest: guest.schedule[i], reason: why };
    messages.push('第 ' + (i + 1) + ' 条输入' + why + '。房主记录：' + describeInput(host, i) +
      '；访客记录：' + describeInput(guest, i) + '。');
  }
  if (diff >= 0) {
    // The hashes are post-step. An order at tick N first affects N+1.
    const tick = (diff + 1) * (exact ? 1 : 3);
    const prior = host.schedule.findLastIndex(([applied]) => applied < tick);
    details.world = { tick, granularity: exact ? 'tick' : 'turn', host: left[diff], guest: right[diff],
      precedingHostInput: prior < 0 ? null : prior + 1 };
    messages.push((exact ? '逐刻首处差异' : '首个异常回合末') + '：第 ' + tick +
      ' 刻世界校验不一致（房主 / 访客：' + left[diff] + ' / ' + right[diff] + '）。房主记录中的最近输入：' +
      describeInput(host, prior) + '。');
  }
  if (messages.length) throw new ComparisonIssue(messages.join(''), details);
  if (host.tick !== guest.tick) {
    throw new ComparisonIssue('收官时刻不同，房主 / 访客：' + host.tick + ' / ' + guest.tick + '。');
  }
  if (host.orders !== guest.orders) {
    throw new ComparisonIssue('完整回合指令摘要不同，记录无法定位到单条玩家输入。');
  }
}

export function compareField(records) {
  const points = records.map(r => fieldReceipt(r.checkpoints[0], r.mode));
  if (points.some(p => !p)) throw new ComparisonIssue('恢复、同步、终局或逐回合记录不完整。');
  const [host, guest] = points.sort((a, b) => a.seat - b.seat);
  if (host.seat !== 0 || guest.seat !== 1 || host.tag !== guest.tag || host.target !== guest.target) {
    throw new ComparisonIssue('必须是相同场次、相同时长、不同席位。');
  }
  verifyHistory(host, guest);
  return { tick: host.tick, turns: host.worlds.length, movements: [40, 40], resigned: 0,
    tickSamples: host.tickHashes?.length ?? 0,
    hash: host.hash, hashKind: 'world', players: points.map(p => ({
      seat: p.seat, elapsedMs: p.elapsedMs, restoredMs: p.restoredMs, eastMilli: p.eastMilli, gaps: p.gaps,
      ...(p.restoredTurns && { restoredTurns: p.restoredTurns }),
      ack: tail(p.receipts.map(row => row[0])), rttAtSync: tail(p.receipts.map(row => row[1])),
    })) };
}

export function describeMatch(result) {
  if (!result.players) return '双方各一条指令，前 30 回合指令和每回合世界校验一致，第 90 刻：' + result.hash;
  const rows = ['双方各 40 次调动，访客重连后两席均有新令生效。房主认输，访客胜。',
    '全部 ' + result.turns + ' 回合指令与世界校验一致，第 ' + result.tick + ' 刻：' + result.hash];
  if (result.tickSamples) rows.push('逐刻复核：' + result.tickSamples + ' 个世界校验与 81 条输入分别相同。');
  for (const p of result.players) {
    rows.push((p.seat ? '访客' : '房主') + ' · 恢复 / 新令同步 / 反向东移过半格（毫秒）：' + p.restoredMs.join(' / ') +
      '，东移 ' + (p.eastMilli / 1000) + ' 格');
    for (const [retained, total] of p.restoredTurns ?? []) {
      rows.push('重连核对 ' + total + ' 回合，沿用 ' + retained + '，补演 ' + (total - retained) + '。');
    }
    rows.push('推进间隔（含断线）：样本数 / 最长毫秒 / 超过半秒 / 超过一秒：' + p.gaps.join(' / '));
    for (const [label, sample] of [['发令至同步', p.ack], ['同步时最近 RTT', p.rttAtSync]]) {
      rows.push(label + '：' + sample.samples + ' 次，P95 / 最长（毫秒）：' +
        (sample.p95Ms ?? '—') + ' / ' + (sample.maxMs ?? '—') + '，超过半秒 / 一秒：' +
        sample.over500 + ' / ' + sample.over1000 + ' 次');
    }
  }
  return rows.join('\n');
}
