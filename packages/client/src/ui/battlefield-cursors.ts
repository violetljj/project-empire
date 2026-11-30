import { GAIA_PLAYER_ID, MILLI_TILE, type DiplomaticStance, type EntityDef, type EntityRenderState, type PlayerHudState, type RenderSnapshot } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { economicAction, isLoadedTransport } from '../app/naval-orders.js';
import { enemyCountersSelection, resolvedTacticalDef, shelterVacancy } from '../app/selection-tactics.js';

// The packaged cursor art has a warm line and a dark rim for light and dark ground.
function cursorImage(key: string, fallback = 'pointer', centered = false): string {
  return `url("/assets/ui/generated/cursors/${key}.png") ${centered ? '16 16' : '2 2'}, ${fallback}`;
}

export const BATTLEFIELD_CURSORS = Object.freeze({
  default: cursorImage('default', 'default'),
  pan: cursorImage('pan', 'grabbing', true),
  attack: cursorImage('attack', 'crosshair', true),
  chop: cursorImage('chop'),
  mine: cursorImage('mine'),
  gather: cursorImage('gather'),
  fish: cursorImage('fish'),
  build: cursorImage('build'),
  repair: cursorImage('repair'),
  garrison: cursorImage('garrison'),
  escort: cursorImage('escort'),
  counterAttack: cursorImage('counterAttack', 'crosshair', true),
  trade: cursorImage('trade'),
  heal: cursorImage('heal'),
  convert: cursorImage('convert'),
  rally: cursorImage('rally', 'crosshair'),
  land: cursorImage('land'),
  move: cursorImage('move'),
  invalid: cursorImage('invalid', 'not-allowed', true),
  flare: cursorImage('flare', 'crosshair', true),
  deposit: cursorImage('deposit'),
});
export type BattlefieldCursorKey = keyof typeof BATTLEFIELD_CURSORS;

export interface BattlefieldCursorContext {
  hit: EntityRenderState | null;
  selected: readonly EntityRenderState[];
  players: readonly PlayerHudState[];
  viewerId: number;
  defs: ReadonlyMap<string, EntityDef>;
  order?: 'attack_move' | 'attack_ground' | 'set_rally' | 'land_transport' | null;
  placementValid?: boolean;
  landingValid?: boolean;
  capacity?: number;
  preferRepair?: boolean;
  flare?: boolean;
  pan?: boolean;
  readOnly?: boolean;
}

let battlefield: { registry: ContentRegistry; snapshot: () => RenderSnapshot | null } | undefined;
export function bindCursorBattlefield(registry: ContentRegistry, snapshot: () => RenderSnapshot | null): void {
  battlefield = { registry, snapshot };
}

function liveSnapshot(ctx: BattlefieldCursorContext) {
  const snapshot = battlefield?.snapshot();
  return snapshot?.players === ctx.players && battlefield?.registry.entities === ctx.defs ? snapshot : undefined;
}

export function canEscortCart(unit: EntityRenderState, def: EntityDef, target: EntityRenderState, targetDef: EntityDef): boolean {
  return target.kind === 'unit' && target.hp > 0 && target.action !== 'dead' && targetDef.tags.includes('trade') &&
    unit.kind === 'unit' && unit.hp > 0 && unit.action !== 'dead' && unit.mountedOnWallId === undefined &&
    unit.id !== target.id && def.tags.includes('military') && !!def.locomotion && !!def.combat?.weapons.length;
}

// A full clicked segment may still accept orders for connected ramparts within ten tiles.
const adjacentSeats = new WeakMap<RenderSnapshot, Map<number, boolean>>();
function hasAdjacentSeats(ctx: BattlefieldCursorContext, wall: EntityRenderState): boolean {
  const snapshot = liveSnapshot(ctx);
  if (!snapshot) return false;
  let answers = adjacentSeats.get(snapshot);
  if (!answers) adjacentSeats.set(snapshot, answers = new Map());
  const cached = answers.get(wall.id);
  if (cached !== undefined) return cached;
  const cells = new Map<number, boolean>();
  const width = snapshot.mapWidth, ox = Math.floor(wall.x / MILLI_TILE), oy = Math.floor(wall.y / MILLI_TILE);
  for (const e of snapshot.entities) {
    if (e.ownerId !== wall.ownerId || e.kind !== 'building' || e.hp <= 0 || e.action === 'dead' || (e.constructionProgress ?? 1) < 1) continue;
    const x = Math.floor(e.x / MILLI_TILE), y = Math.floor(e.y / MILLI_TILE);
    if (Math.abs(x - ox) + Math.abs(y - oy) > 10) continue;
    const def = ctx.defs.get(e.defId);
    if (def?.tags.includes('wall') && def.garrison) cells.set(y * width + x, (e.garrisonCount ?? 0) < def.garrison.capacity);
  }
  const start = oy * width + ox, queue = [start];
  cells.delete(start);
  for (let i = 0; i < queue.length; i++) {
    const tile = queue[i]!, x = tile % width;
    for (const next of [tile - width, tile + width, x > 0 ? tile - 1 : -1, x < width - 1 ? tile + 1 : -1]) {
      if (cells.get(next)) { answers.set(wall.id, true); return true; }
      if (cells.delete(next)) queue.push(next);
    }
  }
  answers.set(wall.id, false);
  return false;
}

