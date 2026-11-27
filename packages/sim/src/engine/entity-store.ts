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

  constructor(entities: Iterable<SimEntity>, registry: ContentRegistry) {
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
    }
    for (const list of [this.units, this.buildings, this.mobile, this.actors, this.wildlife, this.waystations]) {
      list.sort((a, b) => a.id - b.id);
    }
  }
}

/** Retain normal Map lookups for resources and targets; rebuild small phase lists only on membership changes. */
export class EntityStore extends Map<EntityId, SimEntity> {
  private cached?: TickRoster;

  constructor(private readonly registry: ContentRegistry) { super(); }

  get roster(): TickRoster { return this.cached ??= new TickRoster(this.values(), this.registry); }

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
