import { AGE_ORDER, type AgeDef, type AgeId, type EntityDef, type PlayerView, type TechDef,
  type VisibleEntityView } from '@empire/contracts';
import { isNavalBuilding, resourceInterests, resourceKeys, type AIFrame } from './ai-context.js';
import { trainCountdownRelief } from './countdown-macro.js';
import { trainedUnits } from './civ-production.js';
import type { ImperialGovernance } from './imperial-governance.js';
import { byResearchValue, hostTechs, rankedResearch, type ResearchChoice } from './research-planner.js';
import { breaksBuildings } from './siege-support.js';
import type { StrategyPlan } from './strategic-director.js';
import { tradeDestination } from './trade-governance.js';

export function needsMonk(frame: AIFrame): boolean {
  if (frame.profile?.preferredUnitTags.includes('monk') && frame.army.length >= 2) return true;
  return [...resourceInterests(frame, 'sacred'), ...(frame.view.visibleObjectives ?? [])].some(e => {
    const tags = frame.enemyDefs.get(e.defId)?.tags;
    return tags?.includes('relic') || tags?.includes('sacred_site');
  }) || frame.army.length >= frame.rules.attackSize * 2 ||
    frame.army.some(u => u.hp * 100 < u.maxHp * 85);
}

type Job =
  | { kind: 'unit'; until: number; pop: number; unitId: string; previousId: number }
  | { kind: 'age'; until: number; age: AgeId; pop: 0 }
  | { kind: 'tech'; until: number; techId: string; exclusive: boolean; pop: 0 };

/** Tracks only our own paid orders; PlayerView does not expose production queues. */
export class StrategicProduction {
  protected readonly production = new Map<number, Job>();
  protected recruited = 0;
  protected agePurchaseUntil = -1;
  researched: ReadonlySet<string> = new Set();
  private lastSnapshot?: PlayerView;

  constructor(protected readonly governance: ImperialGovernance) {}

  observe(view: PlayerView): void {
    this.governance.advancement.observe(view);
    const report = view.researchedTechIds;
    // A fresh immutable snapshot is authoritative, even when its unchanged list is shared.
    // Legacy callers can advance the clock on the very same snapshot between observations.
    const freshReport = report !== undefined && this.lastSnapshot !== view;
    if (report && ((freshReport && report.length !== this.researched.size) ||
        report.some(id => !this.researched.has(id)))) {
      this.researched = new Set(freshReport ? report : [...this.researched, ...report]);
    }
    this.lastSnapshot = view;
    if (!this.production.size) return;
    const hosts = new Map<number, VisibleEntityView>(), newest = new Map<string, number>();
    for (const e of view.ownEntities) {
      if (this.production.has(e.id)) hosts.set(e.id, e);
      newest.set(e.defId, Math.max(e.id, newest.get(e.defId) ?? 0));
    }
    for (const [id, job] of this.production) {
      const host = hosts.get(id);
      if (!host || (host.constructionProgress ?? 1) < 1) {
        this.production.delete(id);
      } else if (job.kind === 'tech' && this.researched.has(job.techId)) {
        this.production.delete(id);
      } else if (view.tick >= job.until) {
        if (job.kind === 'age' && AGE_ORDER.indexOf(view.age) < AGE_ORDER.indexOf(job.age)) continue;
        if (job.kind === 'unit' && view.population + job.pop > view.populationCap &&
          (newest.get(job.unitId) ?? 0) <= job.previousId) continue;
        // Older callers can advance the clock without supplying a fresh research report.
        if (job.kind === 'tech' && !freshReport && !(job.exclusive && report)) {
          this.researched = new Set([...this.researched, job.techId]);
        }
        this.production.delete(id);
      }
    }
  }

