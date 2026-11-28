import type { EntityDef, VisibleEntityView } from '@empire/contracts';
import { resourceKeys, type AIFrame } from './ai-context.js';
import type { BasePlanner } from './base-planner.js';
import type { EconomyManager } from './economy-manager.js';
import type { StrategyPlan } from './strategic-director.js';
import { prosperityProject } from './urban-planning.js';
import { civDistrict } from './civ-districts.js';
import { fieldingFirstWave, wonderStoneReserve } from './macro-expansion.js';

/** Keep enough wood for the next house when the queues could fill the remaining supply.
 * A foundation already paid for contributes its future capacity. */
function housingReserve(frame: AIFrame): EntityDef | undefined {
  if (!frame.rules.microDepth) return;
  const house = frame.buildings.find(d => d.tags.includes('house') && d.populationProvided > 0);
  if (!house?.cost) return;
  let completeSupply = 0, comingSupply = 0;
  for (const e of frame.own) {
    const supply = frame.defs.get(e.defId)?.populationProvided ?? 0;
    if ((e.constructionProgress ?? 1) >= 1) completeSupply += supply;
    else comingSupply += supply;
  }
  if (completeSupply > frame.view.populationCap) return;
  if (frame.view.populationCap + comingSupply - frame.view.population <= house.populationProvided) return house;
}

/** A market converts an otherwise unusable treasury into food and timber. Plan it before
 * it is affordable, or small timber purchases can postpone it indefinitely. */
export function marketInvestment(frame: AIFrame, plan: StrategyPlan): EntityDef | undefined {
  if (frame.crisis) return;
  const stock = frame.budget.funds;
  if (frame.rules.microDepth < 1 || !frame.workers.length || stock.gold < 260 ||
      (plan.advance && plan.ageReady && frame.workers.length >= plan.ageWorkers &&
       frame.budget.canAfford(plan.advance.advanceCost))) return;
  if (frame.own.some(e => frame.defs.get(e.defId)?.tags.includes('market'))) return;
  const transitioning = frame.view.age === 'dark' && frame.own.some(e => (e.constructionProgress ?? 1) < 1 &&
    frame.defs.get(e.defId)?.tags.includes('age_landmark'));
  const roster = transitioning ? [...frame.defs.values()] : frame.buildings;
  const market = roster.find(d => d.tags.includes('market') && d.cost && !frame.disabled.has(d.id) && !d.tags.includes('unique_building'));
  if (market?.cost && ((frame.view.age !== 'dark' && stock.gold >= 550) ||
      stock.food < (plan.advance?.advanceCost.food ?? 300) || stock.wood < 2 * market.cost.wood)) return market;
}

