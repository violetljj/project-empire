import type { EntityDef } from '../../../packages/contracts/src/index.js';
import { computeArmorClassDamage } from '../../../packages/sim/src/systems/combat.js';

// Old data includes high cavalry/camel resistances on foot soldiers to suppress
// unwanted bonuses. Treat role tags as independent evidence of target identity.
function isIntendedTarget(target: EntityDef, channel: string): boolean {
  if (channel === 'building') return target.kind === 'building';
  if (channel === 'cavalry') return target.tags.includes('cavalry') && !target.tags.includes('camel');
  if (channel === 'wall') return target.tags.includes('wall') || target.tags.includes('gate');
  if (channel === 'stone_defense' || channel === 'fire') {
    return target.health?.armorByClass[channel] !== undefined;
  }
  return target.tags.includes(channel);
}

interface Leak {
  target: string;
  actual: number;
  expected: number;
  channels: string[];
}

type ResolveDamage = typeof computeArmorClassDamage;

export function auditArmor(entities: readonly EntityDef[], resolve: ResolveDamage = computeArmorClassDamage): string {
  const targets = entities.filter(def => def.health && (def.kind === 'unit' || def.kind === 'building'));
  const rows: string[] = [];
  let probes = 0, leakingHits = 0, weapons = 0;
  for (const attacker of entities) {
    if (attacker.kind !== 'unit' && attacker.kind !== 'building') continue;
    for (const weapon of attacker.combat?.weapons ?? []) {
      weapons++;
      const attack = Object.entries(weapon.damageByClass);
      const leaks: Leak[] = [];
      for (const target of targets) {
        const foreign = attack.filter(([k, dmg]) =>
          dmg > 0 && k !== 'melee' && k !== 'pierce' && !isIntendedTarget(target, k));
        if (!foreign.length) continue;
        probes++;
        const armor = target.health!.armorByClass;
        const foreignKeys = new Set(foreign.map(([k]) => k));
        const clean = Object.fromEntries(attack.filter(([k]) => !foreignKeys.has(k)));
        const expected = resolve(clean, armor, 1, 1, target);
        const actual = resolve(weapon.damageByClass, armor, 1, 1, target);
        if (actual <= expected) continue;
        // Restore each channel against a positive physical baseline to see whether
        // it contributes even if the simulation's minimum-one floor would mask it.
        const base = { pierce: Math.max(0, armor.pierce ?? 0) + 1 };
        const channels = foreign.filter(([k, dmg]) =>
          resolve({ ...base, [k]: dmg }, armor, 1, 1, target) > 1).map(([k]) => k);
        leaks.push({ target: target.id, actual, expected, channels });
      }
      leakingHits += leaks.length;
      if (!leaks.length) continue;
      const examples = pickExamples(leaks).map(l =>
        `${l.target} ${l.expected}→${l.actual}（+${l.actual - l.expected}，${l.channels.join('+')}）`);
      rows.push(`| ${attacker.id} / ${weapon.id} | ${leaks.length} | +${Math.max(...leaks.map(l => l.actual - l.expected))} | ${examples.join('；')} |`);
    }
  }
  const summary = leakingHits > 0 ? `⚠️ ${leakingHits} 处特攻护甲泄露，涉及 ${rows.length} 件武器。` : '✅ 0 处特攻护甲泄露';
  return [
    '## 1. 护甲类特攻泄露', '', summary, '',
    `扫描 ${weapons} 件单位及建筑武器、${targets.length} 种有生命值的单位和建筑。对 ${probes} 个带非目标加成的武器／目标组合逐一比较同高地单发结算。每件武器对每种目标只计一处。`,
    '预期伤害保留基础物理与适用加成，实算伤害使用完整攻击表。两次都传入真实目标及护甲，保留最低 1 点伤害。类别按目标身份标签识别，建筑按实体类型，城门计入墙类，石防及火类按显式护甲识别。',
    ...(rows.length ? ['', '| 攻方 / 武器 | 泄露目标数 | 最大多算 HP/发 | 代表目标　预期→实算（额外伤害，通道） |',
      '|---|---:|---:|---|', ...rows] : []),
  ].join('\n');
}

function pickExamples(leaks: Leak[]): Leak[] {
  const examples: Leak[] = [];
  // Include a civilian, front line and fortification when the affected targets allow.
  for (const ids of [['villager'], ['spearman', 'frost_berserker', 'knight'], ['castle']]) {
    const example = ids.map(id => leaks.find(l => l.target === id)).find(l => l !== undefined);
    if (example) examples.push(example);
  }
  return [...new Set([...examples, ...leaks])].slice(0, 3);
}
