import {
  AGE_ORDER, type AgeDef, type EconomicPolicyDef, type EntityDef, type ImperialDoctrineDef,
  type StatModifier, type TechDef, type VisibleEntityView,
} from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { AgeAdvancement } from './age-advancement.js';
import type { AIFrame } from './ai-context.js';
import { matchesModifier, modifierBenefit, researchOptions } from './research-planner.js';
import type { Posture } from './strategic-posture.js';
import { TradeGovernance } from './trade-governance.js';

type PolicyUse = 'settlement' | 'timber' | 'commerce' | 'mobilization';

function activeModifier(frame: AIFrame, mod: StatModifier): boolean {
  const cond = mod.condition;
  if (!cond) return true;
  const age = AGE_ORDER.indexOf(frame.view.age);
  return (!cond.minAge || age >= AGE_ORDER.indexOf(cond.minAge)) &&
    (!cond.maxAge || age <= AGE_ORDER.indexOf(cond.maxAge)) &&
    (!cond.requiresTech || frame.researched.has(cond.requiresTech));
}

function policyUse(frame: AIFrame, posture: Posture): PolicyUse {
  if (posture === 'defend' || posture === 'siege') return 'mobilization';
  const fieldForce = frame.army.length >= frame.rules.attackSize;
  if (fieldForce && (posture === 'raid' || (posture === 'pressure' &&
      (frame.view.visibleEnemies.length > 0 || frame.army.some(unit => unit.action === 'attacking'))))) {
    return 'mobilization';
  }
  const enemies = frame.view.visibleEnemies.filter(unit => {
    const def = frame.enemyDefs.get(unit.defId);
    return def?.kind === 'unit' && def.combat && !def.gatherer;
  }).length;
  if (enemies >= 3 && enemies * 2 > frame.army.length * 3) return 'mobilization';
  // A funded TC with a founder already on local timber can afford to shift
  // income toward building materials before farms or a standing army exist.
  const home = frame.home;
  if (frame.view.age === 'dark' && frame.workers.length >= 3 && frame.workers.length <= 4 && home) {
    const recruit = frame.defs.get(frame.workers[0]!.defId)?.cost?.food;
    if (recruit && frame.budget.funds.food >= 2 * recruit && frame.workers.some(w =>
      frame.harvestJob?.(w.id) === 'wood' && (w.x - home.x) ** 2 + (w.y - home.y) ** 2 <= 4500 ** 2 &&
      frame.view.visibleResources.some(node => frame.defs.get(node.defId)?.resourceNode?.resourceType === 'wood' &&
        (w.x - node.x) ** 2 + (w.y - node.y) ** 2 <= 2300 ** 2))) return 'timber';
  }
  const profile = frame.profile;
  if (profile && profile.tradeBias >= 65 && (frame.view.prosperityTier ?? 0) > 0 &&
      frame.own.some(e => frame.defs.get(e.defId)?.tags.includes('market') &&
        (e.constructionProgress ?? 1) >= 0.5)) return 'commerce';
  if (profile && posture === 'boom' && profile.boomBias > profile.tradeBias + 20 &&
      (frame.view.prosperityTier ?? 0) < 2 &&
      !frame.own.some(e => frame.defs.get(e.defId)?.tags.includes('trade'))) return 'settlement';
  if ((frame.view.prosperityTier ?? 0) >= 2 || frame.own.some(e => {
    const d = frame.defs.get(e.defId);
    return (e.constructionProgress ?? 1) >= 1 && (d?.tags.includes('trade') || d?.tags.includes('market'));
  })) return 'commerce';
  return 'settlement';
}

// Compare policies on their declared recipients and stat changes. Use base stats for this
// comparison so the policy already in force does not distort its competitors' scores.
function policyScore(frame: AIFrame, policy: EconomicPolicyDef, use: PolicyUse, registry: ContentRegistry): number {
  if (use === 'commerce') return policy.tradeYieldPct + policy.prosperityTaxBonusPct + policy.marketFeeDiscountPct;
  let score = 0;
  for (const mod of policy.modifiers) {
    if (!activeModifier(frame, mod)) continue;
    const gathering = mod.stat === 'gatherer.gatherPerTickMilli.food' || mod.stat === 'gatherer.gatherPerTickMilli.wood';
    const crop = mod.stat === 'resourceNode.initialAmount';
    const recruitment = mod.stat === 'trainTicks' || mod.stat.startsWith('cost.');
    if (use === 'timber' ? !gathering : use === 'settlement' ? !gathering && !crop : !recruitment) continue;
    let total = 0, count = 0;
    for (const def of registry.entities.values()) {
      if (frame.disabled.has(def.id) || !matchesModifier(def, mod)) continue;
      if (crop ? !def.resourceNode?.isFarm : def.kind !== 'unit') continue;
      if ((gathering && !def.gatherer) || (recruitment && (!def.combat || def.gatherer))) continue;
      total += modifierBenefit(def, mod);
      count++;
    }
    const food = mod.stat === 'gatherer.gatherPerTickMilli.food';
    const weight = use === 'timber' ? (food ? 1 : 2) : (food ? 2 : 1);
    if (count) score += Math.trunc(total * weight / count);
  }
  return score;
}

/** Fielded forces carry most of the vote. An unlocked line that a completed producer
 * could train, or a civilization's own signature unit, breaks ties in a small army. */
