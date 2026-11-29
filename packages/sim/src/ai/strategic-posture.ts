import { AGE_ORDER, SIM_TPS, type AgeDef, type CivilizationDef, type ResourceBundle, type RoyalEdictDef, type VisibleEntityView } from '@empire/contracts';
import { resourceInterests, resourceKeys, type AIFrame } from './ai-context.js';
import { spatialFor } from './ai-spatial.js';
import type { ScoutMemory } from './scout-memory.js';

export type Posture = 'pressure' | 'boom' | 'defend' | 'raid' | 'siege' | 'sacred';
type Opening = CivilizationDef['aiPreferredStrategy'] | 'balanced';

/** A passing scout inside town vision shouldn't mobilize the entire economy.
 * Workers under fire and groups that can contest the town warrant a response. */
export function homeIncursion(frame: AIFrame): VisibleEntityView | undefined {
  const { home } = frame;
  if (!home) return;
  const spatial = spatialFor(frame);
  const raiders = spatial.near('enemies', home, 9000).filter(e => {
    const def = frame.enemyDefs.get(e.defId);
    return def?.kind === 'unit' && def.combat && !def.gatherer &&
      (home.x - e.x) ** 2 + (home.y - e.y) ** 2 < 9000 ** 2;
  });
  if (raiders.length >= 2) return raiders[0];
  const lone = raiders[0];
  if (lone && (lone.action === 'attacking' || spatial.any('workers', lone, 4000, w => w.hp < w.maxHp &&
      (w.x - lone.x) ** 2 + (w.y - lone.y) ** 2 < 4000 ** 2))) return lone;
}

/** One campaign per seat. A new home incursion interrupts immediately. Else a small
 * preference for the current campaign keeps a single disappearing contact from flipping it. */
export class PostureDirector {
  private current?: Posture;
  private previousForce = 0;
  private rebuildingUntil = -1;

  evaluate(frame: AIFrame, memory: ScoutMemory, opening: Opening, homeThreat?: VisibleEntityView): Posture {
    const { view, home, army, workers } = frame;
    const age = AGE_ORDER.indexOf(view.age);
    const boomOpening = opening === 'boom_eco' ||
      (opening === 'balanced' && workers.length * 4 < frame.rules.targetWorkers * 3);
    if (homeThreat) return this.current = 'defend';
    if (!frame.rules.microDepth) return boomOpening ? 'boom' : 'pressure';
    if (this.previousForce >= 4 && army.length * 3 <= this.previousForce * 2) this.rebuildingUntil = view.tick + 240;
    this.previousForce = army.length;
    const military = (id: string) => {
      const d = frame.enemyDefs.get(id);
      return d?.kind === 'unit' && !!d.combat && !d.gatherer;
    };
    const contacts = memory.campaignContacts.filter(e => !e.vacated && (view.tick - e.lastSeenTick < 600 ||
      frame.enemyDefs.get(e.defId)?.kind === 'building'));
    const hostileArmy = contacts.filter(e => military(e.defId));
    const enemyAge = contacts.reduce((rank, e) => {
      const d = frame.enemyDefs.get(e.defId);
      return d ? Math.max(rank, AGE_ORDER.indexOf(d.age)) : rank;
    }, 0);
    const fort = contacts.some(e => {
      const d = frame.enemyDefs.get(e.defId);
      return d?.kind === 'building' && (d.tags.includes('wall') || !!d.combat || d.tags.includes('wonder'));
    });
    const exposedWorkers = contacts.filter(e => (frame.enemyDefs.get(e.defId)?.gatherer ||
      frame.enemyDefs.get(e.defId)?.tags.includes('trade')) &&
      memory.safeLeg(e, e));
    const mounted = army.filter(e => frame.defs.get(e.defId)?.tags.includes('cavalry')).length;
    const objective = age >= AGE_ORDER.indexOf('castle') && [...resourceInterests(frame, 'sacred'), ...(view.visibleObjectives ?? [])].some(e => {
      const d = frame.enemyDefs.get(e.defId);
      return (d?.tags.includes('relic') || d?.tags.includes('sacred_site')) && (!home || frame.safeLeg(home, e));
    });
    const scores: Record<Posture, number> = {
      pressure: (boomOpening ? 28 : 44) + Math.min(14, army.length) + (hostileArmy.length && army.length > hostileArmy.length ? 18 : 0),
      boom: (boomOpening ? 53 : 30) + (enemyAge > age && !hostileArmy.length ? 22 : 0) +
        (view.tick < this.rebuildingUntil ? 25 : 0) + (workers.length < 5 && view.exploredRatio >= 0.4 ? 17 : 0),
      defend: hostileArmy.length >= 3 && hostileArmy.length > army.length ? 59 + Math.min(24, hostileArmy.length - army.length) : 0,
      raid: exposedWorkers.length && mounted >= 2 ? 72 + Math.min(12, mounted + exposedWorkers.length) : 0,
      siege: fort && age >= 2 ? 82 + Math.min(8, army.length) : 0,
      sacred: objective && age >= 2 ? 78 + (army.length < frame.rules.attackSize ? 9 : 0) : 0,
    };
    const profile = frame.profile;
    if (profile) {
      if (hostileArmy.length >= 3 && hostileArmy.length * 2 > army.length * 3) return this.current = 'defend';
      scores.pressure += Math.trunc((profile.aggression - 50) / 4);
      scores.boom += Math.trunc((profile.boomBias - 50) / 4);
      if (scores.raid) scores.raid += Math.trunc((profile.raidHarassWeight - 40) / 3);
      if (scores.sacred && profile.preferredUnitTags.includes('monk')) scores.sacred += 17;
      if (scores.siege && army.some(u => frame.defs.get(u.defId)?.tags.includes('siege'))) scores.siege += 12;
    }
    let best: Posture = 'pressure', bestScore = -1;
    for (const stance of Object.keys(scores) as Posture[]) {
      const score = scores[stance] + (stance === this.current && scores[stance] > 0 ? 6 : 0);
      if (score > bestScore) { best = stance; bestScore = score; }
    }
    return this.current = best;
  }
}

