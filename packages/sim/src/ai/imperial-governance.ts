import {
  AGE_ORDER, type EconomicPolicyDef, type EntityDef, type ImperialDoctrineDef,
  type ResourceBundle, type ResourceType, type StatModifier,
} from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { AgeAdvancement } from './age-advancement.js';
import { resourceKeys, type AIFrame } from './ai-context.js';
import { trainedUnits } from './civ-production.js';
import { matchesModifier, modifierBenefit } from './research-planner.js';
import type { Posture } from './strategic-posture.js';
import { TradeGovernance } from './trade-governance.js';

function activeModifier(frame: AIFrame, mod: StatModifier): boolean {
  const cond = mod.condition;
  if (!cond) return true;
  const age = AGE_ORDER.indexOf(frame.view.age);
  return (!cond.minAge || age >= AGE_ORDER.indexOf(cond.minAge)) &&
    (!cond.maxAge || age <= AGE_ORDER.indexOf(cond.maxAge)) &&
    (!cond.requiresTech || frame.researched.has(cond.requiresTech));
}

function policyForecast(frame: AIFrame, posture: Posture, registry: ContentRegistry) {
  const { view } = frame;
  const crews = new Map<EntityDef, ResourceBundle>(), production = new Map<EntityDef, number>();
  const hostile = view.visibleEnemies.filter(e => {
    const def = frame.enemyDefs.get(e.defId);
    return def?.kind === 'unit' && def.combat?.weapons.length && !def.gatherer;
  });
  const urgent = posture === 'defend' || !!frame.crisis;
  const combat = urgent || frame.army.some(e => e.action === 'attacking') ||
    (hostile.length >= 2 && frame.army.length >= frame.rules.attackSize) || posture === 'siege';
  const capacity = new Map<EntityDef, number>();
  let nodes: Map<number, ResourceType> | undefined;
  let activeCarts = 0, markets = 0, farms = 0;
  let hasNavalAssets = false;
  for (const e of frame.own) {
    const def = frame.defs.get(e.defId);
    if (!def || (e.constructionProgress ?? 1) < 1) continue;
    hasNavalAssets ||= def.tags.includes('dock') || def.tags.includes('ship') || def.tags.includes('fishing_boat');
    if (def.tags.includes('trade') && e.action === 'trading') activeCarts++;
    if (def.tags.includes('market')) markets++;
    if (def.resourceNode?.isFarm) farms++;
    if (def.production?.trainableIds.length) capacity.set(def, (capacity.get(def) ?? 0) + 1);
    if (!def.gatherer) continue;
    const base = registry.entities.get(def.id)!;
    let jobs = crews.get(base);
    if (!jobs) crews.set(base, jobs = { food: 0, wood: 0, gold: 0, stone: 0 });
    let job = e.carryType ?? frame.harvestJob?.(e.id);
    if (e.action === 'gathering' && e.workTargetId !== undefined && !job) {
      if (!nodes) {
        nodes = new Map();
        for (const node of view.visibleResources) {
          const resource = frame.defs.get(node.defId)?.resourceNode;
          if (resource) nodes.set(node.id, resource.resourceType);
        }
        for (const crop of frame.own) {
          if (frame.defs.get(crop.defId)?.resourceNode?.isFarm) nodes.set(crop.id, 'food');
        }
      }
      job = nodes.get(e.workTargetId);
    }
    job ??= e.action === 'gathering' && def.tags.includes('fishing_boat') ? 'food' : undefined;
    if (job && e.action !== 'building' && e.action !== 'repairing') jobs[job]++;
  }

  for (const [host, count] of capacity) {
    const units = trainedUnits(host, frame);
    const villager = units.find(u => u.tags.includes('villager'));
    if (villager) {
      const base = registry.entities.get(villager.id)!;
      let jobs = crews.get(base);
      if (!jobs) crews.set(base, jobs = { food: 0, wood: 0, gold: 0, stone: 0 });
      // The next recruit needs food. An underfunded settlement needs lumber
      // before it can add farms, houses and production, even with a full larder.
      jobs.food += view.resources.food < 2 * (villager.cost?.food ?? 50) ? 2 : 1;
      if (view.age !== 'dark' && frame.workers.length && view.resources.gold < 300) jobs.gold++;
      if (frame.workers.length && view.resources.wood < 150 && view.resources.food > view.resources.wood * 2) {
        jobs.wood += Math.min(8, Math.ceil((150 - view.resources.wood) / 25));
      }
    }
    const choices = units.filter(u => u.tags.includes('military') || u.tags.includes('fishing_boat'));
    if (!choices.length) continue;
    // A free scout is not evidence that an idle Dark-age barracks is running.
    // Don't count hypothetical land recruits against the real food line in
    // peacetime. A fishing dock is an economic producer even without troops.
    if (view.age === 'dark' && frame.workers.length && !combat && !hostile.length &&
        !choices.some(unit => unit.tags.includes('fishing_boat') || frame.army.some(e => e.defId === unit.id))) continue;
    // Split throughput across legal choices. A barracks with eight upgrades
    // still has only one queue. Contact increases the value of filling it.
    for (const unit of choices) {
      const base = registry.entities.get(unit.id)!;
      const load = Math.round(count * (combat ? 400 : frame.army.length ? 95 : 40) / choices.length);
      production.set(base, (production.get(base) ?? 0) + load);
    }
  }
  if (urgent && !production.size && hostile[0]) {
    const muster = frame.buildings.find(def => !frame.disabled.has(def.id) &&
      AGE_ORDER.indexOf(def.age) <= AGE_ORDER.indexOf(view.age) &&
      trainedUnits(def, frame).some(unit => unit.tags.includes('military')));
    const defender = muster && trainedUnits(muster, frame).find(unit => unit.tags.includes('military'));
    if (defender) production.set(registry.getEntity(defender.id), 100 * Math.max(2, hostile.length));
  }
  const tax = registry.prosperityTiers.find(t => t.tier === view.prosperityTier)?.taxGoldPer60Ticks ?? 0;
  // Price protection is useful when there is both a market and a stockpile to sell.
  const exchange = markets && resourceKeys.some(k => view.resources[k] >= 300) &&
    resourceKeys.some(k => view.resources[k] < 60) ? 1 : 0;
  return { crews, production, activeCarts, farms, tax, exchange, urgent, hasNavalAssets };
}

