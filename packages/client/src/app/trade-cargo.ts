import type { EntityRenderState, ResourceType } from '@empire/contracts';
import { hudIcon } from '../ui/svg-icons.js';
import { getSelectedEntities, registry, sendCommand } from './game-state.js';

const cargoes: ReadonlyArray<[ResourceType, string, number]> = [
  ['gold', '黄金', 100], ['wood', '木材', 100], ['food', '食物', 100], ['stone', '石料', 75],
];

function selectedCarts(selection: readonly EntityRenderState[], playerId: number): EntityRenderState[] {
  return selection.filter(e => e.ownerId === playerId && e.kind === 'unit' && e.action !== 'dead' && registry.getEntity(e.defId).tags.includes('trade'));
}

export function appendTradeCargo(grid: HTMLElement, selection: readonly EntityRenderState[], playerId: number): void {
  const carts = selectedCarts(selection, playerId);
  if (!carts.length) return;
  const group = document.createElement('div');
  group.className = 'cmd-trade-cargo';
  group.setAttribute('role', 'group');
  group.setAttribute('aria-label', '商车运载货物');
  for (const [resource, name, percent] of cargoes) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.dataset.cargo = resource;
    btn.setAttribute('aria-pressed', String(carts.every(cart => (cart.tradeCargoResource ?? 'gold') === resource)));
    btn.setAttribute('aria-label', `运载${name}（${percent}%）`);
    btn.title = `改运${name}，按商路货值的 ${percent}% 结算`;
    btn.innerHTML = `${hudIcon(resource)}<span>${name}</span><small>${percent}%</small>`;
    btn.onclick = () => {
      const entityIds = selectedCarts(getSelectedEntities(), playerId).map(e => e.id);
      if (entityIds.length) sendCommand({ type: 'set_trade_cargo', playerId, entityIds, resource });
    };
    group.append(btn);
  }
  grid.append(group);
}
