import type * as THREE from 'three';
import {
  AGE_ORDER,
  FogState,
  GAIA_PLAYER_ID,
  MILLI_TILE,
  SIM_TPS,
  type EntityId,
  type EntityDef,
  type EntityRenderState,
  type MapDocument,
  type RenderSnapshot,
  type ResourceBundle,
  type SimCommand,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SANDBOX_SCENARIOS, type SandboxScenarioId } from '@empire/sim';
import { AssetManager } from './assets/asset-manager.js';
import { SoundEngine } from './audio/sound-engine.js';
import { renderDebugOverlay } from './render/debug-overlay.js';
import { MinimapRenderer } from './render/minimap.js';
import { WorldRenderer, type HoverBadgeInfo } from './render/world-renderer.js';
import { DevDrawer } from './ui/dev-drawer.js';
import { SkirmishLobbyModal, type SkirmishLaunchConfig } from './ui/skirmish-lobby.js';
import { getCivCrestSvg, hudIcon, type HudIconKey } from './ui/svg-icons.js';
import { TechTreeModal } from './ui/tech-tree-modal.js';
import type { ClientToWorkerMsg, WorkerToClientMsg } from './worker/sim.worker.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const assets = new AssetManager();
const sound = new SoundEngine();
const techTreeModal = new TechTreeModal(registry, assets);

const canvas = document.getElementById('game-canvas') as HTMLCanvasElement;
const overlayCanvas = document.getElementById('overlay-canvas') as HTMLCanvasElement;
const overlayCtx = overlayCanvas.getContext('2d')!;
const minimapCanvas = document.getElementById('minimap-canvas') as HTMLCanvasElement;
const selBoxEl = document.getElementById('selection-box') as HTMLDivElement;
const toastEl = document.getElementById('toast-banner') as HTMLDivElement;
const cgBarEl = document.getElementById('control-group-bar') as HTMLDivElement;
const cmdTooltipEl = document.getElementById('cmd-tooltip') as HTMLDivElement;

const resFoodEl = document.getElementById('res-food')!;
const resWoodEl = document.getElementById('res-wood')!;
const resGoldEl = document.getElementById('res-gold')!;
const resStoneEl = document.getElementById('res-stone')!;
const resPopEl = document.getElementById('res-pop')!;
const idleCountEl = document.getElementById('idle-vil-count')!;
const civCrestSlotEl = document.getElementById('civ-crest-slot')!;
const civBadgeEl = document.getElementById('civ-badge')!;
const ageBadgeEl = document.getElementById('age-badge')!;
const clockEl = document.getElementById('match-clock')!;
const fpsEl = document.getElementById('fps-badge')!;
const hashEl = document.getElementById('hash-readout')!;
const selTitleEl = document.getElementById('sel-title')!;
const selSubEl = document.getElementById('sel-sub')!;
const selInspectorEl = document.getElementById('sel-inspector')!;
const selQueueEl = document.getElementById('sel-queue')!;
const selGridEl = document.getElementById('sel-grid')!;
const vilBuildTabsEl = document.getElementById('vil-build-tabs')!;
const cmdGridEl = document.getElementById('command-grid')!;
const muteBtnEl = document.getElementById('btn-mute') as HTMLButtonElement;
const selectionPanelEl = document.getElementById('selection-panel')!;
const commandPanelEl = document.getElementById('command-panel')!;
const commandTitleEl = document.getElementById('command-title')!;
const topBarEl = document.getElementById('top-bar')!;

let worker: Worker | null = null;
let world: WorldRenderer | null = null;
let minimap: MinimapRenderer | null = null;
let currentMap: MapDocument | null = null;
let latestSnapshot: RenderSnapshot | null = null;

const selectedIds = new Set<EntityId>();
const controlGroups = new Map<number, EntityId[]>();
const activeCommandHotkeys = new Map<string, () => void>();

let pendingBuildDefId: string | null = null;
let villagerBuildTab: 'eco' | 'mil' = 'eco';
let attackMoveMode = false;
let idleCycleIdx = 0;
let toastTimer: number | null = null;
let lastClickTime = 0;
let lastClickedEntityId: EntityId | null = null;
let lastControlGroupPress = { num: -1, time: 0 };
let pointerClientX = window.innerWidth * 0.5;
let pointerClientY = window.innerHeight * 0.5;
let pointerInsideWindow = false;
let currentHoverBadge: HoverBadgeInfo | null = null;
let lastCivCrestId = '';
let lastCursorWorld: THREE.Vector3 | null = null;
let currentSpeed = 1;

const AGE_ROMAN: Record<string, string> = {
  dark: 'I',
  feudal: 'II',
  castle: 'III',
  imperial: 'IV',
};

const FORMATION_ZH: Record<string, string> = {
  box: '方阵',
  staggered: '散阵',
  flank: '分翼阵',
  line: '横列阵',
};

const ACTION_ZH: Record<string, string> = {
  idle: '待命',
  moving: '行军中',
  gathering: '采集中',
  returning: '搬运回城',
  building: '建造中',
  attacking: '交战中',
  packing: '收起中',
  unpacking: '架设中',
  dead: '已阵亡',
};

const RESOURCE_ZH: Record<string, string> = {
  food: '食物',
  wood: '木材',
  gold: '黄金',
  stone: '石材',
};

let currentMatchConfig: SkirmishLaunchConfig = {
  playerCivId: 'aegis_kingdom',
  enemyCivId: 'steppe_khanate',
  aiDifficulty: 'standard',
  templateId: 'open_plains',
  mapSize: 64,
  seed: 202611,
};

const lobbyModal = new SkirmishLobbyModal(
  registry,
  currentMatchConfig,
  (cfg) => {
    currentMatchConfig = cfg;
    devDrawer.setScenario(null);
    startMatch(cfg);
  },
  (civId) => techTreeModal.inspect(civId),
);

const devDrawer = new DevDrawer(registry, {
  onLaunchScenario: (id) => startScenario(id),
  onReturnToSkirmish: () => startMatch(currentMatchConfig),
  onGrantResources: (amount) => {
    sendCommand({
      type: 'debug_grant_resources',
      playerId: 0,
      resources: { food: amount, wood: amount, gold: amount, stone: amount },
    });
    showToast(`神模式：已注入 +${amount} 全资源`);
  },
  onSetAge: (age) => {
    sendCommand({ type: 'debug_set_age', playerId: 0, age });
    showToast(`神模式：已切换时代至【${registry.ages.get(age)?.displayName ?? age}】`);
  },
  onSetFlags: (partial) => {
    sendCommand({ type: 'debug_set_flags', playerId: 0, ...partial });
  },
  onKillSelected: () => {
    const ids = Array.from(selectedIds);
    if (ids.length === 0) return;
    sendCommand({ type: 'debug_kill_entities', playerId: 0, entityIds: ids });
    selectedIds.clear();
    updateHud();
  },
  onSetSpeed: (spd) => setSpeed(spd),
  onStepTicks: (ticks) => {
    if (!worker) return;
    if (currentSpeed !== 0) setSpeed(0);
    const msg: ClientToWorkerMsg = { type: 'step_ticks', ticks };
    worker.postMessage(msg);
  },
  onExportReplay: () => {
    if (!worker) return;
    const msg: ClientToWorkerMsg = { type: 'export_replay' };
    worker.postMessage(msg);
  },
  onOverlayChange: (opts) => {
    if (!worker) return;
    const msg: ClientToWorkerMsg = {
      type: 'set_debug_overlays',
      enabled: opts.showWaypoints || opts.showRanges || opts.showGrid || opts.showCursor,
    };
    worker.postMessage(msg);
  },
  onBrushChange: (brush) => {
    if (brush.active) {
      pendingBuildDefId = null;
      setAttackMoveMode(false);
      world?.updateBuildGhost(0, 0, 2, 2, false);
      const name = registry.entities.get(brush.defId)?.displayName ?? brush.defId;
      showToast(`神模式笔刷：左键战场刷出【${name}】，右键或 Esc 退出`);
    }
  },
});

function syncOverlaySize(): void {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  overlayCanvas.width = Math.floor(window.innerWidth * dpr);
  overlayCanvas.height = Math.floor(window.innerHeight * dpr);
}

function showToast(text: string): void {
  toastEl.textContent = text;
  toastEl.classList.remove('hidden');
  if (toastTimer !== null) window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toastEl.classList.add('hidden'), 2800);
}

function showCmdTooltip(html: string, anchor: HTMLElement): void {
  cmdTooltipEl.innerHTML = html;
  cmdTooltipEl.classList.remove('hidden');
  const rect = anchor.getBoundingClientRect();
  const panel = commandPanelEl.getBoundingClientRect();
  const tip = cmdTooltipEl.getBoundingClientRect();
  cmdTooltipEl.style.left = `${Math.max(8, Math.min(window.innerWidth - tip.width - 8, rect.left))}px`;
  cmdTooltipEl.style.top = `${Math.max(8, panel.top - tip.height - 7)}px`;
}