  /** One representative for identical free labs. Their catalogue and price are identical. */
  protected bestResearch(frame: AIFrame, labs: readonly VisibleEntityView[], scores: ReadonlyMap<string, number>,
    pending: Set<string>, reserve?: AgeDef, signatureOnly = false, affordable?: (t: TechDef) => boolean) {
    if (affordable && !frame.budget.canIssueOrder()) return;
    let best: (ResearchChoice & { host: VisibleEntityView }) | undefined;
    const visited = new Set<string>();
    for (const host of labs) {
      if (visited.has(host.defId) || this.production.has(host.id) || !frame.budget.available(host.id)) continue;
      visited.add(host.defId);
      const building = frame.defs.get(host.defId)!;
      const choice = rankedResearch(frame, building, scores, reserve, pending, false, signatureOnly, affordable)[0];
      if (choice && (!best || byResearchValue(choice, best) < 0)) best = { ...choice, host };
    }
    return best;
  }

  private commission(frame: AIFrame, host: VisibleEntityView, tech: TechDef, pending: Set<string>): boolean {
    if (!frame.budget.issue({ type: 'research', playerId: frame.view.playerId, buildingId: host.id, techId: tech.id }, tech.cost)) return false;
    pending.add(tech.id);
    this.production.set(host.id, { kind: 'tech', until: frame.view.tick + tech.researchTicks,
      techId: tech.id, exclusive: !!tech.exclusiveGroup, pop: 0 });
    return true;
  }

  private hasResearchSlot(frame: AIFrame, pending: Set<string>, armyCount = frame.army.length): boolean {
    const worker = frame.workers[0];
    const workerFood = worker ? frame.defs.get(worker.defId)?.cost?.food ?? 0 : 0;
    // Keep the existing funded-lab exception: a rich town can work several
    // independent lines. As soon as either reserve falls, the military quota applies.
    return pending.size < Math.max(1, Math.floor(armyCount / 8)) ||
      (frame.budget.funds.wood >= 350 && frame.budget.funds.food >= 4 * workerFood);
  }

  portResearch(frame: AIFrame, plan: StrategyPlan, dock: VisibleEntityView, mayStart: boolean): boolean {
    if (this.production.has(dock.id)) return true;
    if (!mayStart || !frame.rules.microDepth || frame.crisis) return false;
    const pending = this.pendingTechs();
    if (!this.hasResearchSlot(frame, pending)) return false;
    const reserve = !plan.advancing && plan.advance && (frame.view.age === 'feudal' ||
      resourceKeys.every(k => frame.view.resources[k] * 4 >= plan.advance!.advanceCost[k] * 3)) ? plan.advance : undefined;
    const choice = this.bestResearch(frame, [dock], plan.unitScores, pending, reserve, false, t => frame.budget.canAfford(t.cost));
    return !!choice && this.commission(frame, dock, choice.tech, pending);
  }

  protected pendingTechs(): Set<string> {
    return new Set([...this.production.values()].flatMap(job => job.kind === 'tech' ? [job.techId] : []));
  }

  startPaidSignature(frame: AIFrame, plan: StrategyPlan): void {
    const lab = plan.signatureLab;
    if (!lab || plan.civicProject?.capitalWork || plan.threat || plan.raidWarning || frame.crisis || frame.view.visibleEnemies.some(e => {
      const enemy = frame.enemyDefs.get(e.defId);
      return enemy?.kind === 'unit' && enemy.combat && !enemy.gatherer;
    })) return;
    const pending = this.pendingTechs();
    if (!this.hasResearchSlot(frame, pending)) return;
    const choice = this.bestResearch(frame, [lab], plan.unitScores, pending, undefined, true, t => frame.budget.canAfford(t.cost));
    if (choice) this.commission(frame, lab, choice.tech, pending);
  }

