import { MILLI_TILE, ResourceTypeSchema, type PlayerHudState, type ResourceType } from '@empire/contracts';
import { RESOURCE_ZH } from './entity-presentation.js';
import { game, playSelectionSound, registry, setAttackOrder, setFlareMode } from './game-state.js';

const counters = new Map<ResourceType, HTMLButtonElement>();

function selectGatherer(resource: ResourceType): boolean {
  const { world, latestSnapshot } = game;
  if (!world || !latestSnapshot) return false;
  const byId = new Map(latestSnapshot.entities.map(e => [e.id, e]));
  const workers = latestSnapshot.entities.filter(e => {
    if (e.ownerId !== latestSnapshot.viewerPlayerId || !registry.entities.get(e.defId)?.gatherer) return false;
    if (e.action === 'returning') return e.carryType === resource;
    if ((e.action !== 'gathering' && e.action !== 'moving') || e.interactTargetId === undefined) return false;
    const site = byId.get(e.interactTargetId);
    return site && (site.resourceRemaining ?? 0) > 0 && registry.entities.get(site.defId)?.resourceNode?.resourceType === resource;
  });
  if (!workers.length) return false;
  const current = workers.findIndex(e => game.selectedIds.size === 1 && game.selectedIds.has(e.id));
  const next = workers[(current + 1) % workers.length]!;
  game.selectedIds.clear();
  game.selectedIds.add(next.id);
  if (game.pendingBuildDefId) {
    game.pendingBuildDefId = null;
    world.updateBuildGhost(0, 0, 1, 1, false);
  }
  if (game.flareMode) setFlareMode(false);
  if (game.attackOrder) setAttackOrder(null);
  world.cameraRig.focusOnTile(next.x / MILLI_TILE, next.y / MILLI_TILE);
  playSelectionSound(next);
  return true;
}

export function mountGathererCounts(onSelect: () => void): void {
  for (const resource of ResourceTypeSchema.options) {
    const counter = document.createElement('button');
    counter.type = 'button';
    counter.className = 'gatherer-count is-zero';
    counter.dataset.resource = resource;
    counter.dataset.tipTitle = `${RESOURCE_ZH[resource]}采集者`;
    counter.dataset.tip = `点击轮选正在采集${RESOURCE_ZH[resource]}的村民`;
    counter.textContent = '0';
    counter.disabled = true;
    counter.addEventListener('click', () => { if (selectGatherer(resource)) onSelect(); });
    counter.addEventListener('keydown', ev => { if (ev.code === 'Space') ev.stopPropagation(); });
    document.getElementById('res-' + resource)!.after(counter);
    counters.set(resource, counter);
  }
}

export function updateGathererCounts(player?: PlayerHudState): void {
  for (const [resource, counter] of counters) {
    const count = player?.gatherersByResource?.[resource] ?? 0;
    if (counter.textContent === String(count) && counter.hasAttribute('aria-label')) continue;
    counter.textContent = String(count);
    counter.disabled = count === 0;
    counter.classList.toggle('is-zero', count === 0);
    counter.dataset.tipMeta = `当前 ${count} 人`;
    counter.setAttribute('aria-label', `${RESOURCE_ZH[resource]}采集者 ${count} 人，点击轮选`);
  }
}
