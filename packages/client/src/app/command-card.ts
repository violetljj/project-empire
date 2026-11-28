import type { PlayerHudState, ResourceBundle } from '@empire/contracts';
import { hudIcon, type HudIconKey } from '../ui/svg-icons.js';
import { productionIconMarkup, resolveProductionIcon, type ProductionSubject } from '../ui/production-icon.js';

export interface CommandButton {
  id?: string;
  group?: string;
  title: string;
  shortTitle?: string;
  costHtml: string;
  costLabel?: string;
  trainingNote?: string;
  onClick: (shiftKey?: boolean) => void;
  onCancel?: () => void;
  tooltipHtml?: string;
  active?: boolean;
  affordable?: boolean;
  disabled?: boolean;
  unique?: boolean;
  specialization?: boolean;
  reason?: string;
  status?: string;
  requiredAge?: string;
  explicitKey?: string;
  subject?: ProductionSubject;
  fallbackIconKey?: HudIconKey;
  /** Combined queue count when several producers are selected together. */
  badge?: number;
}
export function canAfford(res: ResourceBundle, cost?: ResourceBundle): boolean {
  if (!cost) return true;
  return (
    res.food >= cost.food &&
    res.wood >= cost.wood &&
    res.gold >= cost.gold &&
    res.stone >= cost.stone
  );
}

export const COST_GLYPHS = [['food', '食'], ['wood', '木'], ['gold', '金'], ['stone', '石']] as const;

export function formatCostHtml(cost: ResourceBundle | undefined, res: ResourceBundle): string {
  if (!cost) return '';
  const resources = COST_GLYPHS.filter(([kind]) => cost[kind] > 0);
  const parts = resources.map(([kind, glyph]) => {
    const value = cost[kind];
    const amount = resources.length >= 3 && value % 1000 === 0
      ? `<span class="cost-full">${value}</span><span class="cost-short">${value / 1000}k</span>`
      : String(value);
    const short = value - res[kind];
    return `<span class="cost-item${short > 0 ? ' lack' : ''}" data-resource="${kind}"${short > 0 ? ` data-short="${short}"` : ''}>${amount}<i class="r-${kind}">${glyph}</i></span>`;
  });
  return parts.length ? `<span class="cmd-cost">${parts.join('')}</span>` : '';
}

type HotkeyMap = Map<string, (shift?: boolean) => void>;
interface Tile {
  button: HTMLButtonElement;
  title: HTMLElement;
  footer: HTMLElement;
  badge: HTMLElement;
  data: CommandButton;
  shortcut?: string;
  footerHtml?: string;
  tip?: string;
  run: (shift?: boolean) => void;
}

const tiles: Tile[] = [];
let structureKey = '';
let hovered: Tile | undefined;
const tooltip = document.getElementById('cmd-tooltip')!;
const shortcutPool = [...'QWERADFGZXCV'];

function setTip(tile: Tile): void {
  const data = tile.data;
  const cost = data.affordable !== undefined
    ? '<div class="tip-cost"><span>' + (data.costLabel ?? '花费') + '</span>' + data.costHtml + '</div>'
    : '<div class="tip-desc">' + data.costHtml + '</div>';
  const state = data.reason ?? (data.requiredAge ? data.requiredAge + '解锁' : data.status);
  const keyHint = tile.shortcut && !tile.button.disabled ? '<kbd class="cmd-tip-key">' + tile.shortcut + '</kbd>' : '';
  const html = keyHint + (data.tooltipHtml ?? '<strong>' + data.title + '</strong>') +
    (data.onCancel ? '<div class="tip-desc">右键取消队尾同类订单</div>' : '') +
    (state ? '<div class="tip-desc">' + state + '</div>' : '') + (data.costHtml ? cost : '');
  if (hovered === tile && tile.tip === html) return;
  hovered = tile;
  tile.tip = html;
  tooltip.innerHTML = html;
  tooltip.classList.remove('hidden');
  const bounds = tooltip.getBoundingClientRect();
  tooltip.style.left = Math.max(8, Math.min(window.innerWidth - bounds.width - 8, tile.button.getBoundingClientRect().left)) + 'px';
  tooltip.style.top = Math.max(8, document.getElementById('orders-dock')!.getBoundingClientRect().top - bounds.height - 7) + 'px';
}