export function tacticalHover(ctx: BattlefieldCursorContext, hit: EntityRenderState, key: BattlefieldCursorKey,
  base: { subtitle: string; accentColor: string; cursor: string }) {
  const def = ctx.defs.get(hit.defId);
  if (!def || ctx.order || ctx.flare) return base;
  if (key === 'counterAttack') return { subtitle: `敌方 (${hit.hp}/${hit.maxHp}) · ⚠ 对方克制我方主力`, accentColor: '#edb45d', cursor: 'crosshair' };
  if (key === 'escort') return { subtitle: (hit.ownerId === ctx.viewerId ? '' : '盟友 · ') + '右键护航商队', accentColor: '#79cead', cursor: 'pointer' };
  if (key === 'garrison' && def.tags.includes('wall')) {
    const full = (hit.garrisonCount ?? 0) >= (ctx.capacity ?? def.garrison!.capacity);
    return { ...base, subtitle: base.subtitle + (full ? ' · 分赴邻墙空位' : '') + ' · 射程/视野/护甲提升' };
  }
  const shelter = hit.ownerId === ctx.viewerId && shelterVacancy(hit, def, ctx.capacity);
  return shelter ? { ...base, subtitle: base.subtitle + ' · ' + shelter.label, accentColor: shelter.full ? '#ed9d55' : base.accentColor } : base;
}

export function canRallyFrom(actor: EntityRenderState, def: EntityDef, viewerId: number): boolean {
  return actor.ownerId === viewerId && actor.kind === 'building' && actor.action !== 'dead' && actor.hp > 0 &&
    (actor.constructionProgress ?? 1) >= 1 && (!!def.production?.trainableIds.length || def.tags.includes('castle'));
}

export function canBoardCarrier(unit: EntityRenderState, unitDef: EntityDef, target: EntityRenderState, targetDef: EntityDef): boolean {
  const carrier = targetDef.garrison;
  const wall = targetDef.tags.includes('wall');
  if (!carrier || (target.kind !== 'unit' && target.kind !== 'building') || target.action === 'dead' || target.hp <= 0 ||
      (target.constructionProgress ?? 1) < 1 || unit.ownerId !== target.ownerId || unit.kind !== 'unit' ||
      unit.action === 'dead' || unit.hp <= 0 || unit.id === target.id || (unit.garrisonCount ?? 0) > 0 ||
      unit.mountedOnWallId !== undefined || unitDef.tags.includes('ship')) return false;
  const tags = unitDef.tags;
  if (wall && (!tags.includes('archer') || tags.includes('cavalry') || tags.includes('camel') || tags.includes('siege'))) return false;
  for (const tag of carrier.allowedTags) if (tags.includes(tag)) return true;
  return false;
}

export function monkInteraction(unit: EntityRenderState, def: EntityDef, hit: EntityRenderState, target: EntityDef,
  hostile: boolean): 'heal' | 'convert' | undefined {
  if (unit.kind !== 'unit' || unit.id === hit.id || unit.action === 'dead' || hit.action === 'dead') return;
  const monk = def.tags.includes('monk');
  if (!monk && !def.tags.includes('healer')) return;
  if (unit.ownerId === hit.ownerId && hit.kind === 'unit' && hit.hp < hit.maxHp &&
      !target.tags.includes('siege') && !target.tags.includes('ship')) return 'heal';
  if (monk && ((hit.ownerId === GAIA_PLAYER_ID && target.tags.includes('relic')) ||
      (hostile && hit.kind === 'unit' && !target.tags.includes('siege') && !target.tags.includes('king')))) return 'convert';
}

export function isThreateningWildlife(hit: EntityRenderState, def: EntityDef): boolean {
  return hit.ownerId === GAIA_PLAYER_ID && hit.action !== 'dead' &&
    (def.tags.includes('predator') || hit.wildlifeEnraged === true);
}

function playerById(players: readonly PlayerHudState[], id: number): PlayerHudState | undefined {
  for (let i = 0; i < players.length; i++) if (players[i]!.playerId === id) return players[i];
}

