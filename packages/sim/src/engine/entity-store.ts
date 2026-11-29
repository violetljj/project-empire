import { GAIA_PLAYER_ID, type EntityDef, type EntityId, type PlayerId, type ResourceType } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { SimEntity, SimPlayerState } from '../types.js';
import { canHideInForest } from '../systems/tactics-m10b.js';
import { isInsideGarrison } from '../systems/wall-battlements.js';
import { BuildingTiles } from '../systems/building-tiles.js';
import { GatherAssignments } from '../systems/gather-assignments.js';

// One bit per live list. Definition roles never depend on an entity's current job or owner.
const enum Role {
  Unit, Building, Mobile, Actor, Wildlife, Waystation, Healer, Monastery, Relic, SacredSite,
  Wonder, Force, FoodDrop, TechNeighbor, House, MilitaryUnit, AuraBuilding, ProductionHost,
  TradeRepairGate, DropOff, Gatherer, WorkerCandidate, StaticResource, SightCandidate, Population, Concealable, Count,
}
const bit = (role: Role) => 1 << role;
const STATIC_CHANGE_WINDOW = 1024;

interface DefinitionRoles {
  mask: number;
  gate: boolean;
  mapObjective: boolean;
  resourceType?: ResourceType;
  vision: number;
  width: number;
  height: number;
}

function classify(def: EntityDef, researchHosts: Set<string>, fieldBuilderTags: Set<string>): DefinitionRoles {
  const unit = def.kind === 'unit', building = def.kind === 'building';
  const military = unit && def.tags.includes('military');
  const animal = !!def.wildlifeBehavior || def.tags.includes('herdable') || def.tags.includes('huntable');
  const sacred = def.tags.includes('sacred_site'), relic = def.tags.includes('relic');
  const actor = def.kind !== 'resource' || animal || def.health || def.combat || def.locomotion || def.gatherer || sacred || relic;
  let mask = bit(actor ? Role.Actor : Role.StaticResource);
  if (unit) mask |= bit(Role.Unit);
  if (building) mask |= bit(Role.Building);
  if (def.locomotion) mask |= bit(Role.Mobile);
  if (animal) mask |= bit(Role.Wildlife);
  if (def.isTradeWaystation) mask |= bit(Role.Waystation);
  if (def.tags.includes('healer') || def.tags.includes('monk')) mask |= bit(Role.Healer);
  if (building && def.tags.includes('religious')) mask |= bit(Role.Monastery);
  if (relic) mask |= bit(Role.Relic);
  if (sacred) mask |= bit(Role.SacredSite);
  if (building && def.tags.includes('wonder')) mask |= bit(Role.Wonder);
  if (unit || (building && def.production?.trainableIds.length)) mask |= bit(Role.Force);
  if (military) mask |= bit(Role.MilitaryUnit);
  if (building || military) {
    if (!def.buildingAura && def.dropOffResources?.includes('food')) mask |= bit(Role.FoodDrop);
    if (!def.buildingAura && def.tags.includes('tech')) mask |= bit(Role.TechNeighbor);
    if (def.tags.includes('house')) mask |= bit(Role.House);
  }
  if (building && def.buildingAura) mask |= bit(Role.AuraBuilding);
  if (building || def.production || def.tags.includes('castle') || researchHosts.has(def.id)) mask |= bit(Role.ProductionHost);
  if (def.footprint.isGate || (def.locomotion && (def.gatherer || def.tags.includes('trade')))) mask |= bit(Role.TradeRepairGate);
  if (def.dropOffResources?.length) mask |= bit(Role.DropOff);
  if (def.gatherer) mask |= bit(Role.Gatherer);
  if (def.gatherer || (unit && (def.canBuildTags?.length || def.tags.some(tag => fieldBuilderTags.has(tag))))) {
    mask |= bit(Role.WorkerCandidate);
  }
  if (def.visionRadiusTiles > 0 || def.isTradeWaystation) mask |= bit(Role.SightCandidate);
  if (def.populationCost || def.populationProvided) mask |= bit(Role.Population);
  if (canHideInForest(def)) mask |= bit(Role.Concealable);
  return { mask, gate: def.footprint.isGate, resourceType: def.resourceNode?.resourceType, vision: def.visionRadiusTiles,
    width: def.footprint.tilesX ?? 1, height: def.footprint.tilesY ?? 1,
    mapObjective: !!def.isTradeWaystation || sacred || def.tags.includes('neutral_market') };
}