function policyScore(frame: AIFrame, policy: EconomicPolicyDef, forecast: ReturnType<typeof policyForecast>): number {
  const { crews, production, activeCarts, farms, tax, exchange } = forecast;
  // Under immediate threat the town must survive before it realizes future tax income.
  let score = activeCarts * 2 * policy.tradeYieldPct + Math.trunc(tax * policy.prosperityTaxBonusPct / (forecast.urgent ? 12 : 3)) +
    exchange * policy.marketFeeDiscountPct;
  for (const mod of policy.modifiers) {
    if (!activeModifier(frame, mod)) continue;
    if (mod.stat.startsWith('gatherer.gatherPerTickMilli.')) {
      const key = resourceKeys.find(r => mod.stat.endsWith('.' + r));
      if (key) for (const [worker, jobs] of crews) {
        // The scarce input limits the next production cycle; an extra delivery
        // of an already plentiful resource cannot unlock it.
        const scarce = key === 'food' || key === 'wood' ? frame.view.resources[key] < 100 &&
          frame.view.resources[key === 'food' ? 'wood' : 'food'] >= 200 : false;
        if (matchesModifier(worker, mod)) score += jobs[key] * modifierBenefit(worker, mod) * (scarce ? 2 : 1);
      }
    } else if (mod.stat === 'resourceNode.initialAmount' && farms) {
      const farm = frame.buildings.find(b => b.resourceNode?.isFarm && matchesModifier(b, mod));
      if (farm) score += Math.trunc(Math.min(3, farms) * modifierBenefit(farm, mod) / 3);
    } else if (mod.stat === 'trainTicks' || mod.stat.startsWith('cost.')) {
      for (const [unit, load] of production) {
        if (matchesModifier(unit, mod)) score += Math.trunc(modifierBenefit(unit, mod) * load / 100);
      }
    } else if (mod.stat === 'locomotion.speedMilliPerTick' && activeCarts) {
      const cart = frame.own.find(e => e.action === 'trading' && matchesModifier(frame.defs.get(e.defId)!, mod));
      if (cart) score += activeCarts * modifierBenefit(frame.defs.get(cart.defId)!, mod);
    }
  }
  return score;
}