function hideCmdTooltip(): void {
  cmdTooltipEl.classList.add('hidden');
}

function setAttackMoveMode(enabled: boolean): void {
  attackMoveMode = enabled;
  canvas.classList.toggle('cursor-attack', enabled);
}

function sendCommand(command: SimCommand): void {
  if (!worker) return;
  const msg: ClientToWorkerMsg = { type: 'command', command };
  worker.postMessage(msg);
}

function setSpeed(speed: number): void {
  if (!worker) return;
  currentSpeed = speed;
  const msg: ClientToWorkerMsg = { type: 'set_speed', speed };
  worker.postMessage(msg);
  world?.setPlaybackSpeed(speed);
  devDrawer.syncState(latestSnapshot, speed);
  document.querySelectorAll<HTMLButtonElement>('.speed-btn').forEach((b) => {
    const active = Number(b.dataset.speed) === speed;
    b.classList.toggle('active', active);
    b.setAttribute('aria-pressed', String(active));
  });
}

function getSelectedEntities(): EntityRenderState[] {
  if (!latestSnapshot) return [];
  const list: EntityRenderState[] = [];
  for (const e of latestSnapshot.entities) {
    if (selectedIds.has(e.id)) list.push(e);
  }
  return list;
}

function centerOnTownCenter(): void {
  if (!latestSnapshot || !world) return;
  const tc = latestSnapshot.entities.find((e) => e.ownerId === 0 && e.defId === 'town_center');
  if (tc) {
    world.cameraRig.focusOnTile(tc.x / MILLI_TILE, tc.y / MILLI_TILE);
  }
}

function centerOnSelection(): void {
  if (!world) return;
  const sel = getSelectedEntities();
  if (sel.length === 0) return;
  let sx = 0;
  let sy = 0;
  for (const e of sel) {
    sx += e.x / MILLI_TILE;
    sy += e.y / MILLI_TILE;
  }
  world.cameraRig.focusOnTile(sx / sel.length, sy / sel.length);
}

function canPlaceBuildingPreview(tileX: number, tileY: number, wTiles: number, hTiles: number): boolean {
  if (!currentMap || !latestSnapshot) return false;
  if (
    tileX < 1 ||
    tileY < 1 ||
    tileX + wTiles >= currentMap.width - 1 ||
    tileY + hTiles >= currentMap.height - 1
  ) {
    return false;
  }
  for (let dy = 0; dy < hTiles; dy++) {
    for (let dx = 0; dx < wTiles; dx++) {
      const t = currentMap.terrain[(tileY + dy) * currentMap.width + (tileX + dx)];
      if (t === 'deep_water' || t === 'shallow_water') return false;
    }
  }
  for (const e of latestSnapshot.entities) {
    if (e.kind === 'unit') continue;
    const ex = e.x / MILLI_TILE;
    const ey = e.y / MILLI_TILE;
    const halfW = (e.footprintTilesX ?? 1) * 0.5;
    const halfH = (e.footprintTilesY ?? 1) * 0.5;
    const overlapX = tileX < ex + halfW && tileX + wTiles > ex - halfW;
    const overlapY = tileY < ey + halfH && tileY + hTiles > ey - halfH;
    if (overlapX && overlapY) return false;
  }
  return true;
}

function canAfford(res: ResourceBundle, cost?: ResourceBundle): boolean {
  if (!cost) return true;
  return (
    res.food >= cost.food &&
    res.wood >= cost.wood &&
    res.gold >= cost.gold &&
    res.stone >= cost.stone
  );
}

function formatCostHtml(cost: ResourceBundle | undefined, res: ResourceBundle): string {
  if (!cost) return '';
  const parts: string[] = [];
  const push = (amt: number, have: number, suffix: string) => {
    if (amt <= 0) return;
    parts.push(have >= amt ? `${amt}${suffix}` : `<span class="cost-lack">${amt}${suffix}</span>`);
  };
  push(cost.food, res.food, '食');
  push(cost.wood, res.wood, '木');
  push(cost.gold, res.gold, '金');
  push(cost.stone, res.stone, '石');
  return parts.join(' ');
}

function roleName(def: EntityDef | undefined, entity: EntityRenderState): string {
  const tags = def?.tags ?? [];
  const roles = [
    ['relic', '圣物'], ['villager', '平民工匠'], ['defense', '城防建筑'],
    ['town_center', '城镇中枢'], ['religious', '宗教建筑'], ['monk', '宗教单位'],
    ['camel', '骆驼骑兵'], ['cavalry', tags.includes('archer') ? '骑射单位' : '骑兵单位'],
    ['siege', '攻城器械'], ['infantry', '步兵单位'], ['archer', '远程步兵'],
    ['wonder', '文明奇观'], ['tech', '科技建筑'], ['economic', '经济建筑'], ['military', '军事建筑'],
  ] as const;
  const role = roles.find(([tag]) => tags.includes(tag))?.[1];
  return role ?? (entity.kind === 'resource' ? '自然资源' : entity.kind === 'building' ? '城镇建筑' : '作战单位');
}

// The worker publishes at 20 Hz. Keep unchanged buttons and portraits mounted
// so pointer-down, keyboard focus and tooltip state survive adjacent ticks.
const markupByElement = new WeakMap<HTMLElement, string>();
function setMarkup(el: HTMLElement, html: string): void {
  if (markupByElement.get(el) === html) return;
  el.innerHTML = html;
  markupByElement.set(el, html);
}

function renderControlGroupBar(): void {
  if (!latestSnapshot) return;
  const aliveSet = new Set(latestSnapshot.entities.map((e) => e.id));
  const items: string[] = [];

  const nums = Array.from(controlGroups.keys()).sort((a, b) => a - b);
  for (const num of nums) {
    const valid = (controlGroups.get(num) ?? []).filter((id) => aliveSet.has(id));
    if (valid.length === 0) {
      controlGroups.delete(num);
      continue;
    }
    controlGroups.set(num, valid);
    items.push(`<button class="cg-pill" data-group="${num}" title="选择第 ${num} 编队（${valid.length}）"><strong>${num}</strong><span>×${valid.length}</span></button>`);
  }
  setMarkup(cgBarEl, items.join(''));
}