/** Monotonic spawns append. Replacements, removals and non-monotonic IDs touch only their role lists. */
function updateSorted(list: SimEntity[], entity: SimEntity, add: boolean): void {
  if (add && (!list.length || list[list.length - 1]!.id < entity.id)) {
    list.push(entity);
    return;
  }
  let low = 0, high = list.length;
  while (low < high) {
    const mid = (low + high) >>> 1;
    if (list[mid]!.id < entity.id) low = mid + 1;
    else high = mid;
  }
  if (add) list.splice(low, 0, entity);
  else if (list[low]?.id === entity.id) list.splice(low, 1);
}

class TickRoster {
  private readonly lists = Array.from({ length: Role.Count }, (): SimEntity[] => []);
  readonly liveEntities: SimEntity[] = [];
  // Regicide inspects fallen kings; explored objectives can remain visible on a player's map after death.
  readonly actors: SimEntity[] = [];
  private readonly historyByDefinition = new Map<string, SimEntity[]>();
  readonly mapObjectives: SimEntity[] = [];
  readonly units = this.lists[Role.Unit]!;
  readonly buildings = this.lists[Role.Building]!;
  readonly liveBuildings = this.buildings;
  readonly mobile = this.lists[Role.Mobile]!;
  readonly liveActors = this.lists[Role.Actor]!;
  readonly wildlife = this.lists[Role.Wildlife]!;
  readonly waystations = this.lists[Role.Waystation]!;
  readonly healers = this.lists[Role.Healer]!;
  readonly monasteries = this.lists[Role.Monastery]!;
  readonly relics = this.lists[Role.Relic]!;
  readonly sacredSites = this.lists[Role.SacredSite]!;
  readonly wonders = this.lists[Role.Wonder]!;
  readonly forces = this.lists[Role.Force]!;
  readonly foodDrops = this.lists[Role.FoodDrop]!;
  readonly techNeighbors = this.lists[Role.TechNeighbor]!;
  readonly houses = this.lists[Role.House]!;
  readonly militaryUnits = this.lists[Role.MilitaryUnit]!;
  readonly concealableUnits = this.lists[Role.Concealable]!;
  readonly auraBuildings = this.lists[Role.AuraBuilding]!;
  readonly productionHosts = this.lists[Role.ProductionHost]!;
  readonly tradeRepairGates = this.lists[Role.TradeRepairGate]!;
  readonly liveDropOffs = this.lists[Role.DropOff]!;
  readonly liveGatherers = this.lists[Role.Gatherer]!;
  readonly populationSources = this.lists[Role.Population]!;
  readonly liveStaticResources = this.lists[Role.StaticResource]!;
  readonly gatherAssignments = new GatherAssignments();
  readonly buildingTiles = new BuildingTiles();
  private readonly byResource: Record<ResourceType, SimEntity[]> = { food: [], wood: [], stone: [], gold: [] };
  private readonly workerFrame: SimEntity[] = [];
  private readonly sightFrame: SimEntity[] = [];
  private readonly definitions = new Map<string, DefinitionRoles>();
  private readonly playerDefinitions = new Map<PlayerId, ReadonlyMap<string, EntityDef>>();
  private readonly conditionalSight = new Set<string>();
  buildingTopologyVersion = 0;
  staticResourceVersion = 0;

