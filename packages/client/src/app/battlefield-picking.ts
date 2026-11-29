import { FogState, GAIA_PLAYER_ID, MILLI_TILE, type EntityDef, type EntityRenderState, type PlayerHudState } from '@empire/contracts';
import { Vector3 } from 'three';
import { isTreeResource } from '../render/cultural-scenery.js';
import type { WorldRenderer } from '../render/world-renderer.js';
import {
  BATTLEFIELD_CURSORS, resolveBattlefieldCursor, tacticalHover, type BattlefieldCursorContext, type BattlefieldCursorKey,
} from '../ui/battlefield-cursors.js';
import { stanceToward } from '../ui/diplomacy-modal.js';
import { seatCapacity } from '../ui/garrison-capacity.js';
import { ACTION_ZH, RESOURCE_ZH, roleName } from './entity-presentation.js';
import { canvas, game, registry } from './game-state.js';
import { isLandingGround, isLoadedTransport } from './naval-orders.js';

const sample = new Vector3();
const screenPoint = { x: 0, y: 0 };

// Borrow the exact interpolated render anchor, including foundations and wall-top archers.
// getEntityWorldPosition returns an owned copy. Keep the read-only node lookup confined here.
function visualAnchor(world: WorldRenderer, id: number): Readonly<Vector3> | null {
  const node = world['entityNodes'].get(id);
  if (!node || node.fog.state === FogState.UNEXPLORED) return null;
  return node.root.visible ? node.root.position : node.targetPos;
}

/** Borrowed screen coordinates, consumed immediately by marquee and double-click selection. */
export function projectEntityAnchor(world: WorldRenderer, id: number, rect: DOMRect) {
  const pos = visualAnchor(world, id);
  return pos ? world.cameraRig.projectWorldToScreen(pos, rect, screenPoint) : null;
}

export function pickEntityAtScreen(clientX: number, clientY: number, rect: DOMRect): EntityRenderState | null {
  const { world, latestSnapshot } = game;
  if (!latestSnapshot || !world) return null;
  let best: EntityRenderState | null = null;
  let bestDistance = Infinity;
  const entities = latestSnapshot.entities;
  for (let i = 0; i < entities.length; i++) {
    const e = entities[i]!;
    if (e.action === 'dead' || e.hp <= 0) continue;
    const pos = visualAnchor(world, e.id);
    if (!pos) continue;
    const building = e.kind === 'building';
    const tree = isTreeResource(e.defId);
    const radius = building ? 62 : e.kind === 'resource' ? 38 : 30;
    const n = building || tree ? 2 : 1;
    for (let j = 0; j < n; j++) {
      const height = building ? (j ? 1.5 : 0.6) : tree ? (j ? 1.35 : 0.5) : 0.45;
      sample.set(pos.x, pos.y + height, pos.z);
      world.cameraRig.projectWorldToScreen(sample, rect, screenPoint);
      const dx = screenPoint.x - clientX, dy = screenPoint.y - clientY;
      const distance = dx * dx + dy * dy;
      if (distance < radius * radius && distance < bestDistance) {
        bestDistance = distance;
        best = e;
      }
    }
  }
  return best;
}

const selected: EntityRenderState[] = [];
const landingPoint = { x: 0, y: 0 };
const badge = { entityId: -1, title: '', subtitle: '', accentColor: '' };
let context: BattlefieldCursorContext | undefined;
let lastCursorKey: BattlefieldCursorKey | undefined;
let lastBadgeHit: EntityRenderState | null = null;
let lastBadgePlayers: readonly PlayerHudState[] | undefined;
let lastBadgeKey: BattlefieldCursorKey | undefined;
let lastCapacity: number | undefined;
let lastCanRepair = false;
let lastOrder: BattlefieldCursorContext['order'];

function setCursor(key: BattlefieldCursorKey): void {
  if (key === lastCursorKey) return;
  // The legacy targeting class sets crosshair !important.
  canvas.style.setProperty('cursor', BATTLEFIELD_CURSORS[key], 'important');
  lastCursorKey = key;
}

export function clearHoverFeedback(key: BattlefieldCursorKey = 'default'): void {
  game.world?.setHoveredEntity(null);
  game.currentHoverBadge = null;
  lastBadgeHit = null;
  setCursor(key);
}

