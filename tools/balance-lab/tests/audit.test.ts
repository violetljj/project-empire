import { describe, expect, it } from 'vitest';
import { BASE_CONTENT_PACK } from '../../../packages/data/src/index.js';
import type { EntityDef } from '../../../packages/contracts/src/index.js';
import { computeArmorClassDamage } from '../../../packages/sim/src/systems/combat.js';
import { auditArmor } from '../src/audit-armor.js';

function fixture(): EntityDef[] {
  const get = (id: string) => structuredClone(BASE_CONTENT_PACK.entities.find(e => e.id === id)!);
  const spear = get('spearman');
  const worker = get('villager');
  const rider = get('knight');
  spear.combat!.weapons[0]!.damageByClass = { melee: 1, cavalry: 6, camel: 5 };
  spear.health!.armorByClass = { cavalry: 6, camel: 5 };
  worker.health!.armorByClass = { melee: 4 };
  rider.health!.armorByClass = { cavalry: 0, camel: 5 };
  return [spear, worker, rider];
}

describe('armor-class audit', () => {
  it('counts one offending shot per weapon/target and preserves the damage floor and both leaked channels', () => {
    const leaking: typeof computeArmorClassDamage = (attack, armor) => Math.max(1,
      Object.entries(attack).reduce((n, [key, value]) => n + Math.max(0, value - (armor[key] ?? 0)), 0));
    const report = auditArmor(fixture(), leaking);
    expect(report).toContain('1 处特攻护甲泄露');
    expect(report).toContain('villager 1→11（+10，cavalry+camel）');
    expect(report).not.toContain('knight ');
  });

  it('automatically clears when bonus channels require a declared target class', () => {
    const fixed: typeof computeArmorClassDamage = (attack, armor, a, b, target) =>
      computeArmorClassDamage(Object.fromEntries(Object.entries(attack).filter(([k]) =>
        k === 'melee' || k === 'pierce' || armor[k] !== undefined)), armor, a, b, target);
    expect(auditArmor(fixture(), fixed)).toContain('✅ 0 处特攻护甲泄露');
  });
});
