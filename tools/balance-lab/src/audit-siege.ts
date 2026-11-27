import { SIM_TPS, type EntityDef, type WeaponDef } from '../../../packages/contracts/src/index.js';
import { BASE_CONTENT_PACK } from '../../../packages/data/src/index.js';
import { computeArmorClassDamage } from '../../../packages/sim/src/systems/combat.js';

const ATTACKERS = ['battering_ram', 'mangonel', 'springald', 'trebuchet', 'bombard_cannon', 'petard', 'militia', 'knight'];
const DEFENSES = ['palisade_wall', 'stone_wall', 'watch_tower', 'keep_tower', 'town_center', 'castle'];

function entity(id: string): EntityDef {
  const def = BASE_CONTENT_PACK.entities.find(def => def.id === id);
  if (!def) throw new Error(`破拆矩阵找不到实体 ${id}`);
  return def;
}

function fortification(id: string) {
  const def = entity(id);
  if (!def.health || !def.cost) throw new Error(`破拆矩阵需要 ${id} 的生命与建造成本`);
  const { wood, stone } = def.cost;
  return { def, hp: def.health.maxHp, armor: def.health.armorByClass, wood, stone, material: wood + stone };
}

// Projectiles from one burst arrive one tick apart in stepCombatSystem.
function killTicks(weapon: WeaponDef, hits: number): number {
  if (weapon.selfDestructOnHit && hits > 1) return Infinity;
  if (weapon.projectileSpeedMilliPerTick === 0) return (hits - 1) * weapon.reloadTicks;
  const volleysBeforeLast = Math.floor((hits - 1) / weapon.burstCount);
  const impactOffset = (hits - 1) % weapon.burstCount;
  const flight = Math.max(1, Math.ceil(weapon.maxRangeMilli / weapon.projectileSpeedMilliPerTick));
  return flight + volleysBeforeLast * weapon.reloadTicks + impactOffset;
}

export function auditSiege(): string {
  const defenses = DEFENSES.map(fortification);
  const rows = [
    '## 4. 攻城破拆 TTK 与城防木石效率', '',
    '每格依次为击中次数／单兵拆除秒数／首击损失的 HP ÷ 建筑木石造价。木与石按 1∶1 合计，首击伤害以建筑满血封顶。',
    '从首次出手计时，近战直接接触，远程距建筑中心一个标称最大射程，计入弹道飞行和两次出手之间的装填。平地单目标，开火就绪，基础属性，空载冲车，骑士原地起手，守方不反击、不维修。', '',
    `| 攻方 | ${defenses.map(d => d.def.displayName).join(' | ')} |`,
    `| --- | ${defenses.map(() => '---:').join(' | ')} |`,
  ];
  for (const attacker of ATTACKERS.map(entity)) {
    const weapon = attacker.combat?.weapons[0];
    if (!weapon) throw new Error(`破拆矩阵需要 ${attacker.id} 的主武器`);
    const cells = defenses.map(({ def, hp, armor, material }) => {
      const impact = computeArmorClassDamage(weapon.damageByClass, armor, 0, 0, def);
      const hits = Math.ceil(hp / impact);
      const ticks = killTicks(weapon, hits);
      const seconds = Number.isFinite(ticks) ? String(ticks / SIM_TPS) : '∞';
      const damagePerMaterial = material > 0 ? Number((Math.min(hp, impact) / material).toPrecision(3)) : '—';
      return `${hits}／${seconds}／${damagePerMaterial}`;
    });
    rows.push(`| ${attacker.displayName} (${attacker.id}) | ${cells.join(' | ')} |`);
  }
  rows.push('', '爆破手命中即消耗。该行击数也是所需爆破手人数，∞ 表示单人无法拆除，0 秒表示第一击接触时即摧毁。', '',
    '| 城防 | 木 | 石 | 满血 HP | 每份木石购买的 HP |', '| --- | ---: | ---: | ---: | ---: |');
  for (const { def, hp, wood, stone, material } of defenses) {
    rows.push(`| ${def.displayName} (${def.id}) | ${wood} | ${stone} | ${hp} | ${material > 0 ? (hp / material).toFixed(2) : '—'} |`);
  }
  return rows.join('\n');
}