function canOfferRepair(ctx: BattlefieldCursorContext, hit: EntityRenderState): boolean {
  if (hit.hp >= hit.maxHp) return false;
  for (const e of ctx.selected) {
    if (e.ownerId === hit.ownerId && e.action !== 'dead' && ctx.defs.get(e.defId)?.tags.includes('villager')) return true;
  }
  return false;
}

function describeHit(ctx: BattlefieldCursorContext, hit: EntityRenderState, key: BattlefieldCursorKey, repair: boolean) {
  const def = ctx.defs.get(hit.defId);
  const self = hit.ownerId === ctx.viewerId;
  const viewer = ctx.players.find(p => p.playerId === ctx.viewerId);
  const owner = ctx.players.find(p => p.playerId === hit.ownerId);
  const stance = viewer && owner ? stanceToward(viewer, owner) : 'neutral';
  const ally = !self && stance === 'ally';
  let subtitle: string, accentColor = ally ? '#67d4c8' : '#80bc9e';
  if (ctx.order === 'set_rally') subtitle = '左键设置集结点';
  else if (key === 'trade') subtitle = '右键建立商路';
  else if (key === 'land') subtitle = ctx.order ? '左键确认登陆点' : '右键抢滩登陆';
  else if (ctx.order === 'land_transport') subtitle = '请选择陆地或浅滩';
  else if (key === 'garrison' || (key === 'invalid' && def?.garrison)) {
    const order = key === 'invalid' ? '已满员' : def?.tags.includes('wall') ? '右键登墙驻守' :
      hit.kind === 'building' ? '右键驻扎' : def?.tags.includes('transport') ? '右键登船' : '右键登车';
    const deposit = ctx.selected.some(e => e.ownerId === hit.ownerId && e.carryType &&
      (e.carryAmount ?? 0) > 0 && def?.dropOffResources?.includes(e.carryType));
    subtitle = `${order} (${hit.garrisonCount ?? 0}/${ctx.capacity ?? def?.garrison?.capacity})` +
      (repair ? ' · Shift+右键修理' : deposit ? ' · Shift+右键卸货' : '');
  } else if (key === 'repair') subtitle = `右键修理 (${hit.hp}/${hit.maxHp})`;
  else if (key === 'heal') subtitle = `右键治疗 (${hit.hp}/${hit.maxHp})`;
  else if (key === 'convert') subtitle = def?.tags.includes('relic') ? '右键拾取圣物' : '右键招降';
  else if (key === 'deposit') subtitle = '右键卸货 · 交付携带资源';
  else if (key === 'attack' && !ctx.order) {
    subtitle = `${hit.ownerId === GAIA_PLAYER_ID ? '猛兽' : '敌方'} (${hit.hp}/${hit.maxHp}) · 右键攻击`;
    accentColor = '#f87171';
  } else if (self && (hit.constructionProgress ?? 1) < 1) {
    subtitle = key === 'build' ? '右键协助建造' : '建造中';
    accentColor = '#f6e05e';
  } else if (def?.resourceNode || hit.kind === 'resource') {
    const res = def?.resourceNode?.resourceType;
    const action = key === 'fish' ? ' · 右键捕鱼' : key === 'chop' || key === 'mine' || key === 'gather' ? ' · 右键采集'
      : def?.tags.includes('deep_fish') ? ' · 需渔船' : '';
    subtitle = `剩余 ${hit.resourceRemaining ?? 0} ${res ? RESOURCE_ZH[res] : '资源'}${action}`;
    accentColor = '#d0c292';
  } else {
    const status = `${roleName(def, hit)} · ${ACTION_ZH[hit.action] ?? hit.action}`;
    if (!self && hit.ownerId !== GAIA_PLAYER_ID && !ally) {
      subtitle = (stance === 'enemy' ? '敌方 · ' : '中立 · ') + status;
      accentColor = stance === 'enemy' ? '#f87171' : '#c4d0b0';
    } else {
      subtitle = status;
      if (!ally) accentColor = '#d4bc86';
    }
  }
  return tacticalHover(ctx, hit, key, { subtitle: (ally ? '盟友 · ' : '') + subtitle, accentColor,
    cursor: key === 'attack' ? 'crosshair' : key === 'invalid' || key === 'default' ? 'default' : 'pointer' });
}

export function contextualHover(hit: EntityRenderState, selection: readonly EntityRenderState[],
  players: readonly PlayerHudState[], viewerId: number, defs: ReadonlyMap<string, EntityDef>, capacity?: number) {
  const ctx = { hit, selected: selection, players, viewerId, defs, capacity };
  const key = resolveBattlefieldCursor(ctx);
  return describeHit(ctx, hit, key, key === 'garrison' && canOfferRepair(ctx, hit));
}