function updateHud(): void {
  if (!latestSnapshot) return;
  const p0 = latestSnapshot.players.find((p) => p.playerId === 0);
  if (!p0) return;

  resFoodEl.textContent = String(p0.resources.food);
  resWoodEl.textContent = String(p0.resources.wood);
  resGoldEl.textContent = String(p0.resources.gold);
  resStoneEl.textContent = String(p0.resources.stone);
  resPopEl.textContent = `${p0.population} / ${p0.populationCap}`;

  idleCountEl.textContent = String(p0.idleVillagerIds.length);
  idleCountEl.classList.toggle('zero', p0.idleVillagerIds.length === 0);

  const civ = registry.civilizations.get(p0.civId);
  if (lastCivCrestId !== p0.civId) {
    lastCivCrestId = p0.civId;
    civCrestSlotEl.innerHTML = getCivCrestSvg(p0.civId);
  }
  civBadgeEl.textContent = civ?.displayName ?? p0.civId;
  ageBadgeEl.textContent = `${AGE_ROMAN[p0.age] ?? 'I'} ${registry.ages.get(p0.age)?.displayName ?? p0.age}`;

  const totalSec = Math.floor(latestSnapshot.tick / SIM_TPS);
  const mm = String(Math.floor(totalSec / 60)).padStart(2, '0');
  const ss = String(totalSec % 60).padStart(2, '0');
  clockEl.textContent = `${mm}:${ss}`;
  hashEl.textContent = `SYNC 0x${latestSnapshot.stateHash.toString(16).padStart(8, '0')}`;

  const aliveSet = new Set(latestSnapshot.entities.map((e) => e.id));
  for (const id of Array.from(selectedIds)) {
    if (!aliveSet.has(id)) selectedIds.delete(id);
  }
  renderControlGroupBar();

  const sel = getSelectedEntities();
  selectionPanelEl.hidden = sel.length === 0;
  if (!sel.some(e => e.ownerId === p0.playerId)) commandPanelEl.hidden = true;
  if (sel.length === 0) {
    vilBuildTabsEl.classList.add('hidden');
    cmdGridEl.innerHTML = '';
    activeCommandHotkeys.clear();
    hideCmdTooltip();
    lastCommandKey = 'empty';
    return;
  }

  const first = sel[0]!;
  const def = registry.entities.get(first.defId);

  if (sel.length === 1) {
    const resolvedDef =
      first.ownerId === 0
        ? registry.resolveEntityDef(first.defId, p0.civId, p0.age, new Set(p0.researchedTechIds))
        : def;
    const iconUrl = assets.getIconUrl(first.defId, first.archStyle, first.age);
    selTitleEl.textContent = resolvedDef?.displayName ?? first.defId;
    const enemy = first.ownerId !== 0 && first.ownerId !== GAIA_PLAYER_ID;
    selSubEl.textContent = (enemy ? '敌方 · ' : '') + roleName(resolvedDef, first);
    selSubEl.className = `faction-badge ${enemy ? 'enemy' : 'ally'}`;

    const pct = Math.max(0, Math.min(100, Math.round((first.hp / Math.max(1, first.maxHp)) * 100)));
    const hpCls = pct > 55 ? '' : pct > 28 ? 'warn' : 'crit';
    const actionLabel = ACTION_ZH[first.action] ?? first.action;

    const chips: string[] = [];
    const primaryWeapon = resolvedDef?.combat?.weapons[0];
    if (primaryWeapon) {
      const atkTotal = Object.values(primaryWeapon.damageByClass).reduce((s, v) => s + v, 0);
      chips.push(`<span class="stat-chip" title="攻击力">${hudIcon('sword')}<span>${atkTotal}</span></span>`);
    }
    if (resolvedDef?.health && first.kind !== 'resource') {
      const mArm = resolvedDef.health.armorByClass.melee ?? 0;
      const pArm = resolvedDef.health.armorByClass.pierce ?? 0;
      chips.push(`<span class="stat-chip" title="近战护甲 / 远程护甲">${hudIcon('shield')}<span>${mArm}/${pArm}</span></span>`);
    }
    if (resolvedDef?.locomotion) {
      const tilesPerSec = ((resolvedDef.locomotion.speedMilliPerTick * SIM_TPS) / MILLI_TILE).toFixed(1);
      chips.push(`<span class="stat-chip" title="移动速度">${hudIcon('speed')}<span>${tilesPerSec}</span></span>`);
    }
    if (first.resourceRemaining !== undefined) {
      const resType = resolvedDef?.resourceNode?.resourceType;
      const resName = resType ? RESOURCE_ZH[resType] ?? resType : '资源';
      chips.push(`<span class="stat-chip" title="剩余资源储量">${hudIcon(resType ?? 'gold')}<span>${first.resourceRemaining} ${resName}</span></span>`);
    }
    if (first.carryAmount && first.carryAmount > 0 && first.carryType) {
      const resName = RESOURCE_ZH[first.carryType] ?? first.carryType;
      chips.push(`<span class="stat-chip" title="当前携带资源">${hudIcon('carry')}<span>${first.carryAmount} ${resName}</span></span>`);
    }

    let statusText = '';
    if (first.constructionProgress !== undefined && first.constructionProgress < 1) {
      statusText = `建造进度：<strong>${Math.round(first.constructionProgress * 100)}%</strong>`;
    } else if (first.kind === 'resource') {
      statusText = '右键派遣村民即可开始采集';
    } else {
      const formLabel = first.formation && first.kind === 'unit' && !resolvedDef?.gatherer ? ` · ${FORMATION_ZH[first.formation] ?? first.formation}` : '';
      statusText = `<strong>${actionLabel}</strong>${formLabel}`;
    }

    const portraitHtml = iconUrl
      ? `<img class="sel-portrait-img" src="${iconUrl}" alt="" />`
      : hudIcon(first.kind === 'building' ? 'home' : 'sword');

    setMarkup(selInspectorEl, `
      <div class="sel-portrait-frame">${portraitHtml}</div>
      <div class="sel-detail-col">
        <div class="sel-hp-row">
          <span>生命值</span>
          <strong>${first.hp} / ${first.maxHp}</strong>
        </div>
        <div class="hp-track"><div class="hp-fill ${hpCls}" style="width:${pct}%"></div></div>
        <div class="sel-stat-grid">${chips.join('')}</div>
        <div class="sel-status-line">${statusText}</div>
      </div>
    `);

    setMarkup(selQueueEl, (first.productionQueue ?? [])
      .map((q, index) => {
        const p = Math.round((q.progressTicks / q.totalTicks) * 100);
        const label =
          q.kind === 'unit'
            ? registry.entities.get(q.id)?.displayName ?? q.id
            : q.kind === 'tech'
              ? registry.techs.get(q.id)?.displayName ?? q.id
              : registry.ages.get(q.id as 'feudal')?.displayName ?? q.id;
        return `<div class="queue-pill"><div class="queue-bar-bg" style="width:${p}%"></div><span>${index === 0 ? '进行中' : '等候'} · ${label}</span><span>${p}%</span></div>`;
      })
      .join(''));
    setMarkup(selGridEl, '');
  } else {
    selTitleEl.textContent = '已选队伍';
    selSubEl.textContent = `${sel.length} 个目标`;
    selSubEl.className = 'faction-badge ally';
    setMarkup(selInspectorEl, '');
    setMarkup(selQueueEl, '');
    setMarkup(selGridEl, sel
      .map((u) => {
        const d = registry.entities.get(u.defId);
        const uIcon = assets.getIconUrl(u.defId, u.archStyle, u.age);
        const hpPct = Math.max(0, Math.min(100, Math.round((u.hp / Math.max(1, u.maxHp)) * 100)));
        return `
          <button class="unit-tile" data-eid="${u.id}" title="${d?.displayName ?? u.defId} (${u.hp}/${u.maxHp})">
            ${uIcon ? `<img src="${uIcon}" alt="" />` : hudIcon('sword')}
            <div class="unit-tile-hp"><div style="width:${hpPct}%"></div></div>
          </button>
        `;
      })
      .join(''));
  }

  renderCommandButtons(sel.filter(e => e.ownerId === p0.playerId), p0);
}

