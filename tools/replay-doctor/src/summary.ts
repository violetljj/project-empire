import { ReplayDocumentSchema, SIM_TPS, type SimCommand } from '../../../packages/contracts/dist/index.js';

function describeDecision(cmd: SimCommand): string | undefined {
  switch (cmd.type) {
    case 'set_economic_policy': return '经济政策 ' + cmd.policyId;
    case 'adopt_doctrine': return '采纳信条 ' + cmd.doctrineId;
    case 'advance_age': return '升代 ' + cmd.targetAge + (cmd.branchId ? ' · ' + cmd.branchId : '')
      + (cmd.landmarkTile ? '（地标）' : '（队列）');
    case 'debug_set_age': return '调试设置时代 ' + cmd.age;
    case 'set_player_autopilot': return '托管' + (cmd.enabled ? '开始' : '结束');
  }
}

function playerStats() {
  return { counts: new Map<string, number>(), total: 0, nextTick: 0, gapStart: 0, gapLength: 0 };
}

function recordGap(stats: ReturnType<typeof playerStats>, endExclusive: number) {
  const length = endExclusive - stats.nextTick;
  if (length > stats.gapLength) {
    stats.gapStart = stats.nextTick;
    stats.gapLength = length;
  }
}

const seconds = (ticks: number) => String(Number((ticks / SIM_TPS).toFixed(2)));
const cell = (s: string) => s.replaceAll('\\', '\\\\').replaceAll('|', '\\|').replace(/\s+/g, ' ').trim();

export function summarizeReplay(input: unknown): string {
  const doc = ReplayDocumentSchema.parse(input);
  const players = [...doc.players].sort((a, b) => a.playerId - b.playerId);
  const stats = new Map(players.map(p => [p.playerId, playerStats()]));
  if (stats.size !== players.length) throw new Error('Duplicate player ID');
  const decisions: string[] = [];
  let lastTick = (doc.finalTick ?? 0) - 1;
  for (const check of doc.checksums) lastTick = Math.max(lastTick, check.tick);
  for (const { tick, commands } of doc.commandLog.sort((a, b) => a.tick - b.tick)) {
    lastTick = Math.max(lastTick, tick);
    for (const cmd of commands) {
      const seat = stats.get(cmd.playerId);
      if (!seat) throw new Error('Unknown command player ID ' + cmd.playerId + ' at tick ' + tick);
      recordGap(seat, tick);
      seat.nextTick = tick + 1;
      seat.total++;
      seat.counts.set(cmd.type, (seat.counts.get(cmd.type) ?? 0) + 1);
      const decision = describeDecision(cmd);
      if (decision) decisions.push(`| ${tick} | ${seconds(tick)} | P${cmd.playerId} | ${cell(decision)} |`);
    }
  }
  const duration = lastTick + 1;
  const report = [
    '# 对局健康简报', '',
    `地图 ${cell(doc.mapTemplateId)}，种子 ${doc.seed}。` + (duration
      ? `已记录 tick 0–${lastTick}，共 ${seconds(duration)} 游戏秒。`
      : '录像未记录命令帧或校验帧。'),
    'APM 按记录内每游戏分钟的指令条数计算。同 tick 的多条指令分别计数。最长空窗为连续无指令 tick，含开局和已记录的尾段。' +
      (doc.finalTick === undefined ? '旧录像未标注结束时间，末条记录以后的静默时长未知。' : ''), '',
    '| 玩家 | 文明 | 总指令 | APM | 最长指令空窗 | 各指令条数 |',
    '|---|---|---:|---:|---|---|',
  ];
  for (const p of players) {
    const seat = stats.get(p.playerId)!;
    recordGap(seat, duration);
    const gap = seat.gapLength
      ? `${seconds(seat.gapLength)} 秒（tick ${seat.gapStart}–${seat.gapStart + seat.gapLength - 1}）` : '—';
    const counts = [...seat.counts].sort(([a, na], [b, nb]) => nb - na || a.localeCompare(b))
      .map(([k, n]) => `${k} × ${n}`).join('，');
    const apm = duration ? (60 * SIM_TPS * seat.total / duration).toFixed(2) : '—';
    report.push(`| P${p.playerId} ${cell(p.name)}（${p.isAI ? 'AI' : '玩家'}） | ${cell(p.civId)} | ${seat.total} | ${apm} | ${gap} | ${counts || '—'} |`);
  }
  report.push('', '### 政策、升代与信条指令时间轴', '',
    '时间取自指令下达 tick。v1 录像只保存指令与状态哈希，无法从日志确定指令获准或升代完成的时刻。');
  if (decisions.length) {
    report.push('', '| Tick | 游戏秒 | 玩家 | 指令 |', '|---:|---:|---|---|');
    for (const decision of decisions) report.push(decision);
  } else report.push('', '本段没有记录相关指令。');
  if ([...stats.values()].some(p => p.counts.has('set_player_autopilot'))) {
    report.push('', '托管期间自动决策由回放重建，日志只记录托管开关和显式指令，APM 与空窗仅覆盖这些记录。');
  }
  return report.join('\n');
}