export function developSettlement(frame: AIFrame, plan: StrategyPlan, economy: EconomyManager, base: BasePlanner,
  market?: EntityDef): void {
  const house = economy.housing(frame);
  if (frame.crisis) {
    if (house && frame.view.population >= frame.view.populationCap - 1 && base.build(frame, house)) return;
    if (plan.militaryBuilding) base.build(frame, plan.militaryBuilding);
    return;
  }
  // When land production is missing, continuously shaving off timber for another
  // mill or logging camp can leave a large settlement unarmed. Buy its yard first.
  const screen = plan.screenYard;
  const field = economy.foodSecurity(frame);
  if (field && (!house || frame.view.population + 1 < frame.view.populationCap) &&
      (!screen || frame.own.some(e => frame.defs.get(e.defId)?.tags.includes('military') &&
        frame.defs.get(e.defId)?.production?.trainableIds.length)) &&
      base.build(frame, field.def, field.anchor)) return;
  if (screen?.cost && (!house || frame.view.population + 2 < frame.view.populationCap)) {
    if (base.build(frame, screen)) return;
    if (frame.budget.funds.wood < screen.cost.wood &&
        frame.workers.some(w => frame.harvestJob?.(w.id) === 'wood')) return;
  }
  const housed = house && base.build(frame, house);
  if (plan.openingIndustry?.length && !plan.threat && frame.workers.length >= 3) {
    const queued = frame.own.filter(e => (e.constructionProgress ?? 1) < 1 &&
      frame.defs.get(e.defId)?.kind === 'building').length;
    const capacity = Math.max(2, Math.min(4, Math.floor(frame.workers.length / 2)));
    const advance = plan.ageReady && !plan.advancing && plan.advance &&
      frame.budget.canAfford(plan.advance.advanceCost) ? plan.advance.advanceCost : undefined;
    const worker = frame.workers[0] && frame.defs.get(frame.workers[0].defId);
    let started = 0;
    const signature = plan.civicProject?.def;
    const projects = signature && signature.id === frame.uniqueBuilding ? [signature, ...plan.openingIndustry] : plan.openingIndustry;
    for (const def of projects) {
      if (queued + started + Number(!!housed) >= capacity) break;
      if (def.cost && resourceKeys.every(k => frame.budget.funds[k] >=
          def.cost![k] + (advance?.[k] ?? 0) + (worker?.cost?.[k] ?? 0)) && base.build(frame, def)) started++;
    }
    if (started) return;
  }
  if (housed) return;
  const reserve = housingReserve(frame), houseCost = reserve?.cost;
  const localTimber = market && frame.view.visibleResources.some(e => frame.defs.get(e.defId)?.resourceNode?.resourceType === 'wood');
  const marketReserve = localTimber ? market.cost?.wood ?? 0 : 0;
  const yard = plan.militaryBuilding;
  const civic = plan.civicProject;
  const urgentYard = frame.profile && yard &&
    ((plan.siegeGoal && yard.tags.includes('siege_production')) ||
     ((plan.threat || plan.vulnerableUnits.size) && yard.production?.trainableIds.some(id => plan.counterUnits.has(id)))) ?
    yard : undefined;
  const investment = (def?: EntityDef, anchor?: VisibleEntityView, innerCity = false) => {
    const cost = def?.cost;
    if (!def || !cost) return false;
    // A mining or training signature can also appear in the generic camp, yard
    // and prosperity lists. Its first foundation uses the district's siting and budget.
    const additional = def.id !== frame.uniqueBuilding && frame.uniqueBuildings.has(def.id);
    if (additional && def !== civic?.def) return false;
    const timberCamp = !additional && def.dropOffResources?.includes('wood');
    if (reserve && houseCost && def !== market && def !== urgentYard && def.populationProvided < reserve.populationProvided && !plan.threat &&
        resourceKeys.some(k => frame.budget.funds[k] < cost[k] + houseCost[k])) return false;
    if (marketReserve && def !== market && !timberCamp &&
        cost.wood > 0 && frame.budget.funds.wood < cost.wood + marketReserve) return false;
    const center = def.production?.canAdvanceAge;
    if (plan.expansionFund && !center && !timberCamp && def !== urgentYard && !def.resourceNode?.isFarm &&
        !def.dropOffResources?.includes('stone') && (['wood', 'stone'] as const).some(k =>
          cost[k] > 0 && frame.budget.funds[k] - cost[k] < plan.expansionFund![k])) return false;
    if (plan.siegeReserve && def !== urgentYard && !timberCamp && !center &&
        resourceKeys.some(k => cost[k] && frame.budget.funds[k] < cost[k] + plan.siegeReserve![k])) return false;
    return base.build(frame, def, additional ? civic?.anchor : anchor, innerCity);
  };

  // A surplus market can wait one foundation in a balanced, stone-rich imperial
  // town. Give an already payable fort or revenue district its construction crew.
  if (market && civic?.capitalWork && frame.view.age === 'imperial' &&
      frame.budget.funds.gold < frame.budget.funds.food + frame.budget.funds.wood &&
      investment(civic.def, civic.anchor)) return;
  if (investment(market)) return;
  if (urgentYard && investment(urgentYard)) return;
  if (frame.rules.microDepth && !plan.advance && !plan.threat && !frame.view.victoryCountdown &&
      frame.workers.length >= 4 && !frame.own.some(e => frame.defs.get(e.defId)?.tags.includes('wonder'))) {
    const wonder = frame.buildings.find(def => def.tags.includes('wonder'));
    const replacement = frame.defs.get(frame.workers[0]!.defId)?.cost;
    const stoneReserve = wonderStoneReserve(frame);
    if (wonder?.cost && resourceKeys.every(k =>
        frame.budget.funds[k] >= wonder.cost![k] + (replacement?.[k] ?? 0) + (k === 'stone' ? stoneReserve : 0)) &&
        investment(wonder)) return;
  }
  const infrastructure = economy.infrastructure(frame, plan.demand);
  const project = infrastructure?.def;
  // A threatened hunt can disappear overnight. When too few villagers have a
  // food job, spend the next field's timber before an optional district or yard.
  if (project?.resourceNode?.isFarm && plan.advance && plan.ageReady && !plan.threat &&
      frame.view.age === 'feudal' && frame.workers.length >= plan.ageWorkers &&
      frame.budget.funds.food < plan.advance.advanceCost.food &&
      frame.workers.filter(w => economy.harvestJob(w.id) === 'food').length * 3 < frame.workers.length &&
      base.build(frame, project, infrastructure?.anchor)) return;
  const productiveWoodCamp = project?.tags.includes('drop_off') && project.dropOffResources?.includes('wood');
  // Timber finances the entire town. A working forest needs its camp even if
  // another drop-off was already built for berries or ore.
  const firstMineCamp = frame.rules.microDepth >= 2 && project?.tags.includes('drop_off') && project.dropOffResources?.includes('gold') &&
    !frame.own.some(e => frame.defs.get(e.defId)?.tags.includes('drop_off') && frame.defs.get(e.defId)?.dropOffResources?.includes('gold'));
  if ((productiveWoodCamp || firstMineCamp) && investment(project, infrastructure?.anchor)) return;
  const district = civDistrict(frame, plan);
  // Put the first field or domestic trade endpoint to work before buying another TC.
  // Further fields compete with expansion and defense normally.
  if (district?.activatesHub && investment(district.def, district.anchor)) return;
  if (civic && civic.def.id !== frame.uniqueBuilding && frame.uniqueBuildings.has(civic.def.id) &&
      investment(civic.def, civic.anchor)) return;
  if (plan.posture !== 'defend' && investment(economy.expansion(frame, plan.advance?.advanceCost))) return;
  const castle = plan.frontierDefense?.tags.includes('castle') ? plan.frontierDefense : undefined;
  if (investment(castle, plan.threat ?? plan.fort)) return;
  if (civic?.capitalWork && investment(civic.def, civic.anchor)) return;
  if (district && !district.activatesHub && investment(district.def, district.anchor)) return;
  if (civic && (civic.def.id === frame.uniqueBuilding || plan.posture === 'sacred') && investment(civic.def, civic.anchor)) return;
  if (fieldingFirstWave(frame) && frame.workers.length >= 12 && yard?.production?.trainableIds.length &&
      investment(yard)) return;

  const worker = frame.workers[0] && frame.defs.get(frame.workers[0].defId);
  const emergencyFood = project?.resourceNode?.isFarm && frame.budget.funds.food < 2 * (worker?.cost?.food ?? 0);
  // Pick the first productive camp while a small, unthreatened settlement is coming online.
  // Once built, later camps compete with the military producer for wood on normal terms.
  const openingCamp = project?.dropOffResources?.length && frame.workers.length <= plan.ageWorkers &&
    !frame.own.some(e => frame.defs.get(e.defId)?.tags.includes('drop_off'));
  if (frame.rules.microDepth && !plan.threat && (emergencyFood || openingCamp) &&
      investment(project, infrastructure?.anchor)) return;

  // Either building can satisfy the next age's two-building prerequisite.
  // Pick the missing civic type before doubling a peaceful town's existing yard.
  const duplicateYard = yard && frame.own.some(e => e.defId === yard.id);
  const urban = prosperityProject(frame, plan);
  if (duplicateYard && !plan.ageReady && urban?.def.age === frame.view.age && investment(urban.def, undefined, true)) return;
  if (investment(yard)) return;
  if (!castle && investment(plan.frontierDefense, plan.threat ?? plan.fort)) return;
  if (civic && !civic.capitalWork && !frame.uniqueBuildings.has(civic.def.id) && investment(civic.def, civic.anchor)) return;
  const projectCost = project?.cost;
  const industry = (yard ?? plan.firstProducer)?.cost;
  // A gold shortage at the yard must not freeze a wood-only mill in a timber-rich town.
  const leavesIndustryFunded = (cost: NonNullable<EntityDef['cost']>) =>
    !industry || resourceKeys.every(k => cost[k] === 0 || frame.budget.funds[k] - cost[k] >= industry[k]);
  const canInvestInTown = urban?.def.cost && leavesIndustryFunded(urban.def.cost);
  if (urban?.reachesTier && canInvestInTown && !emergencyFood && investment(urban.def, undefined, true)) return;
  if (projectCost && (emergencyFood || leavesIndustryFunded(projectCost)) &&
      investment(project, infrastructure?.anchor)) return;
  if (urban && canInvestInTown) investment(urban.def, undefined, true);
}
