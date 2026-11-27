import type { EntityId } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { SimEntity } from '../types.js';

/** Only definition-level roles are cached. Life, ownership, garrison and positions are read live. */
class TickRoster {
  readonly units: SimEntity[] = [];
  readonly buildings: SimEntity[] = [];
  readonly mobile: SimEntity[] = [];
  readonly actors: SimEntity[] = [];
  readonly wildlife: SimEntity[] = [];
  readonly waystations: SimEntity[] = [];
  readonly healers: SimEntity[] = [];
  readonly monasteries: SimEntity[] = [];
  readonly relics: SimEntity[] = [];
  readonly sacredSites: SimEntity[] = [];
  readonly wonders: SimEntity[] = [];
  readonly forces: SimEntity[] = [];
  readonly foodDrops: SimEntity[] = [];
  readonly techNeighbors: SimEntity[] = [];
  readonly houses: SimEntity[] = [];
  readonly militaryUnits: SimEntity[] = [];
  readonly auraBuildings: SimEntity[] = [];
  readonly productionHosts: SimEntity[] = [];
  readonly tradeRepairGates: SimEntity[] = [];

  constructor(entities: Iterable<SimEntity>, registry: ContentRegistry, researchHosts: ReadonlySet<string>) {
    for (const e of entities) {
      const def = registry.getEntity(e.defId);
      if (def.kind === 'unit') this.units.push(e);
      if (def.kind === 'building') this.buildings.push(e);
      if (def.locomotion) this.mobile.push(e);
      const animal = def.tags.includes('herdable') || def.tags.includes('huntable');
      if (animal) this.wildlife.push(e);
      // Static harvest nodes remain available by ID for gathering, vision and snapshots.
      if (def.kind !== 'resource' || animal || def.health || def.combat || def.locomotion || def.gatherer ||
          def.tags.includes('sacred_site') || def.tags.includes('relic')) this.actors.push(e);
      if (def.isTradeWaystation) this.waystations.push(e);
      if (def.tags.includes('healer') || def.tags.includes('monk')) this.healers.push(e);
      if (def.tags.includes('religious') && def.kind === 'building') this.monasteries.push(e);
      if (def.tags.includes('relic')) this.relics.push(e);
      if (def.tags.includes('sacred_site')) this.sacredSites.push(e);
      if (def.kind === 'building' && def.tags.includes('wonder')) this.wonders.push(e);
      if (def.kind === 'unit' || (def.kind === 'building' && def.production?.trainableIds.length)) this.forces.push(e);
      const militaryUnit = def.kind === 'unit' && def.tags.includes('military');
      if (militaryUnit) this.militaryUnits.push(e);
      if (def.kind === 'building' || militaryUnit) {
        if (!def.buildingAura && def.dropOffResources?.includes('food')) this.foodDrops.push(e);
        if (!def.buildingAura && def.tags.includes('tech')) this.techNeighbors.push(e);
        if (def.tags.includes('house')) this.houses.push(e);
      }
      if (def.kind === 'building' && def.buildingAura) this.auraBuildings.push(e);
      if (def.kind === 'building' || def.production || def.tags.includes('castle') || researchHosts.has(e.defId) ||
          e.productionQueue.length) this.productionHosts.push(e);
      if (def.footprint.isGate || (def.locomotion && (def.gatherer || def.tags.includes('trade')))) {
        this.tradeRepairGates.push(e);
      }
    }
    for (const list of [this.units, this.buildings, this.mobile, this.actors, this.wildlife, this.waystations,
      this.healers, this.monasteries, this.relics, this.sacredSites, this.wonders, this.forces,
      this.auraBuildings, this.productionHosts]) {
      list.sort((a, b) => a.id - b.id);
    }
  }
}

/** Retain normal Map lookups for resources and targets; rebuild small phase lists only on membership changes. */
export class EntityStore extends Map<EntityId, SimEntity> {
  private cached?: TickRoster;
  private readonly researchHosts: Set<string>;

  constructor(private readonly registry: ContentRegistry) {
    super();
    this.researchHosts = new Set([...registry.techs.values()].flatMap(tech => tech.researchedAtIds));
  }

  get roster(): TickRoster { return this.cached ??= new TickRoster(this.values(), this.registry, this.researchHosts); }

  override set(id: EntityId, entity: SimEntity): this {
    this.cached = undefined;
    return super.set(id, entity);
  }

  override delete(id: EntityId): boolean {
    this.cached = undefined;
    return super.delete(id);
  }

  override clear(): void {
    this.cached = undefined;
    super.clear();
  }
}
