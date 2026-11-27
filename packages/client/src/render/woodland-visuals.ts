import type { EntityRenderState, RenderSnapshot } from '@empire/contracts';
import type { EntityVisualNode } from './entity-visual-node.js';
import type { VfxSystem } from './vfx-system.js';

export function syncWoodland(node: EntityVisualNode, entity: EntityRenderState, snapshot: RenderSnapshot,
  players: ReadonlyMap<number, RenderSnapshot['players'][number]>, visible: boolean, fx: VfxSystem): void {
  if (!node.concealed && (!visible || !entity.stealthed)) return;
  const viewer = players.get(snapshot.viewerPlayerId);
  const owner = players.get(entity.ownerId);
  const friendly = !viewer || entity.ownerId === viewer.playerId || !!owner &&
    (viewer.team === owner.team || viewer.diplomacy?.[owner.playerId] === 'ally' && owner.diplomacy?.[viewer.playerId] === 'ally');
  const concealed = visible && entity.kind === 'unit' && friendly && !!entity.stealthed;
  if (concealed === node.concealed) return;
  node.concealed = concealed;
  node.surface.fade(concealed ? .62 : 1);
  if (!concealed && visible && friendly && entity.action === 'attacking') {
    const { x, y, z } = node.root.position;
    fx.spawnOrderPulse(x, y + .075, z, 0xffd279);
  }
}