function hideTip(): void {
  hovered = undefined;
  tooltip.classList.add('hidden');
}

export function clearCommandTiles(): void {
  tiles.length = 0;
  structureKey = '';
  hideTip();
}

function makeTile(data: CommandButton, player: PlayerHudState): Tile {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'cmd-btn';
  button.classList.toggle('cmd-unique', !!data.unique);
  button.classList.toggle('is-locked', !!data.requiredAge);
  const icon = data.subject
    ? productionIconMarkup(resolveProductionIcon(data.subject, player.archStyle, player.age), 'cmd-icon')
    : hudIcon(data.fallbackIconKey ?? 'research');
  if (data.subject) {
    button.dataset.productKind = data.subject.kind;
    button.dataset.productId = data.subject.id;
  }
  button.innerHTML = (data.specialization ? '<span class="cmd-specialization">专精</span>' : '') +
    (data.requiredAge ? '<span class="cmd-lock-seal" aria-hidden="true"></span>' : '') +
    '<span class="cmd-btn-badge" hidden></span><span class="cmd-icon-frame">' + icon + '</span>' +
    '<span class="cmd-btn-title"></span><span class="cmd-btn-cost"></span>';
  const tile: Tile = {
    button, data,
    title: button.querySelector('.cmd-btn-title')!,
    footer: button.querySelector('.cmd-btn-cost')!,
    badge: button.querySelector('.cmd-btn-badge')!,
    run: shift => {
      if (button.disabled) return;
      button.classList.remove('flash');
      void button.offsetWidth;
      button.classList.add('flash');
      tile.data.onClick(shift);
    },
  };
  button.addEventListener('click', ev => { if (!button.disabled) tile.data.onClick(ev.shiftKey); });
  button.addEventListener('contextmenu', ev => {
    if (!tile.data.onCancel) return;
    ev.preventDefault();
    tile.data.onCancel();
  });
  for (const name of ['mouseenter', 'focus']) button.addEventListener(name, () => setTip(tile));
  for (const name of ['mouseleave', 'blur']) button.addEventListener(name, () => { if (hovered === tile) hideTip(); });
  return tile;
}

function patchCommandTile(tile: Tile, data: CommandButton, key?: string): void {
  tile.data = data;
  const btn = tile.button;
  btn.disabled = !!data.disabled;
  btn.classList.toggle('cant-afford', data.affordable === false);
  btn.classList.toggle('active', !!data.active);
  if (data.active !== undefined) btn.setAttribute('aria-pressed', String(data.active));
  else btn.removeAttribute('aria-pressed');
  if (key && !btn.disabled) btn.setAttribute('aria-keyshortcuts', key);
  else btn.removeAttribute('aria-keyshortcuts');
  tile.shortcut = key;
  tile.badge.hidden = !data.badge;
  if (data.badge && tile.badge.textContent !== String(data.badge)) tile.badge.textContent = String(data.badge);
  const label = data.shortTitle ?? data.title.replace(/^(训练 |研发 |升至)/, '');
  if (tile.title.textContent !== label) tile.title.textContent = label;
  btn.setAttribute('aria-label', [data.title, data.unique && '文明专属',
  data.specialization && '二选一专精', data.reason ?? data.status ?? (data.requiredAge && data.requiredAge + '解锁')].filter(Boolean).join(' · '));
  const footer = data.requiredAge ? '<span class="cmd-age-label">' + data.requiredAge + '</span>' :
    data.status ? '<span class="cmd-status-label">' + data.status + '</span>' : data.affordable !== undefined ? data.costHtml : '';
  const footerHtml = footer + (data.trainingNote ? '<small class="cmd-training-note">' + data.trainingNote + '</small>' : '');
  if (tile.footerHtml !== footerHtml) {
    tile.footer.innerHTML = footerHtml;
    tile.footer.hidden = !footer;
    tile.footerHtml = footerHtml;
  }
  if (hovered === tile) setTip(tile);
}