export function chooseBranch(frame: AIFrame, posture: Posture, next: AgeDef | undefined, demand: ResourceBundle): string | undefined {
  if (!next) return;
  // Bank an observed local advantage between fights. A blank map or a lone scout
  // says too little about the opposing army to abandon the opening's military branch.
  const enemyForce = frame.view.visibleEnemies.filter(e => {
    const def = frame.enemyDefs.get(e.defId);
    return def?.kind === 'unit' && def.combat && !def.gatherer;
  });
  const secureLead = frame.rules.microDepth > 0 && posture === 'pressure' && enemyForce.length >= 2 &&
    frame.army.length >= 2 * enemyForce.length + frame.rules.attackSize &&
    !frame.army.some(u => u.action === 'attacking') && !enemyForce.some(u => u.action === 'attacking');
  const preference = frame.rules.microDepth >= 2 && next.id !== 'dark' && frame.profile?.ageUpFocus[next.id];
  const fighting = posture === 'defend' || posture === 'siege' || posture === 'raid' ||
    (posture === 'pressure' && frame.army.some(u => u.action === 'attacking'));
  const growing = posture === 'boom' || posture === 'sacred';
  const baselineEconomic = frame.rules.microDepth === 1
    ? frame.workers.length < 18 && (growing || frame.workers.length < 12)
    : growing;
  const economic = !fighting && (secureLead || (preference ? preference === 'economy' : baselineEconomic));
  let choice: string | undefined, best = -Infinity;
  for (const branch of next.branches) {
    let score = branch.focus === (economic ? 'economy' : 'military') ? 200 : 0;
    for (const grant of branch.grantUnits) {
      const unit = frame.defs.get(frame.disabled.has(grant.defId) ? branch.fallbackUnitDefId ?? '' : grant.defId);
      if (!unit) continue;
      if (economic && unit.gatherer) score += grant.count * 20;
      if (!economic && unit.combat) score += grant.count * 14;
      if (posture === 'siege' && unit.tags.includes('siege')) score += 50;
    }
    for (const key of resourceKeys) {
      score += Math.trunc(Math.min(250, branch.grantResources?.[key] ?? 0) * Math.min(100, demand[key]) / 500);
    }
    if (score > best || (score === best && choice !== undefined && branch.id < choice)) { best = score; choice = branch.id; }
  }
  return choice;
}