// Predict a line's next reinforcements and fortifications separately from the
// fielded force. A longer tech tree is not itself a larger production plan.
function doctrineRoster(frame: AIFrame, posture: Posture): Map<EntityDef, number> {
  const roster = new Map<EntityDef, number>(), profile = frame.profile;
  const candidates = new Set<EntityDef>();
  const add = (def: EntityDef, weight: number) => roster.set(def, (roster.get(def) ?? 0) + weight);
  for (const unit of frame.own) {
    const def = frame.defs.get(unit.defId);
    if (!def) continue;
    if ((unit.constructionProgress ?? 1) >= 1 || def.tags.includes('defense')) {
      add(def, def.tags.includes('trade') && unit.action !== 'trading' ? 1 : 12);
    }
    if (def.production) for (const candidate of trainedUnits(def, frame)) candidates.add(candidate);
  }
  const rank = AGE_ORDER.indexOf(frame.view.age);
  const sacred = posture === 'sacred' || (frame.view.visibleObjectives ?? []).some(e =>
    frame.enemyDefs.get(e.defId)?.tags.includes('sacred_site') && e.sacredOwnerId !== frame.view.playerId);
  for (const def of frame.defs.values()) {
    if (frame.disabled.has(def.id) || AGE_ORDER.indexOf(def.age) > rank) continue;
    if (def.kind === 'unit' && (frame.uniqueUnits.has(def.id) ||
      profile?.preferredUnitTags.some(tag => def.tags.includes(tag)) ||
      (sacred && def.tags.includes('monk')) || (posture === 'siege' && def.tags.includes('siege')))) candidates.add(def);
  }
  // Normalize the projected wave: five compatible archer definitions compete
  // for the same future training slots, rather than five independent armies.
  const intentions = new Map<EntityDef, number>();
  let total = 0;
  for (const def of candidates) {
    if (!def.tags.some(t => ['military', 'trade', 'monk'].includes(t))) continue;
    let intent = 1;
    for (const [index, tag] of (profile?.preferredUnitTags ?? []).entries()) {
      if (def.tags.includes(tag)) intent += Math.max(2, 12 - 2 * index);
    }
    if (def.tags.includes('trade')) intent += Math.max(0, Math.trunc(((profile?.tradeBias ?? 50) - 50) / 3));
    if (sacred && def.tags.includes('monk')) intent += 30;
    if (posture === 'siege' && def.tags.includes('siege')) intent += 20;
    if (frame.uniqueUnits.has(def.id)) intent += 5;
    if (profile?.avoidUnitTags.some(tag => def.tags.includes(tag))) intent = Math.max(1, Math.trunc(intent / 4));
    intentions.set(def, intent);
    total += intent;
  }
  for (const [def, intent] of intentions) add(def, Math.round(48 * intent / total));
  const fort = frame.buildings.find(b => b.tags.includes('defense') && b.tags.includes('castle') &&
    !frame.disabled.has(b.id) && AGE_ORDER.indexOf(b.age) <= rank);
  if (fort) add(fort, Math.trunc((profile?.fortifyBias ?? 40) / 3) + (posture === 'defend' ? 15 : 0));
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
    if (def.tags.includes('market') && doctrine.marketNoPricePenalty) benefit += 5;
    if (def.tags.includes('defense')) benefit += 2 * doctrine.fortRepairPer40Ticks;
    score += count * benefit;
  }
  return score;
}

export class ImperialGovernance {
  readonly advancement = new AgeAdvancement();
  readonly trade = new TradeGovernance();

  private setPolicy(frame: AIFrame, posture: Posture, registry: ContentRegistry): void {
    const { view } = frame;
    if ((view.policyCooldownTicks ?? 0) > 0 || !registry.economicPolicies.size || !frame.budget.canIssueOrder()) return;
    if (view.economicPolicyId === undefined && view.policyCooldownTicks === undefined &&
        view.prosperityTier === undefined && view.visibleObjectives === undefined) return;
    const forecast = policyForecast(frame, posture, registry);
    let winner: EconomicPolicyDef | undefined, best = -Infinity;
    for (const policy of registry.economicPolicies.values()) {
      if (policy.id === 'maritime_charter' && !forecast.hasNavalAssets) continue;
      const score = policyScore(frame, policy, forecast);
      if (score > best || (score === best && (policy.id === view.economicPolicyId ||
          (winner?.id !== view.economicPolicyId && policy.id < winner!.id)))) {
        winner = policy;
        best = score;
      }
    }
    if (winner && winner.id !== view.economicPolicyId) {
      frame.budget.issue({ type: 'set_economic_policy', playerId: view.playerId, policyId: winner.id });
    }
  }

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
    const roster = doctrineRoster(frame, posture);
    let best: ImperialDoctrineDef | undefined, bestValue = -Infinity;
    for (const doctrine of affordable) {
      const value = doctrineValue(frame, doctrine, roster);
      const preferred = frame.profile?.preferredDoctrineId === doctrine.id && posture !== 'defend';
      const score = preferred ? value + Math.trunc(Math.max(0, value) / 3) : value;
      if (score > bestValue || (score === bestValue && best && (doctrine.prestigeCost < best.prestigeCost ||
          (doctrine.prestigeCost === best.prestigeCost && doctrine.id < best.id)))) {
        best = doctrine;
        bestValue = score;
      }
    }
    if (best) frame.budget.issue({ type: 'adopt_doctrine', playerId: view.playerId, doctrineId: best.id });
    return true;
  }
}
