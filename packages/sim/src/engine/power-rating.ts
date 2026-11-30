import type { EntityDef, PlayerId, PlayerPowerBreakdown, ResourceBundle } from '@empire/contracts';
import type { SimEngine } from '../engine.js';
import type { SimEntity } from '../types.js';

const AGE_POINTS = { dark: 0, feudal: 280, castle: 760, imperial: 1500 } as const;

function resourceTotal(cost: ResourceBundle | undefined): number {
  return cost ? cost.food + cost.wood + cost.gold + cost.stone : 0;
}

function economicBuildingPoints(tags: EntityDef['tags']): number {
  if (tags.includes('town_center')) return 160;
  if (tags.includes('market') || tags.includes('dock') ||
      (tags.includes('economic') && tags.includes('unique_building'))) return 65;
  if (tags.includes('drop_off')) return 35;
  if (tags.includes('house') || tags.includes('farm')) return 20;
  return 0;
}

type PowerRatings = Map<PlayerId, PlayerPowerBreakdown>;

/** Complete scoreboard shared by all seats polled before this tick's commands are applied. */
export function publicPowerRatings(engine: SimEngine): PowerRatings {
  const ratings = initialPowerRatings(engine);
  const roster = engine.entities.roster;
  for (const e of roster.liveActors) addEntityPower(engine, ratings, e);
  // A capturable waystation can be a passive resource in a content pack.
  for (const e of roster.mapObjectives) {
    if (roster.isStaticResource(e)) addEntityPower(engine, ratings, e);
  }
  return computePowerRatings(engine, ratings);
}

/** Player and exploration contributions before scoring the living entities. */
export function initialPowerRatings(engine: SimEngine): PowerRatings {
  const ratings = new Map<PlayerId, PlayerPowerBreakdown>();
  const tileCount = engine.map.width * engine.map.height;
  for (const p of engine.players.values()) {
    if (p.defeated) continue;
    let technology = AGE_POINTS[p.age] + (p.doctrineId ? 180 : 0);
    for (const techId of p.researchedTechIds) {
      technology += 45 + Math.floor(resourceTotal(engine.registry.getTech(techId).cost) / 4);
    }
    ratings.set(p.playerId, {
      total: 0,
      economy: Math.floor(resourceTotal(p.resources) / 25) + (p.prosperityScore ?? 0) * 8,
      military: 0,
      technology,
      expansion: Math.floor(engine.fog.getPlayerExploredCount(p.playerId) * 400 / tileCount),
    });
  }

  return ratings;
}

export function addEntityPower(engine: SimEngine, ratings: PowerRatings, e: SimEntity, knownDef?: EntityDef): void {
  if (e.action === 'dead' || e.hp <= 0 || !e.isComplete) return;
  if (e.sacredOwnerId !== undefined) {
    const holder = ratings.get(e.sacredOwnerId);
    if (holder) holder.expansion += 220;
  }
  if (e.waystationOwnerId !== undefined) {
    const holder = ratings.get(e.waystationOwnerId);
    if (holder) holder.expansion += 140;
  }
  const rating = ratings.get(e.ownerId);
  if (!rating) return;
  const def = knownDef ?? engine.getDefForEntity(e);
  const tags = def.tags;
  rating.technology += ((e.relicCount ?? 0) + Number(e.carryingRelicId !== undefined)) * 160;
  if (def.kind === 'building') {
    rating.economy += economicBuildingPoints(tags);
    rating.expansion += 25 + (tags.includes('wonder') ? 800 : 0);
    if (tags.includes('tower') || tags.includes('outpost') || tags.includes('castle')) {
      rating.military += Math.floor(resourceTotal(def.cost) * 35 / 100) + (e.turretUpgrade ? 90 : 0);
    }
  } else if (def.kind === 'unit') {
    if (tags.includes('villager')) {
      rating.economy += 35;
    } else if (tags.includes('trade') || tags.includes('fishing_boat')) {
      rating.economy += 40;
    } else if (tags.includes('military') || tags.includes('naval') || tags.includes('siege') || tags.includes('monk')) {
      const base = Math.floor(resourceTotal(def.cost) * 45 / 100);
      const healthPct = Math.max(25, Math.floor(e.hp * 100 / e.maxHp));
      rating.military += Math.floor(base * (100 + (e.veteranRank ?? 0) * 12) * healthPct / 10_000);
    }
  }
}

/** Snapshots can supply totals already accumulated during their authoritative entity walk. */
export function computePowerRatings(engine: SimEngine, accumulated?: PowerRatings): PowerRatings {
  const ratings = accumulated ?? initialPowerRatings(engine);
  if (!accumulated) {
    for (const e of engine.entities.roster.liveEntities) addEntityPower(engine, ratings, e);
  }
  for (const p of engine.players.values()) {
    const rating = ratings.get(p.playerId);
    if (rating) rating.total = rating.economy + rating.military + rating.technology + rating.expansion;
    else ratings.set(p.playerId, { total: 0, economy: 0, military: 0, technology: 0, expansion: 0 });
  }
  return ratings;
}