// The input frame consumes the latest pointer sample once (also when the camera moves under a still mouse).
export function updateHoverFeedback(x: number, y: number, rect: DOMRect, shift = false, placementValid?: boolean): void {
  const { world, latestSnapshot: snapshot } = game;
  if (!world || !snapshot) { clearHoverFeedback(); return; }
  if (game.pendingBuildDefId) { clearHoverFeedback(placementValid ? 'build' : 'invalid'); return; }
  const ctx = context ??= { hit: null, selected, players: snapshot.players, defs: registry.entities, viewerId: snapshot.viewerPlayerId };
  ctx.hit = pickEntityAtScreen(x, y, rect);
  ctx.players = snapshot.players;
  ctx.viewerId = snapshot.viewerPlayerId;
  ctx.defs = registry.entities;
  ctx.readOnly = game.readOnly || game.matchEnded || game.localPlayerId !== ctx.viewerId;
  ctx.order = game.attackOrder;
  ctx.flare = game.flareMode;
  ctx.preferRepair = shift;
  ctx.capacity = ctx.hit && registry.getEntity(ctx.hit.defId).garrison ? seatCapacity(ctx.hit) : undefined;
  ctx.landingValid = undefined;

  let count = 0, transport = false;
  if (!ctx.readOnly && game.selectedIds.size) {
    for (let i = 0; i < snapshot.entities.length; i++) {
      const e = snapshot.entities[i]!;
      if (!game.selectedIds.has(e.id) || e.ownerId !== ctx.viewerId) continue;
      selected[count++] = e;
      if (e.garrisonCount && isLoadedTransport(e, registry.getEntity(e.defId))) transport = true;
    }
  }
  selected.length = count;
  if (transport && (!ctx.order || ctx.order === 'land_transport')) {
    const explicit = ctx.order === 'land_transport';
    const point = explicit ? null : ctx.hit;
    if (point) ctx.landingValid = isLandingGround(game.currentMap, point);
    else {
      const surface = world.cameraRig.screenToWorld(x, y, rect);
      if (surface) {
        landingPoint.x = Math.round(surface.x * MILLI_TILE);
        landingPoint.y = Math.round(surface.z * MILLI_TILE);
        ctx.landingValid = isLandingGround(game.currentMap, landingPoint, explicit);
      }
    }
  }
  const key = resolveBattlefieldCursor(ctx);
  setCursor(key);
  const hit = ctx.hit;
  world.setHoveredEntity(hit?.id ?? null);
  if (!hit) { lastBadgeHit = null; game.currentHoverBadge = null; return; }
  const repair = (key === 'garrison' || key === 'invalid') && canOfferRepair(ctx, hit);
  if (lastBadgeHit !== hit || lastBadgePlayers !== ctx.players || lastBadgeKey !== key ||
      lastCapacity !== ctx.capacity || lastCanRepair !== repair || lastOrder !== ctx.order || !game.currentHoverBadge) {
    const desc = describeHit(ctx, hit, key, repair);
    const title = registry.getEntity(hit.defId).displayName;
    badge.entityId = hit.id;
    badge.title = (hit.constructionProgress ?? 1) < 1 ? `${title} (${Math.round(hit.constructionProgress! * 100)}%)` : title;
    badge.subtitle = desc.subtitle;
    badge.accentColor = desc.accentColor;
    game.currentHoverBadge = badge;
    lastBadgeHit = hit;
    lastBadgePlayers = ctx.players;
    lastBadgeKey = key;
    lastCapacity = ctx.capacity;
    lastCanRepair = repair;
    lastOrder = ctx.order;
  }
}

export function selectAllVisibleOfType(defId: string, ownerId: number, rect: DOMRect, append = false): void {
  const { world, latestSnapshot } = game;
  if (!latestSnapshot || !world) return;
  if (!append) game.selectedIds.clear();
  for (const e of latestSnapshot.entities) {
    if (e.ownerId !== ownerId || e.defId !== defId || e.action === 'dead' || e.hp <= 0) continue;
    const p = projectEntityAnchor(world, e.id, rect);
    if (p && p.x >= rect.left && p.x < rect.left + rect.width && p.y >= rect.top && p.y < rect.top + rect.height) {
      game.selectedIds.add(e.id);
    }
  }
}
