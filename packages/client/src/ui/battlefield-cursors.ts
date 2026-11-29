import { GAIA_PLAYER_ID, MILLI_TILE, type DiplomaticStance, type EntityDef, type EntityRenderState, type PlayerHudState, type RenderSnapshot } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { economicAction, isLoadedTransport } from '../app/naval-orders.js';
import { enemyCountersSelection, resolvedTacticalDef, shelterVacancy } from '../app/selection-tactics.js';

// A bright rim against forest, a dark keyline against snow. Each SVG is encoded once.
const brass = 'url(#brass)', steel = 'url(#steel)', jade = 'url(#jade)', ruby = 'url(#ruby)';
const ivory = '#fff0c4', leather = '#975737', amber = '#e6953e';
const gradients = '<defs>' + [
  ['brass', '#fff2b4', '#e6b85b', '#95632b'], ['steel', '#f6fff8', '#accbd1', '#67868d'],
  ['jade', '#c3f4cb', '#68c69a', '#288267'], ['ruby', '#ffb29a', '#df6b59', '#992f39'],
].map(([id, a, b, c]) => `<linearGradient id="${id}" x2=".45" y2="1"><stop stop-color="${a}"/><stop offset=".52" stop-color="${b}"/><stop offset="1" stop-color="${c}"/></linearGradient>`).join('') + '</defs>';
const path = (d: string, fill = brass) => `<path d="${d}" fill="${fill}"/>`;
const line = (d: string, stroke = ivory, width = 1.3) => `<path d="${d}" fill="none" stroke="${stroke}" stroke-width="${width}"/>`;
const circle = (x: number, y: number, r: number, fill: string) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}"/>`;
const nib = path('M1.7 1.4 3.6 13l2.9-4.5 4.8-1.2Z', ivory);
function cursor(body: string, fallback = 'pointer', centered = false): string {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">${gradients}<g stroke="#563e27" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round">${body}</g></svg>`;
  return `url("data:image/svg+xml,${encodeURIComponent(svg)}") ${centered ? '16 16' : '2 2'}, ${fallback}`;
}
const pennant = path('M10 5h3v23l-3 2Z') + path('M13 6q5-4 9 0l7-1-4 5 3 4q-5 2-8-1-3-1-7 1Z', ruby);