  constructor(registry: ContentRegistry) {
    const researchHosts = new Set([...registry.techs.values()].flatMap(tech => tech.researchedAtIds));
    const fieldBuilderTags = new Set<string>();
    for (const civ of registry.civilizations.values()) {
      for (const hook of civ.hooks) {
        if (hook.event === 'onMatchStart' && typeof hook.params.fieldBuilderTag === 'string') {
          fieldBuilderTags.add(hook.params.fieldBuilderTag);
        }
      }
    }
    for (const def of registry.entities.values()) {
      const roles = classify(def, researchHosts, fieldBuilderTags);
      this.definitions.set(def.id, roles);
      if ((roles.mask & bit(Role.SightCandidate)) && roles.vision <= 0) this.conditionalSight.add(def.id);
    }
  }

  liveResourcesByType(type: ResourceType): readonly SimEntity[] { return this.byResource[type]; }

  actorsOfDefinition(defId: string): readonly SimEntity[] {
    let actors = this.historyByDefinition.get(defId);
    if (!actors) {
      actors = this.actors.filter(entity => entity.defId === defId);
      this.historyByDefinition.set(defId, actors);
    }
    return actors;
  }

  isWorkerFrame(list: readonly SimEntity[]): boolean { return list === this.workerFrame; }

  trackBuilder(entity: SimEntity): void {
    const candidates = this.lists[Role.WorkerCandidate]!;
    if (!(this.definitions.get(entity.defId)!.mask & bit(Role.WorkerCandidate)) && !candidates.includes(entity)) {
      updateSorted(candidates, entity, true);
    }
  }

  isStaticResource(entity: SimEntity): boolean {
    return !!(this.definitions.get(entity.defId)!.mask & bit(Role.StaticResource));
  }

  isGate(entity: SimEntity): boolean {
    return this.definitions.get(entity.defId)!.gate;
  }

  get liveBuildersAndGatherers(): readonly SimEntity[] {
    const candidates = this.lists[Role.WorkerCandidate]!;
    // Completing a landmark can spawn units. Economy processes the workers present at phase entry.
    this.workerFrame.length = 0;
    let nextGatherer = 0;
    for (const e of candidates) {
      if (this.liveGatherers[nextGatherer] === e) {
        nextGatherer++;
        this.workerFrame.push(e);
      } else if (e.action === 'building') {
        this.workerFrame.push(e);
      }
    }
    return this.workerFrame;
  }

  get sightSources(): readonly SimEntity[] {
    // Membership can change between two reads (garrisons, conversion and waystations).
    // Reuse the ordered view while reading those live fields, even within the same tick.
    let count = 0;
    for (const e of this.lists[Role.SightCandidate]!) {
      const owner = e.waystationOwnerId ?? e.ownerId;
      if (owner === GAIA_PLAYER_ID || e.action === 'dead' || isInsideGarrison(e)) continue;
      if (this.conditionalSight.size && this.conditionalSight.has(e.defId) && e.waystationOwnerId === undefined) {
        const vision = this.playerDefinitions.get(owner)?.get(e.defId)?.visionRadiusTiles ?? this.definitions.get(e.defId)!.vision;
        if (vision <= 0) continue;
      }
      if (this.sightFrame[count] !== e) this.sightFrame[count] = e;
      count++;
    }
    if (this.sightFrame.length !== count) this.sightFrame.length = count;
    return this.sightFrame;
  }
  get liveSightSources(): readonly SimEntity[] { return this.sightSources; }