function syncTacticalTabs(grid: HTMLElement, groups: string[]): void {
  const tabs = document.getElementById('tactical-tabs')!;
  tabs.replaceChildren();
  tabs.hidden = groups.length < 2;
  if (tabs.hidden) {
    delete tabs.dataset.group;
    return;
  }
  const activate = (group: string) => {
    tabs.dataset.group = group;
    for (const button of tabs.querySelectorAll('button')) button.setAttribute('aria-pressed', String(button.textContent === group));
    for (const tile of tiles) tile.button.classList.toggle('other-tactical-group', (tile.data.group ?? '行动指令') !== group);
    grid.scrollTop = 0;
  };
  for (const group of groups) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = group;
    button.setAttribute('aria-controls', 'command-grid');
    button.addEventListener('click', () => activate(group));
    tabs.appendChild(button);
  }
  activate(groups.find(group => group === tabs.dataset.group) ?? groups[0]!);
}

export function syncCommandStates(grid: HTMLElement, cards: CommandButton[], player: PlayerHudState,
  context: string, hotkeys: HotkeyMap): boolean {
  const next = JSON.stringify([context, cards.map(d => [d.id ?? d.subject?.id ?? d.shortTitle ?? d.title,
  d.group, d.requiredAge, d.unique, d.specialization, d.subject?.kind, d.fallbackIconKey])]);
  const rebuild = structureKey !== next;
  const active = hovered && document.activeElement === hovered.button ? hovered.data : undefined;
  const restoreTip = !!hovered && rebuild;
  if (rebuild) {
    clearCommandTiles();
    grid.replaceChildren();
    hotkeys.clear();
    let group: string | undefined;
    for (const data of cards) {
      if (data.group && group !== data.group) {
        const heading = document.createElement('div');
        heading.className = 'cmd-group-heading';
        heading.textContent = data.group;
        grid.appendChild(heading);
      }
      group = data.group;
      const tile = makeTile(data, player);
      tiles.push(tile);
      grid.appendChild(tile.button);
    }
    syncTacticalTabs(grid, [...new Set(cards.map(card => card.group).filter((group): group is string => !!group))]);
    structureKey = next;
  }
  const reserved = new Set(cards.filter(card => !card.requiredAge).map(card => card.explicitKey));
  const free = shortcutPool.filter(key => !reserved.has(key));
  let index = 0;
  cards.forEach((card, i) => {
    const repeatable = card.subject?.kind === 'building' || card.subject?.kind === 'unit';
    const key = card.requiredAge ? undefined : card.explicitKey ?? (repeatable ? free[index++] : undefined);
    const tile = tiles[i]!;
    const old = tile.shortcut;
    const code = (k: string) => k === 'Del' ? 'Delete' : 'Key' + k;
    if (old && (old !== key || card.disabled) && hotkeys.get(code(old)) === tile.run) hotkeys.delete(code(old));
    patchCommandTile(tile, card, key);
    if (key && !card.disabled && hotkeys.get(code(key)) !== tile.run) hotkeys.set(code(key), tile.run);
  });
  if (restoreTip) {
    const underPointer = tiles.find(tile => tile.button.matches(':hover'));
    const replacement = active && tiles.find(({ data }) => data.id && data.id === active.id ||
      data.subject && data.subject.kind === active.subject?.kind && data.subject.id === active.subject.id);
    if (replacement) replacement.button.focus({ preventScroll: true });
    if (underPointer) setTip(underPointer);
  }
  return rebuild;
}

