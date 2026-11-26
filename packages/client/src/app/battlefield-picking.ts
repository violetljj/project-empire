import type { EntityRenderState } from '@empire/contracts';
import { ACTION_ZH, RESOURCE_ZH, roleName } from './entity-presentation.js';
import { canvas, game, getSelectedEntities, registry } from './game-state.js';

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
  if (!hit) {
    world.setHoveredEntity(null);
    game.currentHoverBadge = null;
    if (!game.attackMoveMode) canvas.style.cursor = 'default';
    return;
  }

  world.setHoveredEntity(hit.id);
  const def = registry.entities.get(hit.defId);
  const sel = getSelectedEntities().filter((e) => e.ownerId === 0);
  const hasVillagerSelected = sel.some((e) => e.defId === 'villager');
  const hasUnitSelected = sel.some((e) => e.kind === 'unit');

  if (hit.kind === 'resource' || (hit.resourceRemaining !== undefined && hit.resourceRemaining > 0)) {
    const rt = def?.resourceNode?.resourceType;
    const rName = rt ? RESOURCE_ZH[rt] ?? rt : '资源';
    const hint = hasVillagerSelected
      ? `剩余 ${hit.resourceRemaining ?? 0} ${rName} · 右键采集`
      : `剩余 ${hit.resourceRemaining ?? 0} ${rName}`;
    game.currentHoverBadge = {
      entityId: hit.id,
      title: def?.displayName ?? hit.defId,
      subtitle: hint,
      accentColor: '#d0c292',
    };
    if (!game.attackMoveMode) canvas.style.cursor = hasVillagerSelected ? 'pointer' : 'default';
  } else if (hit.ownerId === 0 && hit.kind === 'building' && (hit.constructionProgress ?? 1) < 1) {
    const pct = Math.round((hit.constructionProgress ?? 0) * 100);
    game.currentHoverBadge = {
      entityId: hit.id,
      title: `${def?.displayName ?? hit.defId} (${pct}%)`,
      subtitle: hasVillagerSelected ? '右键协助建造' : '建造中',
      accentColor: '#f6e05e',
    };
    if (!game.attackMoveMode) canvas.style.cursor = hasVillagerSelected ? 'pointer' : 'default';
  } else if (hit.ownerId >= 0 && hit.ownerId !== 0) {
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