function doctrineRoster(frame: AIFrame): Map<EntityDef, number> {
  const roster = new Map<EntityDef, number>();
  const trainable = new Set<string>();
  for (const unit of frame.own) {
    if ((unit.constructionProgress ?? 1) < 1) continue;
    const def = frame.defs.get(unit.defId);
    if (!def) continue;
    roster.set(def, (roster.get(def) ?? 0) + 12);
    for (const id of def.production?.trainableIds ?? []) trainable.add(id);
  }
  for (const id of frame.uniqueUnits) trainable.add(id);
  for (const id of trainable) {
    const def = frame.defs.get(id);
    if (def && !frame.disabled.has(id) && AGE_ORDER.indexOf(def.age) <= AGE_ORDER.indexOf(frame.view.age)) {
      roster.set(def, (roster.get(def) ?? 0) + (frame.uniqueUnits.has(id) ? 2 : 1));
    }
  }
  return roster;
}

function doctrineValue(frame: AIFrame, doctrine: ImperialDoctrineDef, roster: Map<EntityDef, number>): number {
  let score = 0;
  for (const [def, count] of roster) {
    let benefit = 0;
    for (const mod of doctrine.modifiers) {
      if (activeModifier(frame, mod) && matchesModifier(def, mod)) benefit += modifierBenefit(def, mod);
    }
    if (def.tags.includes('trade')) benefit += doctrine.tradeYieldPct;
    if (def.tags.includes('market') && doctrine.marketNoPricePenalty) benefit += 15;
    if (def.kind === 'building' && def.tags.includes('defense')) benefit += 2 * doctrine.fortRepairPer40Ticks;
    score += count * benefit;
  }
  return score;
}

export class ImperialGovernance {
  readonly advancement = new AgeAdvancement();
  readonly trade = new TradeGovernance();
  private readonly policies = new Map<PolicyUse, string | undefined>();
  private policyAge?: AIFrame['view']['age'];
  private policyTechs?: ReadonlySet<string>;

  private setPolicy(frame: AIFrame, posture: Posture, registry: ContentRegistry): void {
    const { view } = frame;
    if ((view.policyCooldownTicks ?? 0) > 0 || !registry.economicPolicies.size) return;
    // Older hosts do not expose policy state or acknowledge policy changes.
    if (view.economicPolicyId === undefined && view.policyCooldownTicks === undefined &&
        view.prosperityTier === undefined && view.visibleObjectives === undefined) return;
    if (this.policyAge !== view.age || this.policyTechs !== frame.researched) {
      this.policies.clear();
      this.policyAge = view.age;
      this.policyTechs = frame.researched;
    }
    const use = policyUse(frame, posture);
    if (!this.policies.has(use)) {
      let winner: string | undefined, highest = use === 'timber' ? -Infinity : 0;
      for (const policy of registry.economicPolicies.values()) {
        const score = policyScore(frame, policy, use, registry);
        if (score > highest || (score === highest && winner !== undefined && policy.id < winner)) {
          winner = policy.id;
          highest = score;
        }
      }
      this.policies.set(use, winner);
    }
    const id = this.policies.get(use);
    if (id && id !== view.economicPolicyId) {
      frame.budget.issue({ type: 'set_economic_policy', playerId: view.playerId, policyId: id });
    }
  }

  /** Returns true when this decision reserves prestige for a permanent doctrine. */
  govern(frame: AIFrame, posture: Posture, registry: ContentRegistry): boolean {
    if (!frame.rules.microDepth) return false;
    this.setPolicy(frame, posture, registry);
    const { view } = frame;
    if (view.doctrineId) return false;
    const age = AGE_ORDER.indexOf(view.age);
    const eligible = [...registry.doctrines.values()].filter(d => AGE_ORDER.indexOf(d.minAge) <= age);
    if (!eligible.length) return false;
    const affordable = eligible.filter(d => d.prestigeCost <= (view.prestige ?? 0));
    if (!affordable.length) return posture !== 'defend';
    const roster = doctrineRoster(frame);
    let best: ImperialDoctrineDef | undefined, bestValue = -Infinity;
    for (const doctrine of affordable) {
      const value = doctrineValue(frame, doctrine, roster);
      // Between compatible choices, favor the civilization's long-term composition.
      // A large standing army or an emergency can outweigh that preference.
      const preferred = frame.profile?.preferredDoctrineId === doctrine.id && posture !== 'defend';
      const score = preferred ? value + Math.trunc(value / 3) : value;
      if (score > bestValue || (score === bestValue && best && (doctrine.prestigeCost < best.prestigeCost ||
          (doctrine.prestigeCost === best.prestigeCost && doctrine.id < best.id)))) {
        best = doctrine;
        bestValue = score;
      }
    }
    if (best) frame.budget.issue({ type: 'adopt_doctrine', playerId: view.playerId, doctrineId: best.id });
    return true;
  }

  startResearch(frame: AIFrame, host: VisibleEntityView, building: EntityDef, scores: ReadonlyMap<string, number>,
    pending: Set<string>, reserve?: AgeDef, signatureOnly = false): TechDef | undefined {
    const castle = building.tags.includes('castle');
    if (!frame.techs.some(t => !frame.researched.has(t.id) && !pending.has(t.id) &&
        (!signatureOnly || frame.uniqueTechs.has(t.id)) &&
        (t.researchedAtIds.includes(building.id) || (castle && frame.uniqueTechs.has(t.id))) &&
        frame.budget.canAfford(t.cost))) return;
    const tech = researchOptions(frame, building, scores, reserve, pending)
      .find(option => (!signatureOnly || frame.uniqueTechs.has(option.id)) && frame.budget.canAfford(option.cost));
    if (!tech || !frame.budget.issue({ type: 'research', playerId: frame.view.playerId,
      buildingId: host.id, techId: tech.id }, tech.cost)) return;
    pending.add(tech.id);
    return tech;
  }
}
