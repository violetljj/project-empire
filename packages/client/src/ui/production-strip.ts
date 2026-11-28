import type { EntityRenderState, ProductionQueueItemView, RenderSnapshot } from '@empire/contracts';
import { registry } from '../app/game-state.js';
import { bindProductionIconFallback, productionIconMarkup, productionName, resolveProductionIcon } from './production-icon.js';
import { cancelLastProduction } from './queue-cancel.js';
import './production-strip.css';

type WorkKind = ProductionQueueItemView['kind'] | 'turret';
type Work = {
  kind: WorkKind;
  id: string;
  building: EntityRenderState;
  count: number;
  // Waiting entries sort behind an active job even on its first tick.
  progress: number;
};

const labels: Record<WorkKind, string> = { unit: '训练', tech: '研发', age: '晋升', turret: '安装' };

/** Landmark construction and turret installation run beside the cancellable training queue. */
type BuildingProject = { kind: 'age' | 'turret'; id: string; progress: number };
export function buildingProjects(building: EntityRenderState): BuildingProject[] {
  const projects: BuildingProject[] = [];
  if (building.landmarkAgeTarget && building.constructionProgress !== undefined && building.constructionProgress < 1) {
    projects.push({ kind: 'age', id: building.landmarkAgeTarget, progress: building.constructionProgress });
  }
  if (building.pendingTurretUpgrade) {
    projects.push({ kind: 'turret', id: building.pendingTurretUpgrade, progress: building.turretUpgradeProgress ?? 0 });
  }
  return projects;
}

export function collectProduction(entities: readonly EntityRenderState[], owner: number): Map<string, Work> {
  const work = new Map<string, Work>();
  const add = (building: EntityRenderState, kind: WorkKind, id: string, progress: number) => {
    const key = `${kind}/${id}`;
    const item = work.get(key);
    if (!item) {
      work.set(key, { kind, id, building, count: 1, progress });
      return;
    }
    item.count++;
    if (progress > item.progress) {
      item.progress = progress;
      item.building = building;
    }
  };
  for (const building of entities) {
    if (building.kind !== 'building' || building.ownerId !== owner || building.action === 'dead') continue;
    const queue = building.productionQueue;
    if (queue) {
      for (let i = 0; i < queue.length; i++) {
        const order = queue[i]!;
        add(building, order.kind, order.id, i === 0 ? order.progressTicks / order.totalTicks : -1);
      }
    }
    if (building.landmarkAgeTarget || building.pendingTurretUpgrade) {
      for (const job of buildingProjects(building)) add(building, job.kind, job.id, job.progress);
    }
  }
  return work;
}

type StripButton = {
  button: HTMLButtonElement;
  emblem: HTMLElement;
  count: HTMLElement;
  portraitKey?: string;
};

export class ProductionStrip {
  private readonly root = document.createElement('aside');
  private readonly buttons = new Map<string, StripButton>();
  private previous: RenderSnapshot | null = null;
  private refreshedAt = -Infinity;

  constructor(onFocus: (buildingId: number) => void) {
    const slot = document.createElement('div');
    slot.className = 'production-strip-slot';
    this.root.id = 'production-strip';
    this.root.setAttribute('aria-label', '全局生产与研发队列');
    bindProductionIconFallback(this.root);
    this.root.hidden = true;
    slot.append(this.root);
    document.getElementById('hud')!.append(slot);
    this.root.addEventListener('contextmenu', event => {
      const button = (event.target as Element).closest<HTMLButtonElement>('button[data-building-id]');
      const kind = button?.dataset.kind;
      if (!button?.dataset.productId || (kind !== 'tech' && kind !== 'unit' && kind !== 'age')) return;
      event.preventDefault();
      cancelLastProduction(kind, button.dataset.productId);
    });
    this.root.addEventListener('click', (event) => {
      const button = (event.target as Element).closest<HTMLButtonElement>('button[data-building-id]');
      if (button) onFocus(Number(button.dataset.buildingId));
    });
  }

  sync(snapshot: RenderSnapshot | null): void {
    if (!snapshot || snapshot.viewerPlayerId < 0) {
      if (this.previous) {
        this.root.hidden = true;
        this.root.replaceChildren();
        this.buttons.clear();
        this.previous = null;
      }
      return;
    }
    const now = performance.now();
    if (this.previous === snapshot || (this.previous?.viewerPlayerId === snapshot.viewerPlayerId &&
      snapshot.tick >= this.previous.tick && now - this.refreshedAt < 250)) return;
    this.previous = snapshot;
    this.refreshedAt = now;
    const work = collectProduction(snapshot.entities, snapshot.viewerPlayerId);
    for (const [key, row] of this.buttons) {
      if (work.has(key)) continue;
      row.button.remove();
      this.buttons.delete(key);
    }
    for (const [key, item] of work) {
      let row = this.buttons.get(key);
      if (!row) {
        const button = document.createElement('button');
        button.type = 'button';
        button.dataset.kind = item.kind;
        button.dataset.productId = item.id;
        const emblem = document.createElement('span');
        emblem.className = 'work-emblem';
        const count = document.createElement('small');
        button.append(emblem, count);
        this.root.append(button);
        row = { button, emblem, count };
        this.buttons.set(key, row);
      }
      this.updateButton(row, item);
    }
    this.root.hidden = work.size === 0;
  }

  private updateButton(row: StripButton, item: Work): void {
    const { button, emblem, count } = row;
    const { kind, building, progress } = item;
    const icon = resolveProductionIcon(item, building.archStyle, building.age);
    const portraitKey = `${icon.glyph}/${icon.url ?? ''}`;
    if (row.portraitKey !== portraitKey) {
      row.portraitKey = portraitKey;
      emblem.innerHTML = productionIconMarkup(icon);
    }
    const pct = Math.min(100, Math.round(progress * 100));
    const state = progress < 0 ? '排队中' : `${pct}%`;
    const quantity = item.count > 1 ? `×${item.count}` : '';
    const host = registry.entities.get(building.defId)?.displayName ?? building.defId;
    const name = productionName(item);
    const label = `${labels[kind]}·${name} ${quantity}（${state}）\n定位${host}`;
    if (count.textContent !== quantity) count.textContent = quantity;
    const tipTitle = `${labels[kind]} · ${name}${quantity ? ' ' + quantity : ''}`;
    if (button.dataset.tipMeta !== state || button.dataset.tipTitle !== tipTitle || button.dataset.buildingId !== String(building.id)) {
      button.dataset.tipTitle = tipTitle;
      button.dataset.tipMeta = state;
      button.dataset.tip = `点击定位${host}` + (kind === 'turret' || !building.productionQueue?.some(q => q.kind === kind && q.id === item.id) ? '' : ' · 右键取消队尾同类订单');
      button.setAttribute('aria-label', label);
    }
    const mark = `${Math.max(0, pct)}%`;
    if (button.style.getPropertyValue('--work-progress') !== mark) button.style.setProperty('--work-progress', mark);
    if (button.dataset.buildingId !== String(building.id)) button.dataset.buildingId = String(building.id);
  }
}
