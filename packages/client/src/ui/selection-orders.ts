import type { EntityRenderState } from '@empire/contracts';
import { game, registry, sendCommand, showToast, sound } from '../app/game-state.js';
import { seatCapacity } from './garrison-capacity.js';
import { canBoardCarrier } from './battlefield-cursors.js';
import type { CommandButton } from '../app/command-card.js';

export function sendVillagersToShelter(selection: EntityRenderState[]): void {
  const snapshot = game.latestSnapshot;
  if (!snapshot || game.readOnly || game.matchEnded || snapshot.viewerPlayerId !== game.localPlayerId) return;
  const hosts = snapshot.entities.filter(e => e.kind === 'building' && e.ownerId === game.localPlayerId && registry.getEntity(e.defId).garrison);
  const groups = new Map<EntityRenderState, number[]>();
  for (const unit of selection) {
    const def = registry.getEntity(unit.defId);
    if (!def.tags.includes('villager')) continue;
    let nearest: EntityRenderState | undefined, distance = Infinity;
    for (const host of hosts) {
      const building = registry.getEntity(host.defId);
      const capacity = seatCapacity(host);
      if ((host.garrisonCount ?? 0) + (groups.get(host)?.length ?? 0) >= capacity || !canBoardCarrier(unit, def, host, building)) continue;
      const d = (unit.x - host.x) ** 2 + (unit.y - host.y) ** 2;
      if (d < distance || (d === distance && host.id < nearest!.id)) { nearest = host; distance = d; }
    }
    if (!nearest) continue;
    const ids = groups.get(nearest);
    if (ids) ids.push(unit.id);
    else groups.set(nearest, [unit.id]);
  }
  if (!groups.size) { sound.playError(); showToast('没有可接纳村民的己方建筑', 'warn'); return; }
  for (const [host, entityIds] of groups) sendCommand({ type: 'garrison', playerId: game.localPlayerId, buildingId: host.id, entityIds });
}

let armedKey = '';
let expiry: ReturnType<typeof setTimeout> | undefined;

export function disarmRemoval(): void {
  clearTimeout(expiry);
  expiry = undefined;
  armedKey = '';
}

export function removalKey(selection: EntityRenderState[]): string {
  if (!selection.length || game.readOnly || game.matchEnded) return '';
  const kind = selection[0]!.kind;
  if (kind !== 'unit' && kind !== 'building') return '';
  if (selection.some(e => e.kind !== kind || e.ownerId !== game.localPlayerId || e.action === 'dead' || e.hp <= 0 ||
    registry.getEntity(e.defId).tags.includes('king'))) return '';
  return selection.map(e => e.id).sort((a, b) => a - b).join(',');
}

export function removalArmed(key: string): boolean {
  if (armedKey && armedKey !== key) disarmRemoval();
  return !!key && key === armedKey;
}

export function removalCard(selection: EntityRenderState[], key: string, refresh: () => void): CommandButton {
  const building = selection[0]!.kind === 'building';
  const action = building ? '拆毁' : '遣散';
  const incomplete = building && selection.some(e => (e.constructionProgress ?? 1) < 1);
  const armed = removalArmed(key);
  return {
    id: building ? 'demolish-building' : 'dismiss-units',
    title: armed ? '确认' + action : building ? (incomplete ? '取消 / 拆毁' : '拆毁建筑') : '遣散单位',
    explicitKey: 'Del', active: armed, status: armed ? '再次确认' : incomplete ? '退未建资源' : '需确认',
    costHtml: building ? '再次确认后拆除所选建筑，未完工建筑返还未建部分资源。' : '再次确认后遣散所选单位，释放其占用的人口。',
    fallbackIconKey: 'stop',
    onClick: () => {
      if (armedKey === key) {
        disarmRemoval();
        sendCommand({ type: 'delete_entity', playerId: game.localPlayerId, entityIds: selection.map(e => e.id) });
        game.selectedIds.clear();
        showToast('已' + action + (building ? '建筑' : '单位'));
      } else {
        disarmRemoval();
        armedKey = key;
        expiry = setTimeout(() => { disarmRemoval(); refresh(); }, 3500);
        showToast('3.5 秒内再次点击「确认' + action + '」或按 Del', 'warn');
      }
      refresh();
    },
  };
}