  resolvedDefinitionsChanged(player: SimPlayerState): void {
    this.playerDefinitions.set(player.playerId, player.resolvedDefs);
    this.buildingTopologyVersion++;
    // Custom techs can give sight or population to a type that initially provided neither.
    let gained: Map<string, number> | undefined;
    for (const def of player.resolvedDefs.values()) {
      const roles = this.definitions.get(def.id)!;
      if (((roles.mask & bit(Role.SightCandidate)) || def.visionRadiusTiles > 0) &&
          (roles.vision <= 0 || def.visionRadiusTiles <= 0)) this.conditionalSight.add(def.id);
      const added = ((def.visionRadiusTiles > 0 ? bit(Role.SightCandidate) : 0) |
        (def.populationCost || def.populationProvided ? bit(Role.Population) : 0)) & ~roles.mask;
      if (added) {
        roles.mask |= added;
        (gained ??= new Map()).set(def.id, added);
      }
    }
    if (gained) for (const entity of this.liveEntities) {
      const added = gained.get(entity.defId) ?? 0;
      if (added & bit(Role.SightCandidate)) updateSorted(this.lists[Role.SightCandidate]!, entity, true);
      if (added & bit(Role.Population)) updateSorted(this.populationSources, entity, true);
    }
  }

  updateHistory(entity: SimEntity, add: boolean): void {
    const def = this.definitions.get(entity.defId)!;
    if (def.mask & bit(Role.Actor)) {
      updateSorted(this.actors, entity, add);
      const watched = this.historyByDefinition.get(entity.defId);
      if (watched) updateSorted(watched, entity, add);
    }
    if (def.mapObjective) updateSorted(this.mapObjectives, entity, add);
  }

  updateLive(entity: SimEntity, add: boolean): void {
    const def = this.definitions.get(entity.defId)!;
    if (def.mask & bit(Role.Gatherer)) {
      if (add) this.gatherAssignments.track(entity);
      else this.gatherAssignments.untrack(entity);
    }
    if (def.mask & bit(Role.Building)) {
      if (add) this.buildingTiles.track(entity, entity.footprintTilesX ?? def.width, entity.footprintTilesY ?? def.height);
      else this.buildingTiles.untrack(entity);
    }
    updateSorted(this.liveEntities, entity, add);
    if (def.resourceType) updateSorted(this.byResource[def.resourceType], entity, add);
    let mask = def.mask;
    if (entity.productionQueue.length || !add) mask |= bit(Role.ProductionHost);
    if (!add) mask |= bit(Role.WorkerCandidate);
    if (mask & (bit(Role.Building) | bit(Role.FoodDrop) | bit(Role.TechNeighbor) | bit(Role.House))) this.buildingTopologyVersion++;
    if (mask & bit(Role.StaticResource)) this.staticResourceVersion++;
    while (mask) {
      const flag = mask & -mask;
      updateSorted(this.lists[31 - Math.clz32(flag)]!, entity, add);
      mask ^= flag;
    }
  }

  clear(): void {
    for (const worker of this.liveGatherers) this.gatherAssignments.untrack(worker);
    for (const building of this.buildings) this.buildingTiles.untrack(building);
    for (const list of this.lists) list.length = 0;
    for (const list of Object.values(this.byResource)) list.length = 0;
    this.liveEntities.length = this.actors.length = this.mapObjectives.length = 0;
    for (const actors of this.historyByDefinition.values()) actors.length = 0;
    this.sightFrame.length = this.workerFrame.length = 0;
    this.buildingTopologyVersion++;
    this.staticResourceVersion++;
  }
}

/** Dead entities remain addressable by ID. Tick phases index only living participants. */
export class EntityStore extends Map<EntityId, SimEntity> {
  readonly roster: TickRoster;
  private highestInserted = -Infinity;
  private orderedIds = true;
  get idsInInsertionOrder(): boolean { return this.orderedIds; }
  // Normal simulation IDs start at one and increase by one. Keep the Map for sparse
  // imported IDs, iteration and public Map semantics, including retained corpses.
  private readonly byId: (SimEntity | undefined)[] = [undefined];
  private dead = new WeakSet<SimEntity>();
  private readonly observedStocks = new WeakSet<SimEntity>();
  private readonly dirtyStaticIds = new Set<EntityId>();
  private readonly staticChanges: EntityId[] = [];
  private staticRevision = 0;
  private staticResetRevision = 0;