  produce(frame: AIFrame, plan: StrategyPlan): void {
    const { view, budget } = frame;
    let reservedPop = 0;
    for (const job of this.production.values()) reservedPop += job.pop;
    const available = frame.own.filter(e => {
      const def = frame.defs.get(e.defId);
      return def?.kind === 'building' && (def.production || hostTechs(frame, def).length) && !isNavalBuilding(def) && !this.production.has(e.id) &&
        (e.constructionProgress ?? 1) >= 1;
    });
    if (frame.crisis && view.victoryCountdown) {
      const queued = [...this.production.values()].flatMap(j => j.kind === 'unit' ? [j.unitId] : []);
      const previousId = frame.own.at(-1)?.id ?? 0;
      for (const { host, unit } of trainCountdownRelief(frame, plan, available, reservedPop, queued)) {
        this.production.set(host.id, { kind: 'unit', until: view.tick + unit.trainTicks, unitId: unit.id, pop: unit.populationCost, previousId });
      }
      return;
    }
    const pendingTechs = this.pendingTechs();
    const exposed = frame.army.filter(u => plan.vulnerableUnits.has(u.defId)).length;
    // A scout can see a formed enemy line before it reaches the home alarm radius.
    // Give an outnumbered army a counter screen before its yard starts optional research.
    const outnumbered = (view.age === 'castle' || view.age === 'imperial') && plan.counterUnits.size > 0 &&
      view.visibleEnemies.filter(e => {
        const d = frame.enemyDefs.get(e.defId);
        return d?.kind === 'unit' && !d.tags.includes('ship') && (d.tags.includes('military') || d.tags.includes('monk'));
      }).length >= Math.max(3, frame.army.length + 2);
    const counterGoal = frame.profile && (plan.threat || outnumbered || (exposed > 0 && 3 * exposed >= frame.army.length))
      ? Math.max(2, Math.ceil(frame.army.length / 2)) : 0;
    const fieldedCounters = counterGoal ? frame.army.filter(u => plan.counterUnits.has(u.defId)).length : 0;
    const responding = plan.counterUnits.size > 0 && fieldedCounters < counterGoal;
    // Trades settle in the engine after this decision. Give the purchased grain
    // time to reach the next age command instead of immediately spending it on tech.
    if (plan.advance && !plan.advancing && plan.ageReady && !plan.threat && frame.workers.length >= plan.ageWorkers &&
        view.resources.food < plan.advance.advanceCost.food &&
        view.resources.gold >= plan.advance.advanceCost.gold + 500 &&
        budget.commands.some(c => c.type === 'market_trade' && c.action === 'buy' && c.resource === 'food')) {
      this.agePurchaseUntil = view.tick + 120;
    }
    const payingAdvance = plan.advance && !plan.advancing && !plan.threat && plan.ageReady && view.tick < this.agePurchaseUntil &&
      view.resources.gold >= plan.advance.advanceCost.gold;
    const wantsSignature = frame.rules.microDepth >= 2 && !payingAdvance && !plan.threat && !responding &&
      [...frame.uniqueTechs].some(id => !pendingTechs.has(id) && !frame.researched.has(id));
    if (wantsSignature && this.hasResearchSlot(frame, pendingTechs)) {
      const choice = this.bestResearch(frame, available, plan.unitScores, pendingTechs, undefined, true, t => budget.canAfford(t.cost));
      if (choice) this.commission(frame, choice.host, choice.tech, pendingTechs);
    }
    // Spend the age reserve first. During the advance other producers can still train.
    const center = available.find(e => frame.defs.get(e.defId)?.production?.canAdvanceAge) ??
      frame.own.find(e => (e.constructionProgress ?? 1) >= 1 && frame.defs.get(e.defId)?.production?.canAdvanceAge);
    const thinScreen = view.age === 'feudal' && plan.raidWarning && frame.army.length < Math.min(7, Math.floor(frame.workers.length / 3));
    const emergencyRoster = thinScreen ? available.flatMap(h => trainedUnits(frame.defs.get(h.defId)!, frame))
      .filter(u => u.combat && !u.gatherer && !u.tags.includes('ship') && u.cost) : [];
    const leavesDefenders = !plan.advance || !emergencyRoster.length || emergencyRoster.some(u =>
      resourceKeys.every(k => budget.funds[k] >= plan.advance!.advanceCost[k] + 2 * u.cost![k]));
    if (center && leavesDefenders && !frame.campaign?.postponeAge && plan.advance && plan.ageReady && frame.workers.length >= plan.ageWorkers &&
      ![...this.production.values()].some(job => job.kind === 'age') && !this.governance.advancement.pending(frame, plan.advance) &&
      this.governance.advancement.start(frame, plan.advance, plan.branchId, center, !this.production.has(center.id)) === 'queue') {
      this.production.set(center.id, { kind: 'age', until: view.tick + plan.advance.advanceTicks, age: plan.advance.id, pop: 0 });
    }
    const workerFood = frame.workers.length ? frame.defs.get(frame.workers[0]!.defId)?.cost?.food ?? 0 : 0;
    const jobs = [...this.production.values()];
    let workerCount = frame.workers.length + jobs.filter(j => j.kind === 'unit' && frame.defs.get(j.unitId)?.gatherer).length;
    let armyCount = frame.army.length + jobs.filter(j => j.kind === 'unit' && plan.unitScores.has(j.unitId)).length;
    const advancing = jobs.some(j => j.kind === 'age') || this.governance.advancement.pending(frame, plan.advance);
    if (payingAdvance && !advancing) return;
    const fieldAndQueue = [...frame.army.map(e => e.defId), ...jobs.flatMap(j => j.kind === 'unit' ? [j.unitId] : [])];
    const fielded = [...frame.own.map(e => e.defId), ...jobs.flatMap(j => j.kind === 'unit' ? [j.unitId] : [])];
    const supportCount = (tag: string) => fielded.filter(id => frame.defs.get(id)?.tags.includes(tag)).length;
    let monks = supportCount('monk'), carts = supportCount('trade'), medics = supportCount('healer');
    const wounded = frame.army.filter(u => u.hp * 4 < u.maxHp * 3).length;
    // Keep a dressing station with each company; small groups only need one after taking casualties.
    const medicGoal = frame.rules.microDepth && frame.army.length >= 3
      ? Math.min(3, Math.max(Number(wounded >= 2), Math.floor((frame.army.length + 4) / 10))) : 0;
    const monkGoal = frame.profile?.preferredUnitTags.includes('monk') ? 2 : 1;
    const cartGoal = !plan.threat && (frame.profile?.tradeBias ?? 0) >= 70 ? 3 : 1;
    // Training progresses while a house is being built. Reserve that supply once
    // across all queues, provided its remaining work fits inside the unit's training time.
    const housing = frame.own.flatMap(e => {
      const progress = e.constructionProgress ?? 1;
      const def = frame.defs.get(e.defId);
      return def && progress < 1 && def.populationProvided > 0
        ? [{ slots: def.populationProvided, ticks: Math.ceil((1000 - Math.trunc(progress * 1000)) * def.buildTicks / 1000) }] : [];
    });
    const hasSupply = (unit: EntityDef) => view.population + reservedPop + unit.populationCost <=
      view.populationCap + housing.reduce((slots, site) => slots + (site.ticks <= unit.trainTicks ? site.slots : 0), 0);
    let siegeCount = fieldAndQueue.filter(id => breaksBuildings(frame.defs.get(id))).length;
    const represented = new Set(fieldAndQueue);
    // When the castle opens between observations, give its first specialist a slot
    // before common queues consume all remaining actions, food or population.
    let counterCount = fieldAndQueue.filter(id => plan.counterUnits.has(id)).length;
    const needsCounter = (u: EntityDef) => counterCount < counterGoal && plan.counterUnits.has(u.id);
    let counterInProduction = jobs.some(job => job.kind === 'unit' && plan.counterUnits.has(job.unitId));
    if (counterCount < counterGoal && plan.counterUnits.size) {
      const hosts = new Set(available.filter(host =>
        trainedUnits(frame.defs.get(host.defId)!, frame).some(u => needsCounter(u) && u.cost && budget.canAfford(u.cost))).map(host => host.id));
      available.sort((a, b) => Number(hosts.has(b.id)) - Number(hosts.has(a.id)) || a.id - b.id);
    } else if (frame.rules.microDepth >= 2 && frame.uniqueUnit && !represented.has(frame.uniqueUnit)) {
      const eliteHosts = new Set(available.filter(host =>
        trainedUnits(frame.defs.get(host.defId)!, frame).some(u => u.id === frame.uniqueUnit)).map(host => host.id));
      available.sort((a, b) => Number(eliteHosts.has(b.id)) - Number(eliteHosts.has(a.id)) || a.id - b.id);
    }
    const previousId = frame.own.at(-1)?.id ?? 0;
    const invaders = frame.home ? view.visibleEnemies.filter(e => {
      const enemy = frame.enemyDefs.get(e.defId);
      return enemy?.kind === 'unit' && enemy.combat && !enemy.gatherer &&
        (e.x - frame.home!.x) ** 2 + (e.y - frame.home!.y) ** 2 <= 8000 ** 2;
    }).length : 0;
    // Casualties are not a defensive screen. Size the force to actual workers and sightings
    // before banking food for Castle, and resume reinforcement when the screen is lost.
    const forming = view.age === 'feudal' && frame.rules.microDepth >= 2 && !advancing;
    const contested = !!plan.raidWarning || invaders >= Math.max(2, armyCount) || (invaders >= 3 && !!plan.threat);
    const firstWave = Math.min(plan.armyGoal, forming && !contested ? Math.max(4, frame.rules.attackSize) :
      Math.max(8, Math.ceil(workerCount / 3), invaders + 2));
    const underArms = frame.rules.microDepth >= 2 && view.age !== 'dark' && workerCount >= 14 && armyCount < firstWave;
    const recruit = underArms && available.flatMap(h => trainedUnits(frame.defs.get(h.defId)!, frame))
      .filter(u => u.cost && !u.gatherer && plan.unitScores.has(u.id) && !u.tags.includes('siege') && hasSupply(u) &&
        (['wood', 'gold', 'stone'] as const).every(k => budget.funds[k] >= u.cost![k]))
      .sort((a, b) => Number(budget.canAfford(b.cost!)) - Number(budget.canAfford(a.cost!)) ||
        (plan.unitScores.get(b.id) ?? 0) - (plan.unitScores.get(a.id) ?? 0))[0];
    if (recruit) {
      const readyYards = new Set(available.filter(h => trainedUnits(frame.defs.get(h.defId)!, frame)
        .some(u => plan.unitScores.has(u.id) && !u.gatherer)).map(h => h.id));
      available.sort((a, b) => Number(readyYards.has(b.id)) - Number(readyYards.has(a.id)));
    }
    const castleDrive = frame.rules.microDepth && view.age === 'feudal' && !advancing && plan.ageReady &&
      workerCount >= plan.ageWorkers && invaders <= Math.max(2, frame.army.length);
    // Keep the center free while the final prerequisite building is going up as well.
    const savingForAge = plan.advance && !advancing && workerCount >= plan.ageWorkers &&
      resourceKeys.every(k => view.resources[k] * 4 >= plan.advance!.advanceCost[k] * 3);
    // A raid can keep two queues replacing the same casualties. Once a
    // staffed town is closing its last Castle bills, finish that deposit
    // before paying for replacements. Resume immediately after the advance
    // is purchased, or if the foragers are driven off the food line.
    const closeCastle = view.age === 'feudal' && !contested && frame.rules.microDepth >= 2 && savingForAge && plan.ageReady &&
      frame.workers.filter(w => frame.harvestJob?.(w.id) === 'food' &&
        (w.action === 'gathering' || w.action === 'returning')).length >= 2;
    const needsMedic = (u: EntityDef) => u.tags.includes('healer') && medics < medicGoal;
    const needSpecialist = (u: EntityDef) =>
      (frame.uniqueUnits.has(u.id) && !represented.has(u.id) && !plan.vulnerableUnits.has(u.id)) ||
      (breaksBuildings(u) && siegeCount < plan.siegeGoal) || needsCounter(u) || needsMedic(u);
    const reserve = !advancing && (savingForAge || view.age === 'feudal' || view.age === 'dark') ? plan.advance : undefined;
    const consumesSiegeReserve = (unit: EntityDef) => plan.siegeReserve && unit.cost && !unit.tags.includes('siege') &&
      !unit.gatherer && resourceKeys.some(k => unit.cost![k] && budget.funds[k] < unit.cost![k] + plan.siegeReserve![k]);
    // Sorting elite hosts first is ineffective if optional labs take the last
    // command first. Hold just the first paid specialist, never a full queue.
    const firstElite = frame.rules.microDepth >= 2 && !responding && !plan.threat && frame.uniqueUnit &&
      !represented.has(frame.uniqueUnit) && !plan.vulnerableUnits.has(frame.uniqueUnit) &&
      plan.unitScores.has(frame.uniqueUnit) && available.some(host => budget.available(host.id) &&
        trainedUnits(frame.defs.get(host.defId)!, frame).some(u => u.id === frame.uniqueUnit &&
          u.cost && hasSupply(u) && budget.canAfford(u.cost) && !consumesSiegeReserve(u)));
    const labs = frame.rules.microDepth && !firstElite ? available.filter(host => {
      const d = frame.defs.get(host.defId)!;
      if (!hostTechs(frame, d).length) return false;
      if (view.age === 'dark' && (!d.production?.canAdvanceAge || workerCount < plan.workerGoal || advancing)) return false;
      if (d.production?.canAdvanceAge && ((savingForAge && view.age !== 'dark') ||
          (workerCount < Math.min(16, plan.workerGoal) && budget.funds.food >= workerFood))) return false;
      const roster = trainedUnits(d, frame);
      // A paid age transition releases the food reserve for the next field army.
      const firstScreen = view.visibleEnemies.length && armyCount < frame.rules.attackSize;
      return !((underArms || firstScreen || (advancing && armyCount < plan.armyGoal)) && roster.some(u => plan.unitScores.has(u.id))) &&
        !roster.some(u => u.cost && needSpecialist(u) && hasSupply(u) && budget.canAfford(u.cost));
    }) : [];
    let tcResearching = frame.own.some(e =>
      frame.defs.get(e.defId)?.production?.canAdvanceAge && this.production.get(e.id)?.kind === 'tech');
    const maxTechStarts = Math.max(1, Math.min(3, Math.floor(frame.rules.burst / 3)));
    let techStarts = 0;
    while (labs.length && techStarts < maxTechStarts) {
      if (!this.hasResearchSlot(frame, pendingTechs, armyCount) || (underArms && (pendingTechs.size >= 1 ||
          (plan.screenYard?.cost && budget.funds.wood < plan.screenYard.cost.wood)))) break;
      const eligibleLabs = workerCount < plan.workerGoal && tcResearching
        ? labs.filter(h => !frame.defs.get(h.defId)?.production?.canAdvanceAge)
        : labs;
      if (!eligibleLabs.length) break;
      const choice = this.bestResearch(frame, eligibleLabs, plan.unitScores, pendingTechs, reserve, false, t =>
        budget.canAfford(t.cost) && (!recruit || !recruit.cost || resourceKeys.every(k => budget.funds[k] - t.cost[k] >= recruit.cost![k])) &&
        (workerCount >= plan.workerGoal || !t.cost.food || budget.funds.food - t.cost.food >= workerFood));
      if (!choice || !this.commission(frame, choice.host, choice.tech, pendingTechs)) break;
      techStarts++;
      if (frame.defs.get(choice.host.defId)?.production?.canAdvanceAge) tcResearching = true;
    }
    for (const producer of available) {
      if (!budget.available(producer.id)) continue;
      const building = frame.defs.get(producer.defId)!;
      if (frame.disabled.has(building.id)) continue;
      const roster = trainedUnits(building, frame);
      const supportDuty = (u: EntityDef) =>
        (u.tags.includes('monk') && frame.rules.microDepth > 0 && monks < monkGoal && needsMonk(frame)) ||
        needsMedic(u) ||
        (u.tags.includes('trade') && frame.rules.microDepth > 0 && carts < cartGoal && !!tradeDestination(frame, producer));
      const choices = roster.filter(u => u.gatherer ? workerCount < plan.workerGoal :
        supportDuty(u) || (plan.unitScores.has(u.id) && (armyCount < plan.armyGoal || needSpecialist(u))));
      const breacherDue = frame.rules.microDepth >= 2 && !!plan.fort && !siegeCount;
      choices.sort((a, b) => (breacherDue ? Number(breaksBuildings(b)) - Number(breaksBuildings(a)) : 0) ||
        Number(needsCounter(b)) - Number(needsCounter(a)) ||
        Number(needSpecialist(b)) - Number(needSpecialist(a)) ||
        Number(b.id === frame.uniqueUnit && !represented.has(b.id)) - Number(a.id === frame.uniqueUnit && !represented.has(a.id)) ||
        Number(supportDuty(b)) - Number(supportDuty(a)) ||
        (plan.unitScores.get(b.id) ?? 0) - (plan.unitScores.get(a.id) ?? 0));
      for (const unit of choices) {
        if (!hasSupply(unit)) continue;
        if (unit.gatherer && recruit && armyCount < firstWave && (recruit.cost?.food ?? 0) > 0 &&
            budget.funds.food < workerFood + recruit.cost!.food && workerCount >= 16) continue;
        if (breacherDue && plan.siegeReserve && unit.tags.includes('siege') && !breaksBuildings(unit)) continue;
        if (plan.expansionFund && unit.cost?.wood && !breaksBuildings(unit) && !needsCounter(unit) &&
            !(firstElite && unit.id === frame.uniqueUnit && !represented.has(unit.id)) &&
            budget.funds.wood - unit.cost.wood < plan.expansionFund.wood && armyCount >= firstWave) continue;
        if (closeCastle && unit.cost && plan.advance && resourceKeys.some(k => unit.cost![k] > 0 &&
            plan.advance!.advanceCost[k] > 0 && budget.funds[k] - unit.cost![k] < plan.advance!.advanceCost[k])) continue;
        if (castleDrive && unit.gatherer && workerCount >= (forming && !contested ? Math.max(14, plan.ageWorkers) : 18) &&
            budget.funds.food < (plan.advance?.advanceCost.food ?? 0) + (unit.cost?.food ?? 0)) continue;
        if (consumesSiegeReserve(unit)) continue;
        if (castleDrive && (unit.cost?.food ?? 0) > 0 && !unit.gatherer &&
            armyCount >= firstWave && !(needsCounter(unit) && counterCount === 0) &&
            budget.funds.food < (plan.advance?.advanceCost.food ?? 0) + unit.cost!.food) continue;
        // Let the response reach the field before spending the next batch of food
        // on the very line it is meant to relieve. An isolated stable can still recruit.
        if (counterInProduction && fieldedCounters < counterGoal &&
            plan.vulnerableUnits.has(unit.id) && !plan.counterUnits.has(unit.id)) continue;
        if (!unit.gatherer && !plan.threat && !needSpecialist(unit)) {
          // Once a Feudal screen is in place, finance Castle before replenishing
          // every lost raider. A raid-sized army still leaves the TC working.
          if (frame.rules.microDepth && view.age === 'feudal' && !advancing && plan.advance && (unit.cost?.food ?? 0) > 0 &&
              armyCount >= firstWave && budget.funds.food < plan.advance.advanceCost.food + (unit.cost?.food ?? 0)) continue;
          // Keep replacing field casualties after the next age is paid for. Before then,
          // repeated tower losses must not consume the same age-up food indefinitely.
          if (plan.advance && armyCount >= firstWave && this.recruited >= plan.armyGoal && !advancing &&
              resourceKeys.some(k => (unit.cost?.[k] ?? 0) > 0 &&
                budget.funds[k] - (unit.cost?.[k] ?? 0) < plan.advance!.advanceCost[k])) continue;
          const investWorkers = frame.rules.microDepth && view.age !== 'dark' ? Math.min(30, plan.workerGoal) :
            Math.min(plan.workerGoal - 1, Math.trunc(frame.rules.targetWorkers / 4));
          const food = unit.cost?.food ?? 0;
          if (!underArms && food > 0 && workerCount < investWorkers && budget.funds.food < food + workerFood) continue;
        }
        if (!budget.issue({ type: 'train', playerId: view.playerId, buildingId: producer.id, unitDefId: unit.id, count: 1 }, unit.cost)) continue;
        this.production.set(producer.id, { kind: 'unit', until: view.tick + unit.trainTicks,
          pop: unit.populationCost, unitId: unit.id, previousId });
        reservedPop += unit.populationCost;
        if (unit.gatherer) workerCount++;
        else if (unit.tags.includes('monk')) monks++;
        else if (unit.tags.includes('healer')) medics++;
        else if (unit.tags.includes('trade')) carts++;
        else {
          armyCount++;
          this.recruited++;
          represented.add(unit.id);
          if (breaksBuildings(unit)) siegeCount++;
          if (plan.counterUnits.has(unit.id)) { counterCount++; counterInProduction = true; }
        }
        break;
      }
    }
  }
}
