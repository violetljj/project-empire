import { parseArgs } from 'node:util';
import type { Sweep } from './sweep.js';

function integer(input: string, flag: string, min = 1, max = 0x7fffffff): number {
  const n = Number(input);
  if (!/^\d+$/.test(input) || !Number.isSafeInteger(n) || n < min || n > max) {
    throw new Error(`--${flag} 需要 ${min} 到 ${max} 之间的整数`);
  }
  return n;
}

export function parseSweep(args: string[]) {
  const string = { type: 'string' } as const;
  const { values } = parseArgs({ args, options: {
    mode: string, units: string, seed: string, matches: string, ticks: string,
    hp: { type: 'string', multiple: true }, budget: string, json: string, help: { type: 'boolean', short: 'h' },
  } });
  if (values.help) return undefined;
  const mode = values.mode ?? 'skirmish';
  if (mode !== 'skirmish' && mode !== 'engine') throw new Error('--mode 只支持 skirmish 或 engine');
  const units = (values.units ?? 'spearman,knight').split(',').map(s => s.trim());
  if (units.length !== 2 || !units[0] || !units[1]) throw new Error('--units 格式应为 A,B');
  const matches = integer(values.matches ?? (mode === 'skirmish' ? '1000' : '32'), 'matches');
  const ticks = integer(values.ticks ?? '800', 'ticks');
  if (!Number.isSafeInteger(matches * ticks)) throw new Error('单个赛程的总 tick 超出安全整数范围');
  if (values.json !== undefined && !values.json.trim()) throw new Error('--json 报告路径不能为空');

  const axes: Sweep['axis'][] = [];
  function parameter(input: string, unit?: string) {
    const flag = unit ? 'hp' : 'budget';
    const [low, high, extra] = input.split(':');
    const from = integer(low!, flag);
    if (high === undefined) return from;
    if (axes.length || extra !== undefined) throw new Error('只支持一个闭区间，如 --hp knight=90:190 或 --budget 600:1400');
    const to = integer(high, flag, from);
    axes.push(unit ? { kind: 'hp', unit, from, to } : { kind: 'budget', from, to });
    return from;
  }
  const budget = parameter(values.budget ?? '1000');
  const hp = new Map<string, number>();
  for (const entry of values.hp ?? []) {
    const m = /^([\w-]+)=(.+)$/.exec(entry);
    if (!m || hp.has(m[1]!) || !units.includes(m[1]!)) throw new Error('请为参战兵种各指定一次 --hp 生命值或区间');
    hp.set(m[1]!, parameter(m[2]!, m[1]!));
  }
  const [axis] = axes;
  if (!axis) throw new Error('需要 --hp 兵种=下限:上限 或 --budget 下限:上限');
  if (mode === 'engine' && axis.kind === 'hp') throw new Error('正式引擎仅支持预算扫描，HP 区间请用 skirmish');
  const config: Sweep = {
    mode, matches, ticks, units: [units[0], units[1]], budget, hp: Object.fromEntries(hp), axis,
    seed: integer(values.seed ?? '202611', 'seed', 0, 0xffffffff),
  };
  return { config, json: values.json };
}