export const BATTLEFIELD_CURSORS = Object.freeze({
  default: cursor(path('M2 2 5 25l5-7 5 10 4-2-5-10 9-1Z') + line('M4 5 7 19', ivory), 'default'),
  pan: cursor(path('M8.3 18.5 8 11q.7-2.4 2.5-1.8l1.8 6.1-.7-10q.5-2.7 3-1.8l1.5 10 .4-10q1.2-2.7 3.4-.8l.2 10.6 1.4-8.1q1.7-2.1 3.2.4l-.3 11 2.7-3.7q2.9-1 3 2l-4.4 9.3-3 4.7-9.7.4-2-4.3-6.2-6q-1-3.5 2.3-3.2Z', ivory)
    + path('m11.5 26.5 11.7-.5.2 4-10.9.5Z', leather) + line('m13 18 2.5 1.5 4-.4', '#b7955d'), 'grabbing', true),
  attack: cursor(path('M4 3l6 2 13 17-3 2L6 9Z', steel) + path('m18 23 6-5 2 2-6 5Z') + path('m22 23 3-1 4 5-3 2Z', ruby)
    + path('m29 2-2 8L12 24l-3-3L23 6Z', steel) + path('m6 19 2-2 8 7-2 2Z') + path('m8 22 3 2-5 6-3-3Z', ruby) + line('M24 8 13 19'), 'crosshair', true),
  chop: cursor(nib + path('m6 26 16-19 3 2L10 29Z', leather) + path('m17 8 4-4 4 3-1 3q0 4 6 4l-4 7q-7-2-9-9Z', steel) + line('m26.5 15-1.7 3')),
  mine: cursor(nib + path('m6 27 14-19 3 2L10 30Z', leather) + path('M7 12q9-13 19-5 3 3 4 9-5-6-10-6-7-2-13 2Z', steel)
    + path('m17 10 2-3 4 2-2 3Z') + line('M12 8q5-3 9-2')),
  gather: cursor(nib + path('M9 17q1-11 8-11t9 11h-3q-1-8-6-8t-6 8Z', leather)
    + circle(11, 16, 4, ruby) + circle(18, 13, 4, ruby) + circle(24, 16, 3.8, ruby) + path('m17 10 1-6 5 2Z', jade)
    + path('m5 17 24 .2-4 11H10Z') + line('m12 21 1.8 4m4-4v4m4-4-1 4', '#8c6032')),
  fish: cursor(nib + path('M4 26q7 1 10-2l4-6 3 1-4 7q-6 7-13 2Z', jade)
    + path('m10 25 10-16 2 1-9 17Z', leather) + path('m13 10 1-5 2 4-1 3 3 1 4-9 2 1-4 9 3 1 2-4 4-2-2 7-7 3-5-3Z', steel)),
  build: cursor(nib + path('m7 26 13-17 4 4-13 16Z', leather) + path('m12 8 5-5 4 1 1 3 7 5-4 6-8-6-2 1Z', steel) + line('m23.5 10 3.4 2.8')),
  repair: cursor(nib + path('M27 5q-7-3-10 2-2 3-1 7L6 24q-3 3 0 5 2 2 5 0l10-12q7 0 9-8l-6 3-3-3Z', steel)
    + circle(8.5, 26, 1.5, '#694c30') + line('m13 20 4-5')),
  garrison: cursor(nib + path('M12 7q6 2 10-2l6 3-1 11q-3 7-9 10-5-3-7-9Z', steel)
    + path('M13 10q5 1 10-1l2 1-1 9q-2 5-6 8l-4-4Z', '#45677c')
    + path('M3 17h12v-5l8 7-8 7v-5H3Z')),
  escort: cursor(nib + path('m9 8 9-3 10 3-1 11q-2 6-9 10-8-4-9-11Z', jade)
    + line('m12 17 4 4 8-10', ivory, 2)),
  counterAttack: cursor(path('M16 3 30 27H2Z', amber) + line('M16 11v8', '#573718', 2.8)
    + circle(16, 23, 1.5, '#573718'), 'crosshair', true),
  trade: cursor(nib + path('m13 6 4 2 3-4 5 2-4 6q6 4 8 12 0 6-10 6-12 0-12-6 0-6 8-12Z', amber)
    + path('m14 11 9-.2-.3 3-9 .3Z', leather) + circle(18.5, 21, 4.5, brass) + line('m18 18 1 5', '#8f642f')),
  heal: cursor(nib + path('M14 6h7v8h8v7h-8v8h-7v-8H7v-7h7Z', jade) + line('M16 8v8H9')),
  convert: cursor(nib + path('m9 28 9-18 4 2-10 18Z', leather) + circle(22, 10, 7.4, brass)
    + circle(22, 10, 4.8, '#444e57') + path('m22 3 1.7 5 4 2-4 1.6L22 17l-1.5-5.4-4.6-1.6 4.6-2Z', ivory)),
  rally: cursor(nib + pennant + line('M15 8q3-1 6 .5', ivory) + circle(11.5, 5, 1.9, brass), 'crosshair'),
  land: cursor(nib + circle(18, 8, 3.4, steel) + circle(18, 8, 1.1, '#415366')
    + path('M16 11h4v12q5-1 6-5l-3-1 6-4 1 8-2-1q-2 7-10 10-9-3-12-10l-2 1 1-8 6 4-2 1q2 4 7 5Z', steel) + path('M12 12h12v3H12Z')),
  move: cursor(nib + path('m6 17 12-3-2-6 14 7-8 14-2-7-11 3Z', jade) + line('m10 18 11-3')),
  invalid: cursor(circle(16, 16, 12, ruby) + '<circle cx="16" cy="16" r="7.4" fill="#402f36"/>' + path('m8 7 17 17-2.6 2.6-17-17Z', ruby), 'not-allowed', true),
  flare: cursor(circle(16, 16, 8.4, '#764a35') + circle(16, 16, 5.3, brass) + line('M16 2v8m0 12v8M2 16h8m12 0h8', ivory, 2), 'crosshair', true),
  deposit: cursor(nib + path('m7 18 9-6 10 6-1 10H8Z', leather) + path('m6 17 10-7 12 7-1 3-11-6-9 6Z')
    + path('M15 4h4v5h4l-6 6-6-6h4Z', jade) + line('M12 22h9', '#e8c488')),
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
