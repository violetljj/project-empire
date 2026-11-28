import { AGE_ORDER, SIM_TPS, type EffectHook, type EntityDef, type ResourceBundle, type TechDef } from '@empire/contracts';
import { resourceKeys, type AIFrame } from './ai-context.js';
import type { Beneficiary } from './research-evidence.js';

const price = (cost?: ResourceBundle) => cost ? cost.food + cost.wood + cost.gold + cost.stone : 0;

/** Estimate a hook in the same units as a stat improvement: percentage points
 * times beneficiaries (one fully exposed recipient has a weight of 100). */
export function hookBenefit(frame: AIFrame, tech: TechDef, hook: EffectHook, weights: ReadonlyMap<EntityDef, Beneficiary>): number {
  const p = hook.params;
  const num = (k: string, fallback = 0) => typeof p[k] === 'number' ? p[k] as number : fallback;
  const tag = (d: EntityDef, name: string) => typeof p[name] !== 'string' || d.tags.includes(p[name] as string);
  const sum = (value: (d: EntityDef, w: Beneficiary) => number) => {
    let amount = 0;
    for (const [def, w] of weights) amount += value(def, w);
    return amount;
  };
  const healing = () => {
    const nearby = sum((d, w) => d.kind === 'unit' && tag(d, 'healAllyTag') ? w.fielded / 100 : 0);
    return num('healRadiusTiles') > 0 ? num('healNearby') * Math.min(4, nearby) : 0;
  };
  switch (hook.event) {
    case 'onMatchStart': {
      const markets = sum((d, w) => d.tags.includes('market') ? w.fielded : 0);
      const carts = sum((d, w) => d.kind === 'unit' && d.tags.includes('trade') ? w.fielded + w.planned : 0);
      const cavalry = sum((d, w) => d.tags.includes('cavalry') ? w.fielded + w.planned : 0);
      const influence = sum((d, w) => d.buildingAura ? w.fielded + w.futureBuilds + 100 * w.sites : 0);
      const fee = (frame.civHooks ?? []).reduce((current, h) => h.event === 'onMatchStart' &&
        typeof h.params.marketFeePercent === 'number' ? Math.min(current, h.params.marketFeePercent) : current, 20);
      return Math.max(0, fee - num('marketFeePercent', fee)) * markets +
        (num('tradeBonusGoldPctAdd') + num('tradeBonusFoodAdd')) * (carts + Math.min(100, markets / 3)) +
        num('chargeBonusPctAdd') * cavalry / 2 + num('influenceMultiplierAdd') * influence * 100;
    }
    case 'onAgeUp': {
      const rank = AGE_ORDER.indexOf(frame.view.age);
      let value = 12 * (AGE_ORDER.length - 1 - rank) * (num('ageUpGoldBonus') + num('ageUpWoodBonus'));
      const tree = frame.researchTree ?? frame.techs;
      const discarded = new Set<string>(), discounts = [...(frame.civHooks ?? [])];
      for (const known of tree) if (frame.researched.has(known.id)) {
        if (known.exclusiveGroup) discarded.add(known.exclusiveGroup);
        discounts.push(...known.hooks);
      }
      const factors = AGE_ORDER.map(age => discounts.reduce((factor, h) => {
        const scale = h.params[age];
        return h.event === 'onAgeUp' && typeof scale === 'number' ? Math.trunc(factor * Math.round(scale * 1000) / 1000) : factor;
      }, 1000));
      const alternatives = new Map<string, number>();
      for (const other of tree) {
        if (other.id === tech.id || frame.researched.has(other.id) || (other.exclusiveGroup && discarded.has(other.exclusiveGroup))) continue;
        const ready = Math.max(rank, AGE_ORDER.indexOf(other.age));
        // Research can be carried over into a later discounted age. A distant
        // age and optional tech lines only consume a fraction of the nominal bill.
        let saving = 0;
        for (let i = ready; i < AGE_ORDER.length; i++) {
          // The complete tree carries base prices; older callers may only supply this age's priced catalogue.
          const effectivePrice = frame.researchTree ? factors[i]! / 1000 : 1;
          saving = Math.max(saving, effectivePrice * (1 - num(AGE_ORDER[i]!, 1)) / (1 + i - rank));
        }
        const benefit = price(other.cost) * saving * 2;
        if (other.exclusiveGroup) alternatives.set(other.exclusiveGroup, Math.max(benefit, alternatives.get(other.exclusiveGroup) ?? 0));
        else value += benefit;
      }
      for (const benefit of alternatives.values()) value += benefit;
      return value;
    }
    case 'onBuildingComplete': {
      const heal = healing();
      return sum((d, w) => d.kind === 'building' && tag(d, 'tagFilter') ?
        (w.sites + w.futureBuilds / 100) * (num('flatWoodRefund') + price(d.cost) * num('refundPercent') / 100 + heal) * 12 : 0);
    }
    case 'onUnitSpawn': {
      if (typeof p.withinAuraOf === 'string') {
        const aura = frame.defs.get(p.withinAuraOf);
        if (!aura || !weights.get(aura)?.fielded) return 0;
      }
      const refund = resourceKeys.reduce((v, k) => v + num(k + 'Refund'), 0);
      return sum((d, w) => d.kind === 'unit' && tag(d, 'tagFilter') ?
        (refund + (p.enableBallistics && d.combat?.weapons.some(weapon => weapon.maxRangeMilli >= 2000) ? 15 : 0)) *
          (w.planned + w.fielded / 2) : 0);
    }
    case 'onKill': {
      const army = frame.army.length;
      const loot = resourceKeys.reduce((v, key) => v + num(key), 0);
      const buff = num('attackBuffPct') * Math.min(army, 12) * Math.min(1, num('buffTicks') / (20 * SIM_TPS));
      return (loot + healing() + buff) * Math.min(20, army) * 12 /
        (Math.max(1, num('everyNKills')) * (p.victimKind === 'building' ? 4 : 1));
    }
    case 'periodicAura':
      return sum((d, w) => (!p.targetKind || d.kind === p.targetKind) && tag(d, 'tagFilter') && d.health ?
        w.fielded * Math.min(25, 100 * num('healAmount') * 20 * SIM_TPS /
          (Math.max(1, num('intervalTicks')) * d.health.maxHp)) : 0);
    default: return 0;
  }
}