let lastCommandKey = '';
function renderCommandButtons(
  sel: EntityRenderState[],
  p0: RenderSnapshot['players'][number],
): void {
  const first = sel[0];
  if (!first || first.ownerId !== 0) {
    vilBuildTabsEl.classList.add('hidden');
    if (lastCommandKey !== 'none') {
      cmdGridEl.innerHTML = '';
      activeCommandHotkeys.clear();
      hideCmdTooltip();
      lastCommandKey = 'none';
    }
    return;
  }

  const civ = registry.getCivilization(p0.civId);
  const hasVillager = sel.some((e) => e.defId === 'villager');
  const isSingleBuilding =
    sel.length === 1 && first.kind === 'building' && (first.constructionProgress ?? 1) >= 1;

  vilBuildTabsEl.classList.toggle('hidden', isSingleBuilding || !hasVillager);
  if (!isSingleBuilding && hasVillager) {
    vilBuildTabsEl.querySelectorAll<HTMLButtonElement>('.cmd-seg-btn').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.tab === villagerBuildTab);
    });
  }

  const resKey = [p0.resources.food, p0.resources.wood, p0.resources.gold, p0.resources.stone].join('/');
  const cmdKey = `${sel.map(e => e.id).join(',')}:${isSingleBuilding}:${villagerBuildTab}:${p0.age}:${pendingBuildDefId ?? ''}:${attackMoveMode}:${p0.researchedTechIds.join(',')}:${resKey}`;
  if (cmdKey === lastCommandKey) return;
  lastCommandKey = cmdKey;

  hideCmdTooltip();
  cmdGridEl.innerHTML = '';
  activeCommandHotkeys.clear();
  commandTitleEl.textContent = isSingleBuilding ? '生产与发展' : hasVillager ? '建造' : '战术指令';

  const hotkeyPool = ['Q', 'W', 'E', 'R', 'F', 'G', 'Z', 'X', 'C', 'V'];
  let hkIdx = 0;

  const addBtn = (opts: {
    title: string;
    costHtml: string;
    onClick: () => void;
    tooltipHtml?: string;
    active?: boolean;
    affordable?: boolean;
    explicitKey?: string;
    iconDefId?: string;
    fallbackIconKey?: HudIconKey;
  }) => {
    const key = opts.explicitKey ?? hotkeyPool[hkIdx++];
    const iconUrl = opts.iconDefId ? assets.getIconUrl(opts.iconDefId, p0.archStyle, p0.age) : undefined;
    const glyphHtml = iconUrl
      ? `<img class="cmd-icon" src="${iconUrl}" alt="" />`
      : hudIcon(opts.fallbackIconKey ?? 'research');
    const btn = document.createElement('button');
    btn.className = `cmd-btn${opts.active ? ' active' : ''}${opts.affordable === false ? ' cant-afford' : ''}`;
    btn.setAttribute('aria-label', opts.title + (key ? `（${key}）` : ''));
    const shortTitle = opts.title.replace(/^(训练 |研发 |升至)/, '');
    btn.innerHTML = `
      ${key ? `<span class="cmd-btn-key">${key}</span>` : ''}
      <span class="cmd-icon-frame">${glyphHtml}</span>
      <span class="cmd-btn-title">${shortTitle}</span>
      ${opts.affordable !== undefined && opts.costHtml ? `<span class="cmd-btn-cost">${opts.costHtml}</span>` : ''}
    `;
    btn.addEventListener('click', opts.onClick);
    const tip = (opts.tooltipHtml ?? `<strong>${opts.title}</strong>`) +
      (opts.costHtml ? `<br/>${opts.affordable !== undefined ? '花费 · ' : ''}${opts.costHtml}` : '');
    const showTip = () => showCmdTooltip(tip, btn);
    btn.addEventListener('mouseenter', showTip);
    btn.addEventListener('focus', showTip);
    btn.addEventListener('mouseleave', hideCmdTooltip);
    btn.addEventListener('blur', hideCmdTooltip);
    cmdGridEl.appendChild(btn);
    if (key) {
      activeCommandHotkeys.set(`Key${key}`, opts.onClick);
    }
  };

  if (isSingleBuilding) {
    const bDef = registry.entities.get(first.defId);
    const trainableIds = [...(bDef?.production?.trainableIds ?? [])];
    if (first.defId === 'castle' && !trainableIds.includes(civ.uniqueUnitId)) {
      trainableIds.unshift(civ.uniqueUnitId);
    }

    for (const uId of trainableIds) {
      if (civ.disabledEntityIds.includes(uId)) continue;
      const uDef = registry.resolveEntityDef(uId, p0.civId, p0.age, new Set(p0.researchedTechIds));
      if (AGE_ORDER.indexOf(uDef.age) > AGE_ORDER.indexOf(p0.age)) continue;
      const w = uDef.combat?.weapons[0];
      const atkText = w
        ? Object.entries(w.damageByClass)
            .map(([k, v]) => `${k}:${v}`)
            .join(' ')
        : '无';
      addBtn({
        title: `训练 ${uDef.displayName}`,
        costHtml: formatCostHtml(uDef.cost, p0.resources),
        affordable: canAfford(p0.resources, uDef.cost),
        iconDefId: uId,
        fallbackIconKey: 'sword',
        tooltipHtml: `<strong>${uDef.displayName}</strong>${uId === civ.uniqueUnitId ? ' <span class="hl-purple">[文明专属]</span>' : ''}<br/>生命 ${uDef.health?.maxHp ?? 0} · 近/远护甲 ${uDef.health?.armorByClass.melee ?? 0}/${uDef.health?.armorByClass.pierce ?? 0} · 攻击 ${atkText}`,
        onClick: () => {
          sound.playSelectBuilding();
          sendCommand({ type: 'train', playerId: 0, buildingId: first.id, unitDefId: uId, count: 1 });
        },
      });
    }

    const researchIds = [...(bDef?.production?.researchableIds ?? [])];
    if (first.defId === 'castle') {
      for (const ut of civ.uniqueTechIds) {
        if (!researchIds.includes(ut)) researchIds.push(ut);
      }
    }
    for (const techId of researchIds) {
      if (civ.disabledTechIds.includes(techId) || p0.researchedTechIds.includes(techId)) continue;
      const tDef = registry.techs.get(techId);
      if (!tDef || AGE_ORDER.indexOf(tDef.age) > AGE_ORDER.indexOf(p0.age)) continue;
      if (tDef.requiresTechIds.some((req) => !p0.researchedTechIds.includes(req))) continue;
      addBtn({
        title: `研发 ${tDef.displayName}`,
        costHtml: formatCostHtml(tDef.cost, p0.resources),
        affordable: canAfford(p0.resources, tDef.cost),
        fallbackIconKey: 'research',
        tooltipHtml: `<strong>${tDef.displayName}</strong><br/>${tDef.description}`,
        onClick: () => {
          sound.playSelectBuilding();
          sendCommand({ type: 'research', playerId: 0, buildingId: first.id, techId });
        },
      });
    }

    if (bDef?.production?.canAdvanceAge) {
      const nextAgeIdx = AGE_ORDER.indexOf(p0.age) + 1;
      const nextAge = AGE_ORDER[nextAgeIdx];
      if (nextAge) {
        const ageDef = registry.ages.get(nextAge);
        if (ageDef) {
          addBtn({
            title: `升至${ageDef.displayName}`,
            costHtml: formatCostHtml(ageDef.advanceCost, p0.resources),
            affordable: canAfford(p0.resources, ageDef.advanceCost),
            fallbackIconKey: 'ageUp',
            tooltipHtml: `<strong>晋升 ${ageDef.displayName}</strong><br/>解锁全新建筑、精锐兵种、高阶科技与建筑外观蜕变！`,
            onClick: () => {
              sound.playSelectBuilding();
              sendCommand({
                type: 'advance_age',
                playerId: 0,
                buildingId: first.id,
                targetAge: nextAge,
              });
            },
          });
        }
      }
    }
  } else if (hasVillager) {
    activeCommandHotkeys.set('KeyB', () => {
      villagerBuildTab = villagerBuildTab === 'eco' ? 'mil' : 'eco';
      pendingBuildDefId = null;
      world?.updateBuildGhost(0, 0, 2, 2, false);
      lastCommandKey = '';
      updateHud();
    });

    const buildables =
      villagerBuildTab === 'eco'
        ? ['house', 'farm', 'lumber_camp', 'mill', 'mining_camp', 'market', 'town_center']
        : [
            'barracks',
            'palisade_wall',
            'archery_range',
            'stable',
            'blacksmith',
            'watch_tower',
            'stone_wall',
            'monastery',
            'siege_workshop',
            'university',
            'castle',
            'wonder',
          ];
    for (const bId of buildables) {
      if (civ.disabledEntityIds.includes(bId)) continue;
      const bDef = registry.resolveEntityDef(bId, p0.civId, p0.age, new Set(p0.researchedTechIds));
      if (AGE_ORDER.indexOf(bDef.age) > AGE_ORDER.indexOf(p0.age)) continue;
      if (bId === 'town_center' && AGE_ORDER.indexOf(p0.age) < AGE_ORDER.indexOf('castle')) continue;
      addBtn({
        title: bDef.displayName,
        costHtml: formatCostHtml(bDef.cost, p0.resources),
        affordable: canAfford(p0.resources, bDef.cost),
        active: pendingBuildDefId === bId,
        iconDefId: bId,
        fallbackIconKey: 'home',
        tooltipHtml: `<strong>建造 ${bDef.displayName}</strong>（占地 ${bDef.footprint.tilesX ?? 2}×${bDef.footprint.tilesY ?? 2}）<br/>生命 ${bDef.health?.maxHp ?? 0}${bDef.populationProvided > 0 ? ` · 提供 +${bDef.populationProvided} 人口上限` : ''}`,
        onClick: () => {
          setAttackMoveMode(false);
          pendingBuildDefId = pendingBuildDefId === bId ? null : bId;
          lastCommandKey = '';
          if (pendingBuildDefId) {
            showToast(`建造模式：左键绿框空地放置【${bDef.displayName}】，按住 Shift 可连续摆放`);
          }
          updateHud();
        },
      });
    }
    addBtn({
      title: '停止行动',
      costHtml: '清空指令',
      explicitKey: 'S',
      fallbackIconKey: 'stop',
      onClick: () => sendCommand({ type: 'stop', playerId: 0, entityIds: sel.map((e) => e.id) }),
    });
  } else if (sel.some(e => e.kind === 'unit')) {
    addBtn({
      title: '攻击移动',
      costHtml: '沿途自动接敌',
      active: attackMoveMode,
      explicitKey: 'A',
      fallbackIconKey: 'attackMove',
      onClick: () => {
        setAttackMoveMode(!attackMoveMode);
        lastCommandKey = '';
        if (attackMoveMode) showToast('攻击移动模式：左键目标区域出击，右键取消');
        updateHud();
      },
    });
    addBtn({
      title: '方阵队形',
      costHtml: '前排护盾后排弓',
      explicitKey: 'Q',
      fallbackIconKey: 'formationBox',
      onClick: () => {
        sendCommand({
          type: 'set_formation',
          playerId: 0,
          entityIds: sel.map((e) => e.id),
          formation: 'box',
        });
        showToast('已切换为【方阵】');
      },
    });
    addBtn({
      title: '散阵躲避',
      costHtml: '防投石车溅射',
      explicitKey: 'W',
      fallbackIconKey: 'formationStaggered',
      onClick: () => {
        sendCommand({
          type: 'set_formation',
          playerId: 0,
          entityIds: sel.map((e) => e.id),
          formation: 'staggered',
        });
        showToast('已切换为【散阵】');
      },
    });
    addBtn({
      title: '分翼包抄',
      costHtml: '两翼夹击敌阵',
      explicitKey: 'E',
      fallbackIconKey: 'formationFlank',
      onClick: () => {
        sendCommand({
          type: 'set_formation',
          playerId: 0,
          entityIds: sel.map((e) => e.id),
          formation: 'flank',
        });
        showToast('已切换为【分翼阵】');
      },
    });
    addBtn({
      title: '停止待命',
      costHtml: '原地警戒',
      explicitKey: 'S',
      fallbackIconKey: 'stop',
      onClick: () => sendCommand({ type: 'stop', playerId: 0, entityIds: sel.map((e) => e.id) }),
    });
  }
  commandPanelEl.hidden = cmdGridEl.childElementCount === 0;
  cmdGridEl.style.setProperty('--cols', String(Math.min(6, cmdGridEl.childElementCount)));
}

