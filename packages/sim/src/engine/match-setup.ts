import {
  AGE_ORDER, SIM_TPS, type AgeId, type EntityDef, type PlayerId, type ResourceBundle, type StartingResourcesMode, type Vec2i,
} from '@empire/contracts';
import { milliToTile } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { getStance } from '../systems/diplomacy.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import type { EngineState } from './engine-state.js';

export function startingResources(base: ResourceBundle, mode: StartingResourcesMode = 'standard'): ResourceBundle {
  if (mode === 'deathmatch') return { food: 10_000, wood: 10_000, gold: 8_000, stone: 4_000 };
  if (mode === 'high') return { food: base.food + 600, wood: base.wood + 600, gold: base.gold + 600, stone: base.stone + 600 };
  return { ...base };
}

function stamp(occupied: Uint8Array, width: number, point: Vec2i, w: number, h: number): void {
  for (let y = point.y; y < point.y + h; y++) occupied.fill(1, y * width + point.x, y * width + point.x + w);
}

function occupyEntity(engine: SimEngine, occupied: Uint8Array, e: SimEntity): void {
  if (e.action === 'dead' || e.garrisonedInId !== undefined) return;
  const fp = engine.getDefForEntity(e).footprint;
  const radius = fp.radiusMilli ?? 0;
  const left = Math.max(0, e.tileX ?? milliToTile(e.x - radius));
  const top = Math.max(0, e.tileY ?? milliToTile(e.y - radius));
  const right = Math.min(engine.nav.width, e.tileX !== undefined ? e.tileX + (fp.tilesX ?? 1) : milliToTile(e.x + radius) + 1);
  const bottom = Math.min(engine.nav.height, e.tileY !== undefined ? e.tileY + (fp.tilesY ?? 1) : milliToTile(e.y + radius) + 1);
  if (right > left && bottom > top) stamp(occupied, engine.nav.width, { x: left, y: top }, right - left, bottom - top);
}

function freeAnchor(engine: SimEngine, occupied: Uint8Array, center: Vec2i, def: EntityDef): Vec2i | undefined {
  const { nav } = engine;
  const w = def.footprint.tilesX ?? 1;
  const h = def.footprint.tilesY ?? 1;
  const x0 = center.x - Math.floor(w / 2), y0 = center.y - Math.floor(h / 2);
  const fits = (x: number, y: number): boolean => {
    if (!nav.canPlaceBuilding(x, y, w, h, def.footprint.placementRule)) return false;
    for (let dy = 0; dy < h; dy++) {
      for (let dx = 0; dx < w; dx++) {
        if (occupied[nav.index(x + dx, y + dy)]) return false;
      }
    }
    return true;
  };
  for (let radius = 0; radius < Math.max(nav.width, nav.height); radius++) {
    const west = x0 - radius, east = x0 + radius;
    const left = Math.max(0, west), right = Math.min(nav.width - w, east);
    const top = Math.max(0, y0 - radius), bottom = Math.min(nav.height - h, y0 + radius);
    for (let y = top; y <= bottom; y++) {
      if (Math.abs(y - y0) === radius) {
        for (let x = left; x <= right; x++) if (fits(x, y)) return { x, y };
      } else {
        if (west >= left && west <= right && fits(west, y)) return { x: west, y };
        if (east >= left && east <= right && fits(east, y)) return { x: east, y };
      }
    }
  }
}

const STARTING_BUILDINGS: Record<Exclude<AgeId, 'dark'>, readonly string[]> = {
  feudal: ['house', 'house'],
  castle: ['barracks', 'blacksmith'],
  imperial: ['barracks', 'blacksmith'],
};

/** Free starting sites use the same placement rules as player construction. */
export function placeStartingBuildings(engine: SimEngine, age?: AgeId): void {
  if (!age || age === 'dark') return;
  const occupied = new Uint8Array(engine.nav.width * engine.nav.height);
  for (const entity of engine.entities.roster.liveEntities) occupyEntity(engine, occupied, entity);
  const players = [...engine.players.values()].sort((a, b) => a.playerId - b.playerId);
  for (const player of players) {
    const owned = engine.entities.roster.liveBuildings.filter(e => e.ownerId === player.playerId);
    const home = owned.find(e => engine.getDefForEntity(e).tags.includes('town_center')) ?? owned[0] ??
      engine.entities.roster.liveActors.find(e => e.ownerId === player.playerId);
    if (!home) continue;
    const center = { x: milliToTile(home.x), y: milliToTile(home.y) };
    const civ = engine.registry.getCivilization(player.civId);
    for (const desired of STARTING_BUILDINGS[age]) {
      for (const id of desired === 'house' ? [desired] : [desired, 'house']) {
        const def = player.resolvedDefs.get(id);
        if (def?.kind !== 'building' || civ.disabledEntityIds.includes(id) ||
            AGE_ORDER.indexOf(def.age) > AGE_ORDER.indexOf(age)) continue;
        const site = freeAnchor(engine, occupied, center, def);
        if (!site) continue;
        const entity = engine.spawnEntityAtTile(id, player.playerId, site.x, site.y, true);
        occupyEntity(engine, occupied, entity);
        break;
      }
    }
  }
}

export function treatyTicks(minutes = 0): number {
  return minutes * 60 * SIM_TPS;
}

/** Protect other players during the treaty, including neutral players who can be attacked explicitly. */
export function isTreatyProtected(
  players: ReadonlyMap<PlayerId, SimPlayerState>,
  remainingTicks: number,
  sourceOwner: PlayerId,
  targetOwner: PlayerId,
): boolean {
  if (remainingTicks <= 0 || sourceOwner === targetOwner) return false;
  const source = players.get(sourceOwner);
  return !!source && players.has(targetOwner) && getStance(source, targetOwner) !== 'ally';
}

export function stepTreaty(engine: SimEngine, state: EngineState): void {
  if (state.treatyRemainingTicks > 0 && --state.treatyRemainingTicks === 0) {
    state.pendingEvents.push({ type: 'treaty_ended', tick: engine.tick });
  }
}