export function chooseEdict(frame: AIFrame, posture: Posture, edicts: Iterable<RoyalEdictDef>, age?: AgeDef,
  busyMilitaryYards = 0): RoyalEdictDef | undefined {
  const { view, army, workers } = frame;
  if (view.activeEdictId || (view.edictCooldownTicks ?? 0) > 0) return;
  const fighting = army.filter(u => u.action === 'attacking').length;
  const enemiesAtHome = frame.home ? view.visibleEnemies.filter(e => frame.enemyDefs.get(e.defId)?.combat &&
    !frame.enemyDefs.get(e.defId)?.gatherer && (frame.home!.x - e.x) ** 2 + (frame.home!.y - e.y) ** 2 < 9000 ** 2) : [];
  const emergency = posture === 'defend' && (enemiesAtHome.length >= 2 || enemiesAtHome.some(e =>
    frame.enemyDefs.get(e.defId)?.tags.includes('siege')));
  const fundedYards = frame.own.filter(e => (e.constructionProgress ?? 1) >= 1 &&
    frame.defs.get(e.defId)?.tags.includes('military') && view.population < view.populationCap &&
    frame.defs.get(e.defId)?.production?.trainableIds.some(id => {
      const unit = frame.defs.get(id);
      return unit?.cost && unit.tags.includes('military') && !frame.disabled.has(id) &&
        AGE_ORDER.indexOf(unit.age) <= AGE_ORDER.indexOf(view.age) && frame.budget.canAfford(unit.cost);
    })).length;
  const reinforcementWindow = fighting > 0 || emergency || posture === 'raid' || posture === 'siege' ||
    (posture === 'defend' && enemiesAtHome.length > army.length);
  // Paid queues will benefit immediately. Idle, funded yards matter when contact
  // calls for a second wave; soldiers already fighting do not erase that demand.
  const training = 3 * busyMilitaryYards + (reinforcementWindow ? Math.max(0, fundedYards - busyMilitaryYards) : 0);
  const moving = army.filter(u => u.action === 'moving').length;
  let goldCartSpeed = 0;
  for (const e of frame.own) {
    if (e.action !== 'trading' || (e.tradeCargoResource ?? 'gold') !== 'gold') continue;
    const def = frame.defs.get(e.defId);
    if (def?.tags.includes('trade')) goldCartSpeed += def.locomotion?.speedMilliPerTick ?? 0;
  }
  const heldSites = view.visibleObjectives?.filter(e => e.sacredOwnerId === view.playerId &&
    frame.enemyDefs.get(e.defId)?.tags.includes('sacred_site')).length ?? 0;
  const works = frame.own.filter(e => (e.constructionProgress ?? 1) < 1).length;
  let result: RoyalEdictDef | undefined, best = 0;
  for (const edict of edicts) {
    if (edict.prestigeCost > (view.prestige ?? 0)) continue;
    const effect = edict.effects;
    if (frame.crisis) {
      const levy = edict.spawnUnitsAtTc.reduce((n, batch) =>
        n + (frame.defs.get(batch.defId)?.combat ? batch.count : 0), 0);
      const fightingWeight = Math.max(1, army.length);
      const marching = frame.crisis.mode === 'assault' ? fightingWeight : Math.floor(fightingWeight / 2);
      const utility = fightingWeight * (effect.attackCooldownPct + 10 * effect.armorAdd) +
        marching * effect.unitSpeedPct + training * effect.trainSpeedPct + 90 * levy;
      const score = Math.trunc(100 * utility / Math.max(1, edict.prestigeCost));
      if (score > 0 && (score > best || (score === best && result && edict.id < result.id))) {
        result = edict; best = score;
      }
      continue;
    }
    const combat = emergency ? Math.max(4, fighting) : fighting;
    let utility = combat * (effect.attackCooldownPct + 10 * effect.armorAdd) +
      (emergency ? 75 : 0) * edict.spawnUnitsAtTc.reduce((n, stack) => n + stack.count, 0);
    utility += training * effect.trainSpeedPct + (reinforcementWindow ? moving + busyMilitaryYards : 0) * effect.unitSpeedPct;
    // Trade pays on the return leg: 24 gold per 10 tiles, across two legs
    // of travel. A held site pays two gold every 40 ticks. Scale both to
    // the actual edict window; idle carts and non-gold cargo add nothing.
    const expectedGold = Math.trunc(goldCartSpeed * edict.durationTicks * 24 / 20_000) +
      Math.trunc(heldSites * edict.durationTicks / 20);
    utility += Math.trunc(expectedGold * effect.goldIncomeMultiplierPct / 100);
    utility += works * effect.buildSpeedPct + Math.trunc(workers.length * effect.gatherRatePct / 2);
    for (const k of resourceKeys) {
      const gap = Math.max(0, (age?.advanceCost[k] ?? 0) - view.resources[k]);
      utility += Math.min(gap, edict.grantResources?.[k] ?? 0);
    }
    // Finishing the last few food/gold deposits can advance every age unlock by an
    // entire training cycle, even when the grant exceeds the outstanding amount.
    if (age && edict.grantResources && resourceKeys.some(k => view.resources[k] < age.advanceCost[k]) &&
        resourceKeys.every(k => view.resources[k] + (edict.grantResources?.[k] ?? 0) >= age.advanceCost[k])) {
      utility += Math.trunc(age.advanceTicks / SIM_TPS);
    }
    // Keep prestige in reserve if the effect would mostly run out before there is work.
    if (utility < edict.prestigeCost) continue;
    const score = Math.trunc(100 * utility / edict.prestigeCost);
    if (score > best || (score === best && result && edict.id < result.id)) { best = score; result = edict; }
  }
  return result;
}