function pickEntityAtScreen(clientX: number, clientY: number): EntityRenderState | null {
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

function updateHoverFeedback(clientX: number, clientY: number): void {
  if (!world || !latestSnapshot || isModalOpen() || pendingBuildDefId) {
    world?.setHoveredEntity(null);
    currentHoverBadge = null;
    if (!attackMoveMode) canvas.style.cursor = 'default';
    return;
  }

  const hit = pickEntityAtScreen(clientX, clientY);
  if (!hit) {
    world.setHoveredEntity(null);
    currentHoverBadge = null;
    if (!attackMoveMode) canvas.style.cursor = 'default';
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
    currentHoverBadge = {
      entityId: hit.id,
      title: def?.displayName ?? hit.defId,
      subtitle: hint,
      accentColor: '#d0c292',
    };
    if (!attackMoveMode) canvas.style.cursor = hasVillagerSelected ? 'pointer' : 'default';
  } else if (hit.ownerId === 0 && hit.kind === 'building' && (hit.constructionProgress ?? 1) < 1) {
    const pct = Math.round((hit.constructionProgress ?? 0) * 100);
    currentHoverBadge = {
      entityId: hit.id,
      title: `${def?.displayName ?? hit.defId} (${pct}%)`,
      subtitle: hasVillagerSelected ? '右键协助建造' : '建造中',
      accentColor: '#f6e05e',
    };
    if (!attackMoveMode) canvas.style.cursor = hasVillagerSelected ? 'pointer' : 'default';
  } else if (hit.ownerId >= 0 && hit.ownerId !== 0) {
    currentHoverBadge = {
      entityId: hit.id,
      title: def?.displayName ?? hit.defId,
      subtitle: hasUnitSelected ? `敌方 (${hit.hp}/${hit.maxHp}) · 右键攻击` : `敌方 (${hit.hp}/${hit.maxHp})`,
      accentColor: '#f87171',
    };
    if (!attackMoveMode) canvas.style.cursor = hasUnitSelected ? 'crosshair' : 'default';
  } else {
    currentHoverBadge = {
      entityId: hit.id,
      title: def?.displayName ?? hit.defId,
      subtitle: `${roleName(def, hit)} · ${ACTION_ZH[hit.action] ?? hit.action}`,
      accentColor: '#d4bc86',
    };
    if (!attackMoveMode) canvas.style.cursor = 'pointer';
  }
}

function selectAllVisibleOfType(defId: string, ownerId: number): void {
  if (!latestSnapshot || !world) return;
  const rect = canvas.getBoundingClientRect();
  selectedIds.clear();
  for (const e of latestSnapshot.entities) {
    if (e.ownerId !== ownerId || e.defId !== defId) continue;
    const pos = world.getEntityWorldPosition(e.id);
    if (!pos) continue;
    const sp = world.cameraRig.projectWorldToScreen(pos, rect);
    if (document.elementFromPoint(sp.x, sp.y) === canvas) {
      selectedIds.add(e.id);
    }
  }
}

function isModalOpen(): boolean {
  return techTreeModal.isOpen() || lobbyModal.isOpen();
}

function bindInputEvents(): void {
  let dragMode: 'none' | 'select' | 'pan' = 'none';
  let startX = 0;
  let startY = 0;
  let lastPanX = 0;
  let lastPanY = 0;
  const chooseIds = (ids: EntityId[]) => {
    selectedIds.clear();
    for (const id of ids) selectedIds.add(id);
    lastCommandKey = '';
    sound.playSelectUnit();
    updateHud();
  };
  selGridEl.addEventListener('click', event => {
    const tile = event.target instanceof Element ? event.target.closest<HTMLElement>('[data-eid]') : null;
    if (tile) chooseIds([Number(tile.dataset.eid)]);
  });
  cgBarEl.addEventListener('click', event => {
    const button = event.target instanceof Element ? event.target.closest<HTMLElement>('[data-group]') : null;
    const ids = button && controlGroups.get(Number(button.dataset.group));
    if (ids?.length) chooseIds(ids);
  });
  cgBarEl.addEventListener('dblclick', centerOnSelection);

  canvas.addEventListener('contextmenu', (e) => e.preventDefault());
  document.addEventListener('pointerleave', () => {
    pointerInsideWindow = false;
  });

  canvas.addEventListener('pointerdown', (ev) => {
    if (!world || !latestSnapshot || isModalOpen()) return;
    const rect = canvas.getBoundingClientRect();

    if (ev.button === 1) {
      dragMode = 'pan';
      lastPanX = ev.clientX;
      lastPanY = ev.clientY;
      return;
    }

    if (ev.button === 0) {
      const brush = devDrawer.getBrush();
      if (brush.active) {
        const pt = world.cameraRig.screenToWorld(ev.clientX, ev.clientY, rect);
        if (pt && currentMap) {
          const tileX = Math.max(1, Math.min(currentMap.width - 2, Math.floor(pt.x)));
          const tileY = Math.max(1, Math.min(currentMap.height - 2, Math.floor(pt.z)));
          sendCommand({
            type: 'debug_spawn_entity',
            playerId: 0,
            ownerId: brush.ownerId,
            defId: brush.defId,
            tileX,
            tileY,
            complete: true,
          });
          sound.playBuildPlace();
          world.spawnOrderPulse(pt.x, pt.z, 0xf6e05e);
        }
        return;
      }

      if (attackMoveMode) {
        const targetMilli = world.cameraRig.screenToMilli(ev.clientX, ev.clientY, rect);
        const unitIds = getSelectedEntities()
          .filter((e) => e.ownerId === 0 && e.kind === 'unit')
          .map((e) => e.id);
        if (targetMilli && unitIds.length > 0) {
          sendCommand({ type: 'attack_move', playerId: 0, entityIds: unitIds, target: targetMilli });
          world.spawnOrderPulse(targetMilli.x / MILLI_TILE, targetMilli.y / MILLI_TILE, 0xef4444);
          sound.playOrderAttack();
        }
        setAttackMoveMode(false);
        lastCommandKey = '';
        updateHud();
        return;
      }

      if (pendingBuildDefId) {
        const worldPt = world.cameraRig.screenToWorld(ev.clientX, ev.clientY, rect);
        const bDef = registry.entities.get(pendingBuildDefId);
        const builders = getSelectedEntities()
          .filter((e) => e.ownerId === 0 && e.defId === 'villager')
          .map((e) => e.id);
        if (worldPt && bDef && builders.length > 0) {
          const wTiles = bDef.footprint.tilesX ?? 2;
          const hTiles = bDef.footprint.tilesY ?? 2;
          const tileX = Math.floor(worldPt.x - wTiles * 0.5);
          const tileY = Math.floor(worldPt.z - hTiles * 0.5);
          if (!canPlaceBuildingPreview(tileX, tileY, wTiles, hTiles)) {
            sound.playError();
            showToast('该区域被地形或建筑阻挡，无法放置！');
            return;
          }
          sendCommand({
            type: 'build',
            playerId: 0,
            builderIds: builders,
            buildingDefId: pendingBuildDefId,
            tileX,
            tileY,
          });
          sound.playBuildPlace();
          world.spawnOrderPulse(worldPt.x, worldPt.z, 0xf6e05e);
        }
        if (!ev.shiftKey) {
          pendingBuildDefId = null;
          world.updateBuildGhost(0, 0, 2, 2, false);
        }
        lastCommandKey = '';
        updateHud();
        return;
      }

      dragMode = 'select';
      startX = ev.clientX;
      startY = ev.clientY;
      return;
    }

    if (ev.button === 2) {
      if (devDrawer.getBrush().active) {
        devDrawer.cancelBrush();
        return;
      }
      if (pendingBuildDefId || attackMoveMode) {
        pendingBuildDefId = null;
        setAttackMoveMode(false);
        world.updateBuildGhost(0, 0, 2, 2, false);
        lastCommandKey = '';
        updateHud();
        return;
      }

      const sel = getSelectedEntities().filter((e) => e.ownerId === 0);
      if (sel.length === 0) return;

      const targetEntity = pickEntityAtScreen(ev.clientX, ev.clientY);
      const targetMilli = world.cameraRig.screenToMilli(ev.clientX, ev.clientY, rect);
      if (!targetMilli) return;

      if (sel.every((e) => e.kind === 'building')) {
        sendCommand({
          type: 'set_rally',
          playerId: 0,
          buildingIds: sel.map((e) => e.id),
          target: targetMilli,
          targetEntityId: targetEntity?.id,
        });
        sound.playOrderMove();
        world.spawnOrderPulse(targetMilli.x / MILLI_TILE, targetMilli.y / MILLI_TILE, 0xf6e05e);
        return;
      }

      const unitIds = sel.filter((e) => e.kind === 'unit').map((e) => e.id);
      if (unitIds.length === 0) return;

      const vils = sel.filter((e) => e.defId === 'villager').map((e) => e.id);
      if (targetEntity && vils.length > 0) {
        const tDef = registry.entities.get(targetEntity.defId);
        const isGatherable =
          targetEntity.kind === 'resource' ||
          ((targetEntity.resourceRemaining ?? 0) > 0 && (targetEntity.constructionProgress ?? 1) >= 1);
        const isUnfinishedFriendly =
          targetEntity.ownerId === 0 &&
          targetEntity.kind === 'building' &&
          (targetEntity.constructionProgress ?? 1) < 1;
        const isFriendlyDropOff =
          targetEntity.ownerId === 0 &&
          targetEntity.kind === 'building' &&
          (targetEntity.constructionProgress ?? 1) >= 1 &&
          Boolean(tDef?.dropOffResources?.length) &&
          sel.some((u) => u.defId === 'villager' && (u.carryAmount ?? 0) > 0);

        if (isGatherable || isUnfinishedFriendly || isFriendlyDropOff) {
          sendCommand({
            type: 'gather',
            playerId: 0,
            entityIds: vils,
            resourceEntityId: targetEntity.id,
          });
          if (isUnfinishedFriendly) {
            sound.playBuildPlace();
            world.spawnOrderPulse(targetEntity.x / MILLI_TILE, targetEntity.y / MILLI_TILE, 0xf6e05e);
          } else {
            sound.playOrderGather();
            world.spawnOrderPulse(targetEntity.x / MILLI_TILE, targetEntity.y / MILLI_TILE, 0x38bdf8);
          }
          return;
        }
      }

      if (targetEntity && targetEntity.ownerId >= 0 && targetEntity.ownerId !== 0) {
        sendCommand({
          type: 'attack_target',
          playerId: 0,
          entityIds: unitIds,
          targetEntityId: targetEntity.id,
        });
        sound.playOrderAttack();
        world.spawnOrderPulse(targetEntity.x / MILLI_TILE, targetEntity.y / MILLI_TILE, 0xef4444);
        return;
      }

      sendCommand({ type: 'move', playerId: 0, entityIds: unitIds, target: targetMilli });
      sound.playOrderMove();
      world.spawnOrderPulse(targetMilli.x / MILLI_TILE, targetMilli.y / MILLI_TILE, 0x48bb78);
    }
  });

  window.addEventListener('pointermove', (ev) => {
    pointerClientX = ev.clientX;
    pointerClientY = ev.clientY;
    pointerInsideWindow = true;
    if (!world) return;
    const rect = canvas.getBoundingClientRect();

    if (dragMode === 'none' && ev.target !== canvas) {
      world.setHoveredEntity(null);
      currentHoverBadge = null;
      lastCursorWorld = null;
      if (pendingBuildDefId) world.updateBuildGhost(0, 0, 2, 2, false);
      return;
    }
    if (devDrawer.isOpen() || devDrawer.getOverlayOptions().showGrid || devDrawer.getOverlayOptions().showCursor) {
      lastCursorWorld = world.cameraRig.screenToWorld(ev.clientX, ev.clientY, rect);
      if (lastCursorWorld && currentMap) {
        const tx = Math.max(0, Math.min(currentMap.width - 1, Math.floor(lastCursorWorld.x)));
        const ty = Math.max(0, Math.min(currentMap.height - 1, Math.floor(lastCursorWorld.z)));
        const idx = ty * currentMap.width + tx;
        const elev = currentMap.elevation[idx] ?? 0;
        const terr = currentMap.terrain[idx] ?? 'grass';
        devDrawer.updateCursorReadout(
          `格(${tx},${ty}) 高程E${elev} ${terr} | W(${lastCursorWorld.x.toFixed(2)}, ${lastCursorWorld.y.toFixed(2)}, ${lastCursorWorld.z.toFixed(2)})`,
        );
      }
    } else {
      lastCursorWorld = null;
    }
    if (pendingBuildDefId) {
      const pt = world.cameraRig.screenToWorld(ev.clientX, ev.clientY, rect);
      const bDef = registry.entities.get(pendingBuildDefId);
      if (pt && bDef) {
        const wt = bDef.footprint.tilesX ?? 2;
        const ht = bDef.footprint.tilesY ?? 2;
        const tx = Math.floor(pt.x - wt * 0.5);
        const ty = Math.floor(pt.z - ht * 0.5);
        const valid = canPlaceBuildingPreview(tx, ty, wt, ht);
        world.updateBuildGhost(tx, ty, wt, ht, true, valid);
      }
    }

    if (dragMode === 'pan') {
      world.cameraRig.panByScreenDelta(ev.clientX - lastPanX, ev.clientY - lastPanY, rect.height);
      lastPanX = ev.clientX;
      lastPanY = ev.clientY;
    } else if (dragMode === 'select') {
      const dx = Math.abs(ev.clientX - startX);
      const dy = Math.abs(ev.clientY - startY);
      if (dx > 6 || dy > 6) {
        selBoxEl.classList.remove('hidden');
        selBoxEl.style.left = `${Math.min(startX, ev.clientX)}px`;
        selBoxEl.style.top = `${Math.min(startY, ev.clientY)}px`;
        selBoxEl.style.width = `${dx}px`;
        selBoxEl.style.height = `${dy}px`;
      }
    } else {
      updateHoverFeedback(ev.clientX, ev.clientY);
    }
  });

  window.addEventListener('pointerup', (ev) => {
    if (dragMode === 'select' && world && latestSnapshot) {
      selBoxEl.classList.add('hidden');
      const dx = Math.abs(ev.clientX - startX);
      const dy = Math.abs(ev.clientY - startY);
      const rect = canvas.getBoundingClientRect();

      if (!ev.shiftKey) selectedIds.clear();

      if (dx <= 6 && dy <= 6) {
        const hit = pickEntityAtScreen(ev.clientX, ev.clientY);
        if (hit) {
          const now = performance.now();
          if (
            hit.ownerId === 0 &&
            hit.kind === 'unit' &&
            hit.id === lastClickedEntityId &&
            now - lastClickTime < 340
          ) {
            selectAllVisibleOfType(hit.defId, 0);
            showToast(
              `已选中屏幕内全部【${registry.entities.get(hit.defId)?.displayName ?? hit.defId}】`,
            );
          } else {
            selectedIds.add(hit.id);
          }
          lastClickTime = now;
          lastClickedEntityId = hit.id;
          if (hit.kind === 'building') sound.playSelectBuilding();
          else sound.playSelectUnit();
        }
      } else {
        const minX = Math.min(startX, ev.clientX);
        const maxX = Math.max(startX, ev.clientX);
        const minY = Math.min(startY, ev.clientY);
        const maxY = Math.max(startY, ev.clientY);

        const boxed: EntityRenderState[] = [];
        for (const e of latestSnapshot.entities) {
          if (e.ownerId !== 0 || e.kind !== 'unit') continue;
          const pos = world.getEntityWorldPosition(e.id);
          if (!pos) continue;
          const sp = world.cameraRig.projectWorldToScreen(pos, rect);
          if (sp.x >= minX && sp.x <= maxX && sp.y >= minY && sp.y <= maxY) {
            boxed.push(e);
          }
        }

        const military = boxed.filter((u) => u.defId !== 'villager');
        const villagers = boxed.filter((u) => u.defId === 'villager');
        const chosen = ev.altKey ? villagers : military.length > 0 ? military : boxed;
        for (const u of chosen) selectedIds.add(u.id);
        if (chosen.length > 0) sound.playSelectUnit();
      }
      lastCommandKey = '';
      updateHud();
    }
    dragMode = 'none';
  });

  canvas.addEventListener(
    'wheel',
    (ev) => {
      ev.preventDefault();
      world?.cameraRig.zoomBy(Math.sign(ev.deltaY));
    },
    { passive: false },
  );

  window.addEventListener('keydown', (ev) => {
    if (ev.code === 'F9') {
      ev.preventDefault();
      devDrawer.toggle();
      return;
    }
    if (ev.target instanceof HTMLSelectElement || ev.target instanceof HTMLInputElement) return;

    if (ev.code === 'KeyT') {
      if (lobbyModal.isOpen()) return;
      const p0 = latestSnapshot?.players.find((p) => p.playerId === 0);
      if (p0) techTreeModal.toggle(p0.civId, p0.age, p0.researchedTechIds);
      return;
    }

    if (ev.code === 'Escape') {
      if (devDrawer.getBrush().active) {
        devDrawer.cancelBrush();
        return;
      }
      if (techTreeModal.isOpen()) {
        techTreeModal.hide();
        return;
      }
      if (lobbyModal.isOpen()) {
        lobbyModal.hide();
        return;
      }
      pendingBuildDefId = null;
      setAttackMoveMode(false);
      world?.updateBuildGhost(0, 0, 2, 2, false);
      lastCommandKey = '';
      updateHud();
      return;
    }

    if (isModalOpen()) return;

    if (!activeCommandHotkeys.has(ev.code)) world?.cameraRig.setKey(ev.code, true);

    if (ev.code === 'KeyH') {
      centerOnTownCenter();
    } else if (ev.code === 'Space') {
      ev.preventDefault();
      centerOnSelection();
    } else if (ev.code === 'Period') {
      selectNextIdleVillager();
    } else if (ev.code.startsWith('Digit')) {
      const num = Number(ev.code.slice(5));
      if (num >= 1 && num <= 9) {
        if (ev.ctrlKey) {
          ev.preventDefault();
          controlGroups.set(num, Array.from(selectedIds));
          renderControlGroupBar();
          showToast(`已编队至 [${num}]`);
        } else {
          const ids = controlGroups.get(num);
          if (ids && ids.length > 0) {
            selectedIds.clear();
            for (const id of ids) selectedIds.add(id);
            const now = performance.now();
            if (lastControlGroupPress.num === num && now - lastControlGroupPress.time < 350) {
              centerOnSelection();
            }
            lastControlGroupPress = { num, time: now };
            lastCommandKey = '';
            sound.playSelectUnit();
            updateHud();
          }
        }
      }
    } else if (!ev.ctrlKey && !ev.altKey) {
      const hotkeyFn = activeCommandHotkeys.get(ev.code);
      if (hotkeyFn) hotkeyFn();
    }
  });

  window.addEventListener('keyup', (ev) => {
    world?.cameraRig.setKey(ev.code, false);
  });

  window.addEventListener('resize', () => {
    syncOverlaySize();
    world?.resize(window.innerWidth, window.innerHeight);
  });
}

function selectNextIdleVillager(): void {
  if (!latestSnapshot || !world) return;
  const p0 = latestSnapshot.players.find((p) => p.playerId === 0);
  if (!p0 || p0.idleVillagerIds.length === 0) {
    showToast('当前没有闲置村民');
    return;
  }
  const id = p0.idleVillagerIds[idleCycleIdx % p0.idleVillagerIds.length]!;
  idleCycleIdx++;
  selectedIds.clear();
  selectedIds.add(id);
  const ent = latestSnapshot.entities.find((e) => e.id === id);
  if (ent) world.cameraRig.focusOnTile(ent.x / MILLI_TILE, ent.y / MILLI_TILE);
  sound.playSelectUnit();
  lastCommandKey = '';
  updateHud();
}

function launchWorkerSession(initMsg: ClientToWorkerMsg, label: string): void {
  if (worker) worker.terminate();
  minimap?.dispose();
  minimap = null;
  if (world) {
    world.dispose();
    world = null;
  }
  selectedIds.clear();
  controlGroups.clear();
  currentHoverBadge = null;
  currentMap = null;
  latestSnapshot = null;
  setMarkup(cgBarEl, '');
  selectionPanelEl.hidden = true;
  commandPanelEl.hidden = true;
  pendingBuildDefId = null;
  setAttackMoveMode(false);
  hideCmdTooltip();
  lastCommandKey = '';

  worker = new Worker(new URL('./worker/sim.worker.ts', import.meta.url), { type: 'module' });
  worker.onmessage = (ev: MessageEvent<WorkerToClientMsg>) => {
    const msg = ev.data;
    if (msg.type === 'ready') {
      currentMap = msg.map;
      latestSnapshot = msg.snapshot;
      world = new WorldRenderer(canvas, currentMap, assets, registry);
      world.onDepositFeedback = () => sound.playDepositResource();
      world.onWorkTickFeedback = (kind) => sound.playWorkTick(kind);
      minimap = new MinimapRenderer(minimapCanvas, currentMap, (tx, ty) => {
        world?.cameraRig.focusOnTile(tx, ty);
      });
      const tc = latestSnapshot.entities.find((e) => e.ownerId === 0 && e.defId === 'town_center');
      const focusTarget =
        msg.scenarioId === 'slope_march' || msg.scenarioId === 'siege_battle'
          ? { x: currentMap.width * 0.5, y: currentMap.height * 0.5 }
          : tc
            ? { x: tc.x / MILLI_TILE, y: tc.y / MILLI_TILE }
            : { x: currentMap.width * 0.5, y: currentMap.height * 0.5 };
      if (tc && !msg.scenarioId) {
        selectedIds.add(tc.id);
      } else if (msg.scenarioId) {
        const firstUnit = latestSnapshot.entities.find((e) => e.ownerId === 0 && e.kind === 'unit');
        if (firstUnit) selectedIds.add(firstUnit.id);
      }
      world.cameraRig.focusOnTile(focusTarget.x, focusTarget.y);
      world.syncSnapshot(latestSnapshot, selectedIds);
      devDrawer.syncState(latestSnapshot, 1);
      updateHud();

      const scenarioMeta = msg.scenarioId
        ? SANDBOX_SCENARIOS.find((s) => s.id === msg.scenarioId)
        : undefined;
      const mapName =
        scenarioMeta?.name ??
        registry.mapTemplates.get(currentMap.templateId)?.displayName ??
        currentMap.templateId;
      document.getElementById('map-name')!.textContent = mapName;
      document.getElementById('map-scale')!.textContent = `${currentMap.width} × ${currentMap.height}`;
      showToast(label);
      setSpeed(1);
      const ov = devDrawer.getOverlayOptions();
      if (ov.showWaypoints || ov.showRanges || ov.showGrid || ov.showCursor) {
        worker?.postMessage({ type: 'set_debug_overlays', enabled: true } satisfies ClientToWorkerMsg);
      }
    } else if (msg.type === 'snapshot') {
      latestSnapshot = msg.snapshot;
      for (const e of latestSnapshot.events) {
        if (e.type === 'age_advanced' && e.playerId === 0) {
          sound.playAgeUpHorn();
          const tc = latestSnapshot.entities.find((x) => x.ownerId === 0 && x.defId === 'town_center');
          if (tc && world) {
            const wx = tc.x / MILLI_TILE;
            const wz = tc.y / MILLI_TILE;
            world.vfx.spawnAgeUpCelebration(wx, world.terrain.getHeightAtWorld(wx, wz), wz);
          }
          showToast(`号角吹响！帝国晋升至【${registry.ages.get(e.newAge)?.displayName ?? e.newAge}】！`);
        } else if (e.type === 'building_completed' && e.ownerId === 0) {
          sound.playBuildComplete();
          const bEnt = latestSnapshot.entities.find((x) => x.id === e.entityId);
          if (bEnt && world) {
            const wx = bEnt.x / MILLI_TILE;
            const wz = bEnt.y / MILLI_TILE;
            world.vfx.spawnBuildingComplete(wx, world.terrain.getHeightAtWorld(wx, wz), wz);
          }
          const bName = registry.entities.get(e.defId)?.displayName ?? e.defId;
          showToast(`【${bName}】建造完成！`);
        } else if (e.type === 'entity_spawned' && e.ownerId === 0 && latestSnapshot.tick > 5) {
          const d = registry.entities.get(e.defId);
          if (d?.kind === 'unit') sound.playTrainComplete();
        } else if (
          e.type === 'resource_depleted' &&
          world &&
          latestSnapshot.fogGrid[e.tileY * latestSnapshot.mapWidth + e.tileX] === FogState.VISIBLE
        ) {
          world.vfx.spawnBurst(
            e.tileX + 0.5,
            world.terrain.getHeightAtWorld(e.tileX + 0.5, e.tileY + 0.5),
            e.tileY + 0.5,
            0x2f855a,
            10,
            1.5,
            0.7,
          );
        } else if (e.type === 'entity_died' && world) {
          const wx = e.x / MILLI_TILE;
          const wz = e.y / MILLI_TILE;
          if (latestSnapshot.fogGrid[Math.floor(wz) * latestSnapshot.mapWidth + Math.floor(wx)] !== FogState.VISIBLE) continue;
          world.vfx.spawnBurst(wx, world.terrain.getHeightAtWorld(wx, wz), wz, 0xdc2626, 12, 1.8, 0.8);
        } else if (e.type === 'command_rejected' && e.playerId === 0) {
          sound.playError();
          showToast(e.reason === 'insufficient_resources' ? '资源不足！' : '目标位置无法建造！');
        }
      }
      world?.syncSnapshot(latestSnapshot, selectedIds);
      devDrawer.syncState(latestSnapshot, currentSpeed);
      updateHud();
    } else if (msg.type === 'replay') {
      const blob = new Blob([JSON.stringify(msg.replay, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `empire-replay-seed${msg.replay.seed}-t${latestSnapshot?.tick ?? 0}.json`;
      a.click();
      URL.revokeObjectURL(url);
      showToast('已导出确定性录像 JSON（可用 pnpm replay:doctor 诊断）');
    }
  };

  worker.postMessage(initMsg);
}

function startMatch(cfg: SkirmishLaunchConfig): void {
  const civName = registry.civilizations.get(cfg.playerCivId)?.displayName ?? cfg.playerCivId;
  const enemyName = registry.civilizations.get(cfg.enemyCivId)?.displayName ?? cfg.enemyCivId;
  const difficulty = { casual: '休闲', standard: '标准', hard: '困难', grandmaster: '宗师' }[cfg.aiDifficulty];
  launchWorkerSession(
    {
      type: 'init',
      seed: cfg.seed,
      playerCivId: cfg.playerCivId,
      enemyCivId: cfg.enemyCivId,
      aiDifficulty: cfg.aiDifficulty,
      templateId: cfg.templateId,
      mapSize: cfg.mapSize,
    },
    `${civName} 对阵 ${enemyName} · ${difficulty}`,
  );
}

function startScenario(scenarioId: SandboxScenarioId): void {
  const meta = SANDBOX_SCENARIOS.find((s) => s.id === scenarioId);
  devDrawer.setScenario(scenarioId);
  launchWorkerSession(
    {
      type: 'init_scenario',
      scenarioId,
      seed: currentMatchConfig.seed,
    },
    `沙盒场景：${meta?.name ?? scenarioId}（按 F9 开关调试台）`,
  );
}

async function bootstrap(): Promise<void> {
  syncOverlaySize();
  toastEl.textContent = '正在布置战场…';
  toastEl.classList.remove('hidden');

  // Mount crisp SVG glyphs into chrome
  const mountSvg = (id: string, key: Parameters<typeof hudIcon>[0]) => {
    const el = document.getElementById(id);
    if (el) el.innerHTML = hudIcon(key);
  };
  mountSvg('ico-food', 'food');
  mountSvg('ico-wood', 'wood');
  mountSvg('ico-gold', 'gold');
  mountSvg('ico-stone', 'stone');
  mountSvg('ico-pop', 'pop');
  mountSvg('ico-idle', 'idle');
  mountSvg('ico-tech-tree', 'techTree');
  mountSvg('ico-lobby', 'lobby');
  muteBtnEl.innerHTML = hudIcon('soundOn');
  const pauseBtn = document.querySelector<HTMLButtonElement>('.speed-btn[data-speed="0"]');
  if (pauseBtn) pauseBtn.innerHTML = hudIcon('pause');
  const centerTcBtn = document.getElementById('btn-center-tc');
  if (centerTcBtn) centerTcBtn.innerHTML = `${hudIcon('home')}<span>回城</span><kbd>H</kbd>`;
  const ecoTabBtn = vilBuildTabsEl.querySelector<HTMLButtonElement>('[data-tab="eco"]');
  const milTabBtn = vilBuildTabsEl.querySelector<HTMLButtonElement>('[data-tab="mil"]');
  if (ecoTabBtn) ecoTabBtn.innerHTML = `${hudIcon('ecoTab')}<span>经济</span>`;
  if (milTabBtn) milTabBtn.innerHTML = `${hudIcon('milTab')}<span>军事</span>`;

  await assets.init();
  bindInputEvents();

  const openTechTree = () => {
    const p0 = latestSnapshot?.players.find((p) => p.playerId === 0);
    if (p0) techTreeModal.toggle(p0.civId, p0.age, p0.researchedTechIds);
  };

  document.getElementById('btn-idle-vil')?.addEventListener('click', selectNextIdleVillager);
  document.getElementById('btn-center-tc')?.addEventListener('click', centerOnTownCenter);
  document.getElementById('btn-tech-tree')?.addEventListener('click', openTechTree);
  document.getElementById('civ-crest-btn')?.addEventListener('click', openTechTree);
  document.getElementById('btn-lobby')?.addEventListener('click', () => {
    lobbyModal.show(currentMatchConfig);
  });
  vilBuildTabsEl.querySelectorAll<HTMLButtonElement>('.cmd-seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const tab = btn.dataset.tab as 'eco' | 'mil' | undefined;
      if (!tab || tab === villagerBuildTab) return;
      villagerBuildTab = tab;
      pendingBuildDefId = null;
      world?.updateBuildGhost(0, 0, 2, 2, false);
      lastCommandKey = '';
      updateHud();
    });
  });
  muteBtnEl.addEventListener('click', () => {
    const muted = sound.toggleMute();
    muteBtnEl.innerHTML = hudIcon(muted ? 'soundOff' : 'soundOn');
    muteBtnEl.setAttribute('aria-pressed', String(muted));
    muteBtnEl.setAttribute('aria-label', muted ? '开启音效' : '静音');
  });
  document.querySelectorAll<HTMLButtonElement>('.speed-btn').forEach((btn) => {
    btn.addEventListener('click', () => setSpeed(Number(btn.dataset.speed)));
  });

  const params = new URLSearchParams(window.location.search);
  const devParam = params.get('dev');
  if (devParam === '1' || devParam === 'true') {
    devDrawer.show();
  }
  const scenarioParam = params.get('scenario');
  const validScenario = SANDBOX_SCENARIOS.find((s) => s.id === scenarioParam)?.id;
  if (validScenario) {
    startScenario(validScenario);
  } else {
    startMatch(currentMatchConfig);
  }

  let prevTime = performance.now();
  let fpsFrames = 0;
  let fpsAccum = 0;

  const loop = (now: number) => {
    const elapsed = (now - prevTime) / 1000;
    const dt = Math.min(0.1, elapsed);
    prevTime = now;
    fpsFrames++;
    fpsAccum += elapsed;
    if (fpsAccum >= 0.5) {
      fpsEl.textContent = `${Math.round(fpsFrames / fpsAccum)} FPS`;
      fpsFrames = 0;
      fpsAccum = 0;
    }

    if (world) {
      // Subtle edge-scrolling when pointer nears viewport border (disabled inside modals)
      if (pointerInsideWindow && !isModalOpen() && document.elementFromPoint(pointerClientX, pointerClientY) === canvas) {
        const edge = 10;
        const speedPx = 420 * dt;
        let dx = 0;
        let dy = 0;
        if (pointerClientX < edge) dx = speedPx;
        else if (pointerClientX > window.innerWidth - edge) dx = -speedPx;
        const topEdge = topBarEl.offsetHeight;
        if (pointerClientY >= topEdge && pointerClientY < topEdge + edge) dy = speedPx;
        else if (pointerClientY > window.innerHeight - edge) dy = -speedPx;
        if (dx !== 0 || dy !== 0) {
          world.cameraRig.panByScreenDelta(dx, dy, window.innerHeight);
        }
      }

      world.renderFrame(dt);
      const rect = canvas.getBoundingClientRect();
      world.renderWorldOverlay(overlayCtx, rect, selectedIds, currentHoverBadge);
      if (currentMap && latestSnapshot) {
        renderDebugOverlay(
          overlayCtx,
          rect,
          world,
          currentMap,
          latestSnapshot,
          registry,
          selectedIds,
          lastCursorWorld,
          devDrawer.getOverlayOptions(),
        );
      }
      if (minimap && latestSnapshot) {
        minimap.render(latestSnapshot, world.cameraRig, rect);
      }
    }
    requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
}

void bootstrap();