function stance(from: PlayerHudState | undefined, to: PlayerHudState | undefined): DiplomaticStance {
  if (!from || !to) return 'neutral';
  return from.diplomacy?.[to.playerId] ?? (from.team === to.team ? 'ally' : 'enemy');
}

function resourceCursor(def: EntityDef): BattlefieldCursorKey {
  if (def.tags.includes('fish')) return 'fish';
  switch (def.resourceNode?.resourceType) {
    case 'wood': return 'chop';
    case 'gold': case 'stone': return 'mine';
    default: return 'gather';
  }
}

/** Pure preview of click intent. It can run on a reused snapshot of the selection. */
export function resolveBattlefieldCursor(ctx: BattlefieldCursorContext): BattlefieldCursorKey {
  if (ctx.pan) return 'pan';
  if (ctx.readOnly) return 'default';
  if (ctx.placementValid !== undefined) return ctx.placementValid ? 'build' : 'invalid';
  if (ctx.order === 'attack_move' || ctx.order === 'attack_ground') return 'attack';
  if (ctx.order === 'set_rally') return 'rally';
  if (ctx.flare) return 'flare';
  const { hit, viewerId, defs } = ctx;
  const target = hit && hit.action !== 'dead' ? defs.get(hit.defId) : undefined;
  const self = hit?.ownerId === viewerId;
  const viewer = playerById(ctx.players, viewerId);
  const owner = hit && hit.ownerId >= 0 ? playerById(ctx.players, hit.ownerId) : undefined;
  const outward = stance(viewer, owner);
  const mutual = self || (outward === 'ally' && stance(owner, viewer) === 'ally');
  const market = target && (hit?.ownerId === GAIA_PLAYER_ID ? target.isTradeWaystation || target.tags.includes('neutral_market')
    : self ? target.buildingAura?.isDomesticTradeHub : mutual && target.tags.includes('market'));

  let unit = false, producer = false, loaded = false, trade = false, board = false, repair = false, escort = false;
  let work: BattlefieldCursorKey | undefined, prayer: BattlefieldCursorKey | undefined;
  for (let i = 0; i < ctx.selected.length; i++) {
    const actor = ctx.selected[i]!;
    if (actor.ownerId !== viewerId || actor.action === 'dead') continue;
    const def = defs.get(actor.defId);
    if (!def) continue;
    if (actor.kind !== 'unit') {
      producer ||= canRallyFrom(actor, def, viewerId);
      continue;
    }
    unit = true;
    loaded ||= isLoadedTransport(actor, def);
    if (!hit || !target) continue;
    if ((hit.constructionProgress ?? 1) >= 1) {
      trade ||= !!market && def.tags.includes('trade');
      escort ||= !!mutual && canEscortCart(actor, def, hit, target);
      repair ||= !!mutual && hit.hp < hit.maxHp && (hit.kind === 'building' || target.tags.includes('siege')) && def.tags.includes('villager');
      board ||= !!self && canBoardCarrier(actor, def, hit, target);
      prayer ??= monkInteraction(actor, def, hit, target, outward === 'enemy');
    }
    const action = economicAction(actor, def, hit, target);
    if (action && !work) work = action === 'gather' ? resourceCursor(target) : action;
  }
  if (ctx.order === 'land_transport') return loaded && ctx.landingValid ? 'land' : 'invalid';
  if (!unit) return producer ? 'rally' : 'default';
  if (loaded && ctx.landingValid && !target?.tags.includes('ship')) return 'land';
  if (!hit || !target) return 'move';
  if (trade) return 'trade';
  if (escort) return 'escort';
  if (repair && ctx.preferRepair) return 'repair';
  if (work === 'deposit' && ctx.preferRepair) return 'deposit';
  if (board) return (hit.garrisonCount ?? 0) < (ctx.capacity ?? target.garrison!.capacity) ||
    (target.tags.includes('wall') && hasAdjacentSeats(ctx, hit)) ? 'garrison' : 'invalid';
  if (repair) return 'repair';
  if (isThreateningWildlife(hit, target)) return 'attack';
  if (work) return work;
  if (prayer) return prayer;
  if (outward === 'enemy' && hit.kind === 'unit') {
    const snapshot = liveSnapshot(ctx);
    const lookup = (entity: EntityRenderState) => snapshot && battlefield
      ? resolvedTacticalDef(entity, snapshot, battlefield.registry) : defs.get(entity.defId);
    if (enemyCountersSelection(lookup(hit) ?? target, ctx.selected, viewerId, lookup)) return 'counterAttack';
  }
  // Explicit attacks on neutral players are allowed, although monks cannot convert them.
  return !self && owner && outward !== 'ally' && (hit.kind === 'unit' || hit.kind === 'building') ? 'attack' : 'move';
}
