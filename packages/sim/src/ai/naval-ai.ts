import { AGE_ORDER, PassabilityDomain, type EntityDef, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { AmphibiousAI } from './amphibious-ai.js';
import { isNavalBuilding, resourceInterests, type AIFrame } from './ai-context.js';
import type { BasePlanner } from './base-planner.js';
import { hullRole, isPort, NavalFleet, selectWarship, type HullRole } from './naval-fleet.js';
import type { ScoutMemory } from './scout-memory.js';
import { treatyActive } from './treaty-muster.js';

type Unit = VisibleEntityView;
const sq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const byDistance = (p: Vec2i) => (a: Unit, b: Unit) => sq(a, p) - sq(b, p) || a.id - b.id;
const fishing = (d: EntityDef) => d.tags.includes('ship') && !!d.gatherer;
const transport = (d: EntityDef) => d.tags.includes('transport') || (d.tags.includes('ship') && !!d.garrison?.capacity);
const fighting = (d: EntityDef) => d.tags.includes('ship') && !!d.combat?.weapons.length && !fishing(d) && !transport(d);

/** An inland fishing pond is a food opportunity, not evidence that warships can
 * reach the enemy. Fund land production first when the town already has land food. */
export function landDefenseTimber(f: AIFrame, screenYard?: EntityDef): number {
  if (!f.home || f.rules.microDepth < 2 || treatyActive(f.view)) return 0;
  if (!f.view.visibleResources.some(e => {
    const d = f.defs.get(e.defId);
    return d?.resourceNode?.resourceType === 'food' && !d.tags.includes('fish') &&
      (e.resourceRemaining ?? 0) > 0 && sq(e, f.home!) <= 14_000 ** 2;
  })) return 0;
  const yards = f.buildings.filter(d => !isPort(d) && !d.production?.canAdvanceAge &&
    d.cost && d.production?.trainableIds.some(id => {
      const u = f.defs.get(id);
      return u?.combat && !u.gatherer && !u.tags.includes('ship') && !f.disabled.has(id);
    }));
  if (!yards.length || f.army.length >= Math.max(6, Math.ceil(f.workers.length / 3))) return 0;
  const lines = new Set(yards.map(d => d.id));
  const operating = f.own.filter(e => lines.has(e.defId)).length;
  const goal = f.workers.length >= 10 ? 2 : 1;
  const cost = screenYard?.cost?.wood ?? Math.min(...yards.map(d => d.cost!.wood));
  const house = f.buildings.find(d => d.tags.includes('house'))?.cost?.wood ?? 0;
  return Math.max(0, goal - operating) * cost + 2 * house;
}

type PortResearch = (dock: Unit, mayStart: boolean) => boolean;

interface FishingOrder {
  school: number; tick: number; best: number; progress: number;
  phase: Unit['action']; remaining: number;
}
interface DockOrder { def: EntityDef; due: number; previousId: number }

export class NavalAI {
  private readonly fleet = new NavalFleet();
  private readonly landing = new AmphibiousAI();
  private readonly queues = new Map<number, DockOrder>();
  private lastHulls = new Set<number>();
  private readonly fishingOrders = new Map<number, FishingOrder>();
  private readonly avoided = new Map<number, Map<number, number>>();
  private readonly fled = new Map<number, number>();
  private readonly portEvidence = new Set<number>();
  private probeAfter = 0;
  private probes = 0;
  private portsFound = 0;

  run(f: AIFrame, memory: ScoutMemory, base: BasePlanner, screenYard?: EntityDef, research?: PortResearch): void {
    const docks = f.own.filter(u => isPort(f.defs.get(u.defId)));
    const ships = f.own.filter(u => f.defs.get(u.defId)?.tags.includes('ship') && f.defs.get(u.defId)?.kind === 'unit');
    const fish = resourceInterests(f, 'fish').filter(e => {
      const def = f.defs.get(e.defId);
      return def?.tags.includes('fish') && def.resourceNode?.resourceType === 'food' && (e.resourceRemaining ?? 0) > 0;
    });
    const waters = memory.contacts.filter(e => {
      const d = f.enemyDefs.get(e.defId);
      return !e.vacated && (isPort(d) || d?.footprint.placementRule === 'shore_land' || d?.tags.includes('ship'));
    });
    if (!docks.length && !ships.length && !fish.length && !waters.length) return;
    const maritime = !!(ships.length || waters.length);
    if (maritime && research) for (const host of f.own) {
      const d = f.defs.get(host.defId);
      if (d && isNavalBuilding(d) && !isPort(d) && (host.constructionProgress ?? 1) >= 1) research(host, true);
    }
    const complete = docks.filter(u => (u.constructionProgress ?? 1) >= 1);
    const boats = ships.filter(u => fishing(f.defs.get(u.defId)!));
    const ferries = ships.filter(u => transport(f.defs.get(u.defId)!));
    const navy = ships.filter(u => fighting(f.defs.get(u.defId)!));
    const peace = treatyActive(f.view);
    const enemies = peace ? [] : waters.filter(u => f.view.tick - u.lastSeenTick <= 1000 && fighting(f.enemyDefs.get(u.defId)!));
    const needFerry = !peace && !f.crisis && this.landing.run(f, memory, complete, ferries, navy);
    this.settleQueues(f, complete, ships);
    this.fish(f, complete, boats, fish, enemies);
    const port = f.buildings.find(isPort);
    const enemyHarbor = waters.some(e => f.enemyDefs.get(e.defId)?.kind === 'building');
    const reserve = needFerry || enemies.length || enemyHarbor ? 0 : landDefenseTimber(f, screenYard);
    // Two schools on our own shore, including deep water, can repay a single
    // fishing dock without funding a patrol fleet on a distant inland lake.
    const local = f.home ? fish.filter(node => sq(node, f.home!) <= 12_000 ** 2) : [];
    const homeFishery = local.length >= 2 && local.some(node =>
      !!((f.defs.get(node.defId)?.footprint.passabilityMask ?? 0) & PassabilityDomain.WATER));
    if (!docks.length) {
      if (port && (homeFishery || f.budget.funds.wood >= reserve + (port.cost?.wood ?? 0))) {
        this.tryDock(f, base, port, docks, [...fish, ...ships, ...waters]);
      }
    } else {
      this.produce(f, complete, fish, boats, navy, enemies, enemyHarbor, needFerry, reserve, homeFishery, maritime, research);
      const fort = f.buildings.find(d => d.footprint.placementRule === 'shore_land' && !!d.combat?.weapons.length);
      const leading = complete[0];
      if (leading && fort && !f.own.some(e => e.defId === fort.id) &&
          (enemies.length >= 2 || (boats.length >= 3 && navy.length >= 2 && waters.length))) base.build(f, fort, leading);
      if (!f.crisis && port && docks.length === 1 && boats.length >= 3 && (fish.length >= 2 || enemies.length >= 3) &&
          f.budget.funds.wood >= (port.cost?.wood ?? 0) + 100 + reserve) this.tryDock(f, base, port, docks, [...fish, ...ships, ...waters]);
    }
    if (!peace) this.fleet.run(f, memory, complete, fish, navy);
  }

  private tryDock(f: AIFrame, base: BasePlanner, port: EntityDef, docks: Unit[], observations: Unit[]): void {
    if (!f.home || !f.workers.length) return;
    const deep = (e: Unit) => {
      const d = f.defs.get(e.defId)!;
      return d.tags.includes('ship') || isPort(d) ||
        (d.tags.includes('fish') && (d.footprint.passabilityMask & PassabilityDomain.WATER) !== 0);
    };
    const viable = observations.filter(e => {
      // Shallow river fish miles from the settlement are no evidence of a
      // launchable coast. A nearby school can justify a bounded shore survey.
      const reach = deep(e) ? 15000 : 6500;
      return f.workers.some(w => sq(w, e) <= reach ** 2 && f.safeLeg(w, e));
    }).sort(byDistance(f.home));
    if (!viable.length) return;
    const strong = viable.filter(deep);
    if (docks.length !== this.portsFound || strong.some(e => !this.portEvidence.has(e.id))) {
      this.probes = 0;
      this.probeAfter = 0;
    }
    this.portsFound = docks.length;
    for (const e of strong) this.portEvidence.add(e.id);
    if (f.view.tick < this.probeAfter || (!strong.length && f.budget.funds.wood < (port.cost?.wood ?? 0) + 50)) return;
    const shore = viable.find(e => f.defs.get(e.defId)?.tags.includes('fish') && !deep(e));
    if (!base.build(f, port, shore ?? viable[0])) return;
    this.probes++;
    // When deep water is confirmed, cover one complete cross-shore strip
    // before backing off. At a shallow school beside a working villager test
    // both sides of that bank; a distant inland river receives no probes.
    const exhausted = this.probes >= (strong.length ? 7 : 4);
    this.probeAfter = f.view.tick + (exhausted ? strong.length ? 1200 : 3600 : Math.max(20, f.rules.cadence));
    if (exhausted) this.probes = 0;
  }

  /** PlayerView exposes neither dock queues nor rejection events. Match each
   * newly observed hull to at most one order, including two docks building the same class. */
  private settleQueues(f: AIFrame, docks: Unit[], ships: Unit[]): void {
    const arrivals = new Map(ships.filter(s => !this.lastHulls.has(s.id)).map(s => [s.id, s]));
    this.lastHulls = new Set(ships.map(s => s.id));
    for (const [host, job] of this.queues) {
      const dock = docks.find(d => d.id === host);
      if (!dock) { this.queues.delete(host); continue; }
      const built = [...arrivals.values()].filter(s => s.id > job.previousId && s.defId === job.def.id)
        .sort(byDistance(dock))[0];
      if (built) { arrivals.delete(built.id); this.queues.delete(host); continue; }
      if (f.view.tick > job.due + Math.max(80, job.def.trainTicks) &&
          f.view.population + job.def.populationCost <= f.view.populationCap) this.queues.delete(host);
    }
  }

  private fish(f: AIFrame, docks: Unit[], boats: Unit[], fish: Unit[], enemies: Unit[]): void {
    const live = new Set(boats.map(b => b.id)), tick = f.view.tick;
    for (const id of this.fishingOrders.keys()) if (!live.has(id)) this.fishingOrders.delete(id);
    for (const [id, marks] of this.avoided) {
      for (const [school, until] of marks) if (tick >= until) marks.delete(school);
      if (!live.has(id) || !marks.size) this.avoided.delete(id);
    }
    for (const [id, until] of this.fled) if (!live.has(id) || tick >= until) this.fled.delete(id);
    const loads = new Map<number, number>();
    for (const job of this.fishingOrders.values()) loads.set(job.school, (loads.get(job.school) ?? 0) + 1);
    const groups = new Map<Unit, Unit[]>(), stranded: number[] = [];
    for (const boat of boats) {
      if (!f.budget.available(boat.id)) continue;
      const danger = enemies.some(e => f.view.visibleEnemies.some(v => v.id === e.id) &&
        f.enemyDefs.get(e.defId)!.combat!.weapons.some(w => sq(e, boat) < (w.maxRangeMilli + 1200) ** 2));
      const refuge = danger && [...docks].sort(byDistance(boat))[0];
      if (refuge && sq(boat, refuge) > 2600 ** 2) {
        if (!this.fled.has(boat.id) && f.budget.issue({ type: 'move', playerId: f.view.playerId,
          entityIds: [boat.id], target: { x: refuge.x, y: refuge.y }, formation: 'line' })) {
          this.fishingOrders.delete(boat.id);
          this.fled.set(boat.id, tick + 70);
        }
        continue;
      }
      if (this.fled.has(boat.id)) continue;
      const job = this.fishingOrders.get(boat.id), previous = job && fish.find(n => n.id === job.school);
      if (boat.action === 'returning' && !job) continue;
      if (job && (previous || boat.action === 'returning')) {
        const port = boat.action === 'returning' ? [...docks].sort(byDistance(boat))[0] : undefined;
        const gap = sq(boat, port ?? previous ?? boat);
        const remaining = previous?.resourceRemaining ?? 0;
        const harvesting = boat.action === 'gathering' && gap <= 2200 ** 2 && remaining < job.remaining;
        if (job.phase !== boat.action || gap + 450 ** 2 < job.best || harvesting) {
          job.progress = tick; job.best = gap; job.phase = boat.action;
        }
        job.remaining = remaining;
        // A boat can report "gathering" while stuck across a peninsula. Continued
        // work needs an actual approach, local depletion, or a return trip.
        if ((boat.action !== 'idle' && tick - job.progress < 240) || tick - job.tick < 50) continue;
        const avoided = this.avoided.get(boat.id) ?? new Map<number, number>();
        avoided.set(job.school, tick + 480);
        this.avoided.set(boat.id, avoided);
      }
      if (job) {
        loads.set(job.school, Math.max(0, (loads.get(job.school) ?? 1) - 1));
        this.fishingOrders.delete(boat.id);
      }
      const school = fish.filter(node => !this.avoided.get(boat.id)?.has(node.id) &&
        (loads.get(node.id) ?? 0) < f.defs.get(node.defId)!.resourceNode!.maxGatherers &&
        !enemies.some(e => sq(e, node) < 6000 ** 2)).sort((a, b) => {
        const price = (node: Unit) => sq(boat, node) + (loads.get(node.id) ?? 0) * 2_000_000 +
          (docks.length ? Math.min(...docks.map(d => sq(d, node))) : 0);
        return price(a) - price(b) || a.id - b.id;
      })[0];
      if (!school) {
        if (job && boat.action !== 'idle' && boat.action !== 'returning') stranded.push(boat.id);
        continue;
      }
      const batch = groups.get(school) ?? [];
      batch.push(boat);
      groups.set(school, batch);
      loads.set(school.id, (loads.get(school.id) ?? 0) + 1);
    }
    for (const [school, group] of groups) {
      if (f.budget.issue({ type: 'gather', playerId: f.view.playerId, resourceEntityId: school.id,
        entityIds: group.map(b => b.id) })) {
        for (const boat of group) this.fishingOrders.set(boat.id, { school: school.id, tick,
          best: sq(boat, school), progress: tick, phase: 'gathering', remaining: school.resourceRemaining ?? 0 });
      }
    }
    if (stranded.length) f.budget.issue({ type: 'stop', playerId: f.view.playerId, entityIds: stranded });
    f.budget.hold(boats.map(b => b.id));
  }

  private produce(f: AIFrame, docks: Unit[], fish: Unit[], boats: Unit[], navy: Unit[], enemies: Unit[],
    enemyPort: boolean, needFerry: boolean, reserve: number, homeFishery: boolean, maritime: boolean, research?: PortResearch): void {
    const rank = AGE_ORDER.indexOf(f.view.age);
    const fishingGoal = Math.min(6, Math.max(3, fish.length * 2), fish.reduce((sum, e) =>
      sum + f.defs.get(e.defId)!.resourceNode!.maxGatherers, 0), reserve ? 2 : 6);
    const fleetGoal = Math.min(16, Math.max(2, enemies.length + 2, enemyPort ? rank * 2 : 0));
    for (const dock of docks) {
      if (this.queues.has(dock.id) || !f.budget.available(dock.id)) continue;
      const yard = f.defs.get(dock.defId)!, pending = [...this.queues.values()].map(order => order.def);
      const room = f.view.populationCap - f.view.population - pending.reduce((n, d) => n + d.populationCost, 0);
      const options = (yard.production?.trainableIds ?? []).flatMap(id => {
        const d = f.defs.get(id);
        return d?.kind === 'unit' && d.tags.includes('ship') && !f.disabled.has(id) && AGE_ORDER.indexOf(d.age) <= rank &&
          d.populationCost <= room && d.cost && f.budget.canAfford(d.cost) &&
          ((homeFishery && fishing(d) && !boats.length && !pending.some(fishing)) ||
           f.budget.funds.wood >= d.cost.wood + reserve) ? [d] : [];
      });
      const boatsDue = boats.length + pending.filter(fishing).length;
      const fleet = [...navy.map(u => f.defs.get(u.defId)!), ...pending.filter(fighting)];
      const own = fleet.map(hullRole);
      const foes = enemies.map(u => hullRole(f.enemyDefs.get(u.defId)!));
      const count = (roles: HullRole[], role: HullRole) => roles.filter(r => r === role).length;
      let wanted: EntityDef | undefined;
      const warships = reserve ? [] : options.filter(fighting);
      const choose = (role: HullRole | 'patrol') => selectWarship(warships, fleet, f.uniqueUnits, role);
      if (needFerry && !pending.some(transport)) wanted = options.find(transport);
      if (!wanted && count(foes, 'fire') >= 2 && count(own, 'demolition') * 2 < count(foes, 'fire')) wanted = choose('demolition');
      if (!wanted && count(foes, 'galley') >= 2 && count(own, 'fire') < count(foes, 'galley')) wanted = choose('fire');
      if (!wanted && enemyPort && !count(own, 'bombard')) wanted = choose('bombard');
      // Keep the only free slipway available for a landing or for replacements
      // during enemy contact, even when this decision cannot afford the hull.
      const urgent = needFerry || (enemies.length > 0 && fleet.length <= enemies.length) ||
        (!boatsDue && fishingGoal > 0) || !!wanted;
      if (research?.(dock, maritime && !urgent)) continue;
      if (!wanted && !own.length && (boatsDue || enemies.length || !fish.length)) wanted = choose('patrol');
      if (!wanted && boatsDue < fishingGoal) wanted = options.find(fishing);
      if (!wanted && own.length < fleetGoal) wanted = choose('patrol');
      if (!wanted && own.length === fleetGoal && !fleet.some(d => f.uniqueUnits.has(d.id))) {
        wanted = selectWarship(warships.filter(d => f.uniqueUnits.has(d.id)), fleet, f.uniqueUnits, 'patrol');
      }
      if (!wanted?.cost || !f.budget.issue({ type: 'train', playerId: f.view.playerId, buildingId: dock.id,
        unitDefId: wanted.id, count: 1 }, wanted.cost)) continue;
      const previousId = Math.max(0, ...f.own.filter(e => e.defId === wanted.id).map(e => e.id));
      this.queues.set(dock.id, { def: wanted, due: f.view.tick + wanted.trainTicks, previousId });
    }
  }
}