  constructor(registry: ContentRegistry) {
    super();
    this.roster = new TickRoster(registry);
  }

  get buildingTopologyVersion(): number { return this.roster.buildingTopologyVersion; }
  override get(id: EntityId): SimEntity | undefined { return this.byId[id] ?? super.get(id); }
  get staticResourceVersion(): number { return this.roster.staticResourceVersion; }

  get staticResourceMutationVersion(): number {
    // Coalesce repeated writes by several workers before publishing the next view.
    if (!this.dirtyStaticIds.size) return this.staticRevision;
    for (const id of this.dirtyStaticIds) {
      this.staticChanges[++this.staticRevision % STATIC_CHANGE_WINDOW] = id;
    }
    this.dirtyStaticIds.clear();
    return this.staticRevision;
  }

  staticResourceChangesSince(version: number): Set<EntityId> | undefined {
    const latest = this.staticResourceMutationVersion;
    if (version < this.staticResetRevision || latest - version > STATIC_CHANGE_WINDOW) return;
    const changed = new Set<EntityId>();
    for (let revision = version + 1; revision <= latest; revision++) {
      changed.add(this.staticChanges[revision % STATIC_CHANGE_WINDOW]!);
    }
    return changed;
  }

  isLiveStaticResource(entity: SimEntity): boolean {
    return entity.action !== 'dead' && !this.dead.has(entity) && this.roster.isStaticResource(entity);
  }

  markStaticResourceChanged(entity: SimEntity): void {
    if (this.roster.isStaticResource(entity)) this.dirtyStaticIds.add(entity.id);
  }

  /** Debug and scenario code can adjust a node's stock through its public entity. */
  observeStaticStock(entity: SimEntity): void {
    if (this.observedStocks.has(entity)) return;
    this.observedStocks.add(entity);
    let amount = entity.resourceRemaining;
    Object.defineProperty(entity, 'resourceRemaining', {
      enumerable: true,
      configurable: true,
      get: () => amount,
      set: (next: SimEntity['resourceRemaining']) => {
        if (next === amount) return;
        amount = next;
        if (this.get(entity.id) === entity) this.markStaticResourceChanged(entity);
      },
    });
  }

  markDead(entity: SimEntity): void {
    if (this.get(entity.id) !== entity || this.dead.has(entity)) return;
    entity.action = 'dead';
    this.dead.add(entity);
    this.roster.updateLive(entity, false);
    this.markStaticResourceChanged(entity);
  }

  override set(id: EntityId, entity: SimEntity): this {
    const previous = this.get(id);
    if (previous) this.unindex(previous);
    else {
      if (id < this.highestInserted) this.orderedIds = false;
      this.highestInserted = Math.max(this.highestInserted, id);
    }
    super.set(id, entity);
    if (Number.isInteger(id) && id >= 0 && id <= this.byId.length) this.byId[id] = entity;
    this.roster.updateHistory(entity, true);
    if (entity.action === 'dead') this.dead.add(entity);
    else {
      this.roster.updateLive(entity, true);
      this.markStaticResourceChanged(entity);
    }
    return this;
  }

  private unindex(entity: SimEntity): void {
    this.roster.updateHistory(entity, false);
    if (!this.dead.delete(entity)) {
      this.roster.updateLive(entity, false);
      this.markStaticResourceChanged(entity);
    }
  }

  override delete(id: EntityId): boolean {
    const previous = this.get(id);
    if (!previous) return false;
    this.unindex(previous);
    if (this.byId[id] !== undefined) this.byId[id] = undefined;
    return super.delete(id);
  }

  override clear(): void {
    super.clear();
    this.highestInserted = -Infinity;
    this.orderedIds = true;
    this.byId.length = 1;
    this.byId[0] = undefined;
    this.roster.clear();
    this.dead = new WeakSet();
    this.dirtyStaticIds.clear();
    this.staticResetRevision = ++this.staticRevision;
  }
}
