// Parse only the scenario's fixed, non-secret checkpoint. Never attach raw
// Rust stdout / stderr to a report (the interactive host prints a join code).
import { ComparisonIssue, compareField, fieldRole } from './field-flow.mjs';

const token = value => typeof value === 'string' && /^[0-9a-f]{16}$/.test(value);

export function checkpoint(line) {
  const point = /LAN 2v2 seed=1000 teams=0,0,1,1 seat=([01]) tick=90 hash=([a-f0-9]{8}) tag=([a-f0-9]{16}) orders=([a-f0-9]{16}) counts=1,1 worlds=((?:[a-f0-9]{8},){29}[a-f0-9]{8})$/.exec(line);
  if (!point) return;
  const [, seat, hash, tag, orders, hashes] = point;
  const worlds = hashes.split(',');
  if (worlds.at(-1) !== hash || new Set(worlds).size < 2) return;
  return { seat: Number(seat), seed: 1000, teams: [0, 0, 1, 1], tick: 90, hash,
    hashKind: 'world', worlds, tag, orders, counts: [1, 1] };
}

export function compare(points) {
  if (points.length !== 2) throw new ComparisonIssue('需要同一局的两席记录。');
  const [host, guest] = [...points].sort((a, b) => a.seat - b.seat);
  if (host.seat !== 0 || guest.seat !== 1) throw new ComparisonIssue('两份记录必须来自不同席位。');
  if (!token(host.tag) || host.tag !== guest.tag) throw new ComparisonIssue('来自不同房间，不能跨场比对。');
  if ([host, guest].some(point => point.tick !== 90 || point.seed !== 1000 ||
    JSON.stringify(point.teams) !== '[0,0,1,1]' || JSON.stringify(point.counts) !== '[1,1]')) {
    throw new ComparisonIssue('开局、席位指令数或检查点不匹配。');
  }
  if (!token(host.orders) || host.orders !== guest.orders) throw new ComparisonIssue('双方回合指令不一致。');
  for (const point of [host, guest]) {
    if (point.hashKind !== 'world' || !Array.isArray(point.worlds)) {
      throw new ComparisonIssue('旧版报告没有逐回合世界校验，请双方用新版复核包重测。');
    }
    if (point.worlds.length !== 30 || point.worlds.at(-1) !== point.hash ||
      point.worlds.some(value => typeof value !== 'string' || !/^[a-f0-9]{8}$/.test(value)) ||
      new Set(point.worlds).size < 2) throw new ComparisonIssue('逐回合世界校验缺失或无效。');
  }
  const mismatch = host.worlds.findIndex((hash, turn) => hash !== guest.worlds[turn]);
  if (mismatch >= 0) throw new ComparisonIssue(`第 ${(mismatch + 1) * 3} 刻世界校验不一致。`);
  if (!/^[a-f0-9]{8}$/.test(host.hash) || host.hash !== guest.hash) throw new ComparisonIssue('同一时刻世界校验不一致。');
  return { tick: 90, turns: 30, commands: [1, 1], hash: host.hash, hashKind: 'world' };
}

export function compareReports(records) {
  if (records.length !== 2 || records.some(report => report?.runMode !== 'fresh' ||
    !Array.isArray(report.checkpoints) || report.checkpoints.length !== 1 || !report.checkpoints[0])) {
    throw new ComparisonIssue('请使用两端分别实跑生成的单席报告。');
  }
  const flow = records.some(r => fieldRole(r.mode));
  if (flow || records.some(report => report.kit != null)) {
    if (!records.every(report => report.kit === 1 && report.ok === true && report.passed === 1 &&
      (flow ? !!fieldRole(report.mode) : report.mode === (report.checkpoints[0].seat === 0 ? 'host' : 'guest')) &&
      ['exeSha256', 'inputSha256'].every(key => /^[0-9a-f]{64}$/.test(report[key]) && report[key] === records[0][key]))) {
      throw new ComparisonIssue('两端需使用同一份复核包并实跑成功。');
    }
  }
  return flow ? compareField(records) : compare(records.map(report => report.checkpoints[0]));
}
