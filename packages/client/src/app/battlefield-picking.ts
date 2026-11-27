import type { EntityRenderState } from '@empire/contracts';
import { ACTION_ZH, RESOURCE_ZH, roleName } from './entity-presentation.js';
import { canvas, game, getSelectedEntities, registry } from './game-state.js';
import { economicAction, isLandingGround, isLoadedTransport } from './naval-orders.js';

export function pickEntityAtScreen(clientX: number, clientY: number): EntityRenderState | null {
  const { world, latestSnapshot } = game;
  if (!latestSnapshot || !world) return null;
  const rect = canvas.getBoundingClientRect();
  let best: EntityRenderState | null = null;
  let bestDistPx = 64;

  for (const e of latestSnapshot.entities) {
    const pos = world.getEntityWorldPosition(e.id);
    if (!pos) continue;

    const sampleHeights =
      e.kind === 'building'
        ? [0.6, 1.5]
        : e.defId.includes('tree')
          ? [0.5, 1.35]
          : [0.45];

    const hitRadius = e.kind === 'building' ? 62 : e.kind === 'resource' ? 38 : 30;
    for (const hOff of sampleHeights) {
      const p = pos.clone();
      p.y += hOff;
      const sp = world.cameraRig.projectWorldToScreen(p, rect);
      const d = Math.hypot(sp.x - clientX, sp.y - clientY);
      if (d < hitRadius && d < bestDistPx) {
        bestDistPx = d;
        best = e;
      }
    }
  }
  return best;
}

export function updateHoverFeedback(clientX: number, clientY: number, modalOpen: boolean): void {
  const { world, latestSnapshot } = game;
  if (!world || !latestSnapshot || modalOpen || game.pendingBuildDefId) {
    world?.setHoveredEntity(null);
    game.currentHoverBadge = null;
    if (!game.attackMoveMode) canvas.style.cursor = 'default';
    return;
  }

  const hit = pickEntityAtScreen(clientX, clientY);
  const sel = game.selectedIds.size ? getSelectedEntities().filter(e => e.ownerId === latestSnapshot.viewerPlayerId) : [];
  const hasTransport = sel.some(e => isLoadedTransport(e, registry.getEntity(e.defId)));
  const choosingBeach = game.attackOrder === 'land_transport';
  if (hasTransport && (choosingBeach || !game.attackOrder)) {
    const point = hit && !choosingBeach ? hit : world.cameraRig.screenToMilli(clientX, clientY, canvas.getBoundingClientRect());
    const canLand = point && (!hit || choosingBeach || !registry.getEntity(hit.defId).tags.includes('ship')) &&
      isLandingGround(game.currentMap, point, choosingBeach);
    if (canLand || choosingBeach) {
      world.setHoveredEntity(hit?.id ?? null);
      game.currentHoverBadge = hit ? { entityId: hit.id, title: registry.getEntity(hit.defId).displayName,
        subtitle: canLand ? (choosingBeach ? '左键确认登陆点' : '右键抢滩登陆') : '请选择陆地或浅滩', accentColor: '#82d1c9' } : null;
      canvas.style.cursor = canLand ? 'crosshair' : 'not-allowed';
      return;
    }
  }
  if (!hit) {
    world.setHoveredEntity(null);
    game.currentHoverBadge = null;
    if (!game.attackMoveMode) canvas.style.cursor = 'default';
    return;
  }

  world.setHoveredEntity(hit.id);
  const def = registry.entities.get(hit.defId);
  const hasVillagerSelected = sel.some(e => registry.getEntity(e.defId).tags.includes('villager'));
  const hasUnitSelected = sel.some((e) => e.kind === 'unit');

  if (def?.tags.includes('dock') && hit.ownerId === latestSnapshot.viewerPlayerId && (hit.constructionProgress ?? 1) >= 1 &&
      sel.some(e => economicAction(e, registry.getEntity(e.defId), hit, def) === 'deposit')) {
    game.currentHoverBadge = { entityId: hit.id, title: def.displayName, subtitle: '右键卸货 · 交付携带食物', accentColor: '#80bc9e' };
    if (!game.attackOrder) canvas.style.cursor = 'pointer';
  } else if (hit.kind === 'resource' || (hit.resourceRemaining !== undefined && hit.resourceRemaining > 0)) {
    const rt = def?.resourceNode?.resourceType;
    const rName = rt ? RESOURCE_ZH[rt] ?? rt : '资源';
    const gather = def && sel.some(e => economicAction(e, registry.getEntity(e.defId), hit, def) === 'gather');
    const hint = `剩余 ${hit.resourceRemaining ?? 0} ${rName}` + (gather ? (def.tags.includes('fish') ? ' · 右键捕鱼' : ' · 右键采集') :
      def?.tags.includes('deep_fish') ? ' · 需渔船' : '');
    game.currentHoverBadge = {
      entityId: hit.id,
      title: def?.displayName ?? hit.defId,
      subtitle: hint,
      accentColor: '#d0c292',
    };
    if (!game.attackOrder) canvas.style.cursor = gather ? 'pointer' : 'default';
  } else if (hit.ownerId === game.localPlayerId && hit.kind === 'building' && (hit.constructionProgress ?? 1) < 1) {
    const pct = Math.round((hit.constructionProgress ?? 0) * 100);
    game.currentHoverBadge = {
      entityId: hit.id,
      title: `${def?.displayName ?? hit.defId} (${pct}%)`,
      subtitle: hasVillagerSelected ? '右键协助建造' : '建造中',
      accentColor: '#f6e05e',
    };
    if (!game.attackMoveMode) canvas.style.cursor = hasVillagerSelected ? 'pointer' : 'default';
  } else if (hit.ownerId >= 0 && hit.ownerId !== game.localPlayerId) {
    game.currentHoverBadge = {
      entityId: hit.id,
      title: def?.displayName ?? hit.defId,
      subtitle: hasUnitSelected ? `敌方 (${hit.hp}/${hit.maxHp}) · 右键攻击` : `敌方 (${hit.hp}/${hit.maxHp})`,
      accentColor: '#f87171',
    };
    if (!game.attackMoveMode) canvas.style.cursor = hasUnitSelected ? 'crosshair' : 'default';
  } else {
    game.currentHoverBadge = {
      entityId: hit.id,
      title: def?.displayName ?? hit.defId,
      subtitle: `${roleName(def, hit)} · ${ACTION_ZH[hit.action] ?? hit.action}`,
      accentColor: '#d4bc86',
    };
    if (!game.attackMoveMode) canvas.style.cursor = 'pointer';
  }
}

export function selectAllVisibleOfType(defId: string, ownerId: number): void {
  const { world, latestSnapshot } = game;
  if (!latestSnapshot || !world) return;
  const rect = canvas.getBoundingClientRect();
  game.selectedIds.clear();
  for (const e of latestSnapshot.entities) {
    if (e.ownerId !== ownerId || e.defId !== defId) continue;
    const pos = world.getEntityWorldPosition(e.id);
    if (!pos) continue;
    const sp = world.cameraRig.projectWorldToScreen(pos, rect);
    if (document.elementFromPoint(sp.x, sp.y) === canvas) {
      game.selectedIds.add(e.id);
    }
  }
}
