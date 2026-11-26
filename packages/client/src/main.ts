import {
  AGE_ORDER,
  GAIA_PLAYER_ID,
  MILLI_TILE,
  SIM_TPS,
  type EntityId,
  type EntityRenderState,
  type MapDocument,
  type RenderSnapshot,
  type SimCommand,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { AssetManager } from './assets/asset-manager.js';
import { MinimapRenderer } from './render/minimap.js';
import { WorldRenderer } from './render/world-renderer.js';
import type { ClientToWorkerMsg, WorkerToClientMsg } from './worker/sim.worker.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const assets = new AssetManager();

const canvas = document.getElementById('game-canvas') as HTMLCanvasElement;
const minimapCanvas = document.getElementById('minimap-canvas') as HTMLCanvasElement;
const selBoxEl = document.getElementById('selection-box') as HTMLDivElement;
const toastEl = document.getElementById('toast-banner') as HTMLDivElement;

const resFoodEl = document.getElementById('res-food')!;
const resWoodEl = document.getElementById('res-wood')!;
const resGoldEl = document.getElementById('res-gold')!;
const resStoneEl = document.getElementById('res-stone')!;
const resPopEl = document.getElementById('res-pop')!;
const idleCountEl = document.getElementById('idle-vil-count')!;
const civBadgeEl = document.getElementById('civ-badge')!;
const ageBadgeEl = document.getElementById('age-badge')!;
const clockEl = document.getElementById('match-clock')!;
const fpsEl = document.getElementById('fps-badge')!;
const hashEl = document.getElementById('hash-readout')!;
const selTitleEl = document.getElementById('sel-title')!;
const selSubEl = document.getElementById('sel-sub')!;
const selStatsEl = document.getElementById('sel-stats')!;
const selQueueEl = document.getElementById('sel-queue')!;
const selGridEl = document.getElementById('sel-grid')!;
const cmdGridEl = document.getElementById('command-grid')!;
const civSelectEl = document.getElementById('civ-select') as HTMLSelectElement;

let worker: Worker | null = null;
let world: WorldRenderer | null = null;
let minimap: MinimapRenderer | null = null;
let currentMap: MapDocument | null = null;
let latestSnapshot: RenderSnapshot | null = null;

const selectedIds = new Set<EntityId>();
const controlGroups = new Map<number, EntityId[]>();
let pendingBuildDefId: string | null = null;
let idleCycleIdx = 0;
let toastTimer: number | null = null;
let matchSeed = 202611;

function showToast(text: string): void {
  toastEl.textContent = text;
  toastEl.classList.remove('hidden');
  if (toastTimer !== null) window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toastEl.classList.add('hidden'), 2600);
}

function sendCommand(command: SimCommand): void {
  if (!worker) return;
  const msg: ClientToWorkerMsg = { type: 'command', command };
  worker.postMessage(msg);
}

function setSpeed(speed: number): void {
  if (!worker) return;
  const msg: ClientToWorkerMsg = { type: 'set_speed', speed };
  worker.postMessage(msg);
  document.querySelectorAll<HTMLButtonElement>('.speed-btn').forEach((b) => {
    b.classList.toggle('active', Number(b.dataset.speed) === speed);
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

function formatCost(cost?: { food: number; wood: number; gold: number; stone: number }): string {
  if (!cost) return '';
  const parts: string[] = [];
  if (cost.food > 0) parts.push(`${cost.food}食`);
  if (cost.wood > 0) parts.push(`${cost.wood}木`);
  if (cost.gold > 0) parts.push(`${cost.gold}金`);
  if (cost.stone > 0) parts.push(`${cost.stone}石`);
  return parts.join(' ');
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
  civBadgeEl.textContent = civ?.displayName ?? p0.civId;
  ageBadgeEl.textContent = registry.ages.get(p0.age)?.displayName ?? p0.age;

  const totalSec = Math.floor(latestSnapshot.tick / SIM_TPS);
  const mm = String(Math.floor(totalSec / 60)).padStart(2, '0');
  const ss = String(totalSec % 60).padStart(2, '0');
  clockEl.textContent = `${mm}:${ss}`;
  hashEl.textContent = `HASH: 0x${latestSnapshot.stateHash.toString(16).padStart(8, '0')}`;

  // Prune dead entities from selection
  const aliveSet = new Set(latestSnapshot.entities.map((e) => e.id));
  for (const id of Array.from(selectedIds)) {
    if (!aliveSet.has(id)) selectedIds.delete(id);
  }

  const sel = getSelectedEntities();
  if (sel.length === 0) {
    selTitleEl.textContent = '未选中目标';
    selSubEl.textContent = '左键点选 / 框选单位或建筑';
    selStatsEl.innerHTML = '';
    selQueueEl.innerHTML = '';
    selGridEl.innerHTML = '';
    cmdGridEl.innerHTML = '';
    return;
  }

  const first = sel[0]!;
  const def = registry.entities.get(first.defId);

  if (sel.length === 1) {
    selTitleEl.textContent = def?.displayName ?? first.defId;
    selSubEl.textContent =
      first.ownerId === 0 ? '我方控制' : first.ownerId === GAIA_PLAYER_ID ? '自然资源' : '敌方势力';

    const pct = Math.max(0, Math.min(100, Math.round((first.hp / Math.max(1, first.maxHp)) * 100)));
    let extra = '';
    if (first.resourceRemaining !== undefined) {
      extra = `<div>剩余储量：<strong>${first.resourceRemaining}</strong></div>`;
    } else if (first.carryAmount && first.carryAmount > 0) {
      extra = `<div>携带资源：<strong>${first.carryAmount}</strong> (${first.carryType})</div>`;
    } else if (first.constructionProgress !== undefined && first.constructionProgress < 1) {
      extra = `<div>建造进度：<strong>${Math.round(first.constructionProgress * 100)}%</strong></div>`;
    } else {
      extra = `<div>状态：${first.action}</div>`;
    }

    selStatsEl.innerHTML = `
      <div>生命：<strong>${first.hp} / ${first.maxHp}</strong></div>
      <div class="hp-track"><div class="hp-fill" style="width:${pct}%"></div></div>
      ${extra}
    `;

    selQueueEl.innerHTML = (first.productionQueue ?? [])
      .map((q) => {
        const p = Math.round((q.progressTicks / q.totalTicks) * 100);
        const label =
          q.kind === 'unit'
            ? registry.entities.get(q.id)?.displayName ?? q.id
            : q.kind === 'tech'
              ? registry.techs.get(q.id)?.displayName ?? q.id
              : registry.ages.get(q.id as 'feudal')?.displayName ?? q.id;
        return `<div class="queue-pill">队列：${label} (${p}%)</div>`;
      })
      .join('');
    selGridEl.innerHTML = '';
  } else {
    selTitleEl.textContent = `已框选 ${sel.length} 个单位`;
    selSubEl.textContent = '右键地面移动 · 右键资源采集 · 右键敌人攻击';
    selStatsEl.innerHTML = '';
    selQueueEl.innerHTML = '';
    selGridEl.innerHTML = sel
      .slice(0, 18)
      .map((u) => {
        const d = registry.entities.get(u.defId);
        return `<span class="unit-chip">${d?.displayName ?? u.defId} (${u.hp})</span>`;
      })
      .join('');
  }

  renderCommandButtons(sel, p0);
}

let lastCommandKey = '';
function renderCommandButtons(
  sel: EntityRenderState[],
  p0: RenderSnapshot['players'][number],
): void {
  const first = sel[0];
  if (!first || first.ownerId !== 0) {
    if (lastCommandKey !== 'none') {
      cmdGridEl.innerHTML = '';
      lastCommandKey = 'none';
    }
    return;
  }

  const hasVillager = sel.some((e) => e.defId === 'villager');
  const isSingleBuilding = sel.length === 1 && first.kind === 'building' && (first.constructionProgress ?? 1) >= 1;
  const cmdKey = `${isSingleBuilding ? first.id : 'multi'}:${hasVillager}:${p0.age}:${pendingBuildDefId ?? ''}:${p0.researchedTechIds.join(',')}`;
  if (cmdKey === lastCommandKey) return;
  lastCommandKey = cmdKey;

  cmdGridEl.innerHTML = '';
  const addBtn = (title: string, cost: string, onClick: () => void, active = false) => {
    const btn = document.createElement('button');
    btn.className = `cmd-btn${active ? ' active' : ''}`;
    btn.innerHTML = `<span class="cmd-btn-title">${title}</span><span class="cmd-btn-cost">${cost}</span>`;
    btn.addEventListener('click', onClick);
    cmdGridEl.appendChild(btn);
  };

  if (isSingleBuilding) {
    const bDef = registry.entities.get(first.defId);
    for (const uId of bDef?.production?.trainableIds ?? []) {
      const uDef = registry.entities.get(uId);
      if (!uDef || AGE_ORDER.indexOf(uDef.age) > AGE_ORDER.indexOf(p0.age)) continue;
      addBtn(`训练 ${uDef.displayName}`, formatCost(uDef.cost), () => {
        sendCommand({ type: 'train', playerId: 0, buildingId: first.id, unitDefId: uId, count: 1 });
      });
    }
    for (const techId of bDef?.production?.researchableIds ?? []) {
      const tDef = registry.techs.get(techId);
      if (!tDef || p0.researchedTechIds.includes(techId)) continue;
      if (AGE_ORDER.indexOf(tDef.age) > AGE_ORDER.indexOf(p0.age)) continue;
      addBtn(`研发 ${tDef.displayName}`, formatCost(tDef.cost), () => {
        sendCommand({ type: 'research', playerId: 0, buildingId: first.id, techId });
      });
    }
    if (bDef?.production?.canAdvanceAge) {
      const nextAgeIdx = AGE_ORDER.indexOf(p0.age) + 1;
      const nextAge = AGE_ORDER[nextAgeIdx];
      if (nextAge) {
        const ageDef = registry.ages.get(nextAge);
        if (ageDef) {
          addBtn(`升级至${ageDef.displayName}`, formatCost(ageDef.advanceCost), () => {
            sendCommand({ type: 'advance_age', playerId: 0, buildingId: first.id, targetAge: nextAge });
          });
        }
      }
    }
  } else if (hasVillager) {
    const buildables = ['house', 'lumber_camp', 'mill', 'mining_camp', 'barracks', 'watch_tower'];
    for (const bId of buildables) {
      const bDef = registry.entities.get(bId);
      if (!bDef || AGE_ORDER.indexOf(bDef.age) > AGE_ORDER.indexOf(p0.age)) continue;
      addBtn(
        `建造 ${bDef.displayName}`,
        formatCost(bDef.cost),
        () => {
          pendingBuildDefId = pendingBuildDefId === bId ? null : bId;
          lastCommandKey = '';
          if (pendingBuildDefId) {
            showToast(`建造模式：左键空地放置【${bDef.displayName}】，右键取消`);
          }
          updateHud();
        },
        pendingBuildDefId === bId,
      );
    }
    addBtn('停止行动 [S]', '清空当前指令', () => {
      sendCommand({ type: 'stop', playerId: 0, entityIds: sel.map((e) => e.id) });
    });
  } else {
    addBtn('方阵 [Box]', '前排近战 / 后排远程', () => {
      sendCommand({ type: 'set_formation', playerId: 0, entityIds: sel.map((e) => e.id), formation: 'box' });
      showToast('已切换为【方阵】');
    });
    addBtn('散阵 [Spread]', '拉开间距躲避投石车', () => {
      sendCommand({ type: 'set_formation', playerId: 0, entityIds: sel.map((e) => e.id), formation: 'staggered' });
      showToast('已切换为【散阵】');
    });
    addBtn('停止行动 [S]', '原地待命', () => {
      sendCommand({ type: 'stop', playerId: 0, entityIds: sel.map((e) => e.id) });
    });
  }
}

function pickEntityAtScreen(clientX: number, clientY: number): EntityRenderState | null {
  if (!latestSnapshot || !world) return null;
  const rect = canvas.getBoundingClientRect();
  let best: EntityRenderState | null = null;
  let bestDistPx = 38;

  for (const e of latestSnapshot.entities) {
    const pos = world.getEntityWorldPosition(e.id);
    if (!pos) continue;
    pos.y += e.kind === 'building' ? 0.9 : 0.4;
    const sp = world.cameraRig.projectWorldToScreen(pos, rect);
    const d = Math.hypot(sp.x - clientX, sp.y - clientY);
    const hitRadius = e.kind === 'building' ? 56 : 28;
    if (d < hitRadius && d < bestDistPx) {
      bestDistPx = d;
      best = e;
    }
  }
  return best;
}

function bindInputEvents(): void {
  let dragMode: 'none' | 'select' | 'pan' = 'none';
  let startX = 0;
  let startY = 0;
  let lastPanX = 0;
  let lastPanY = 0;

  canvas.addEventListener('contextmenu', (e) => e.preventDefault());

  canvas.addEventListener('pointerdown', (ev) => {
    if (!world || !latestSnapshot) return;
    const rect = canvas.getBoundingClientRect();

    if (ev.button === 1) {
      dragMode = 'pan';
      lastPanX = ev.clientX;
      lastPanY = ev.clientY;
      return;
    }

    if (ev.button === 0) {
      // Confirm building placement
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
          sendCommand({
            type: 'build',
            playerId: 0,
            builderIds: builders,
            buildingDefId: pendingBuildDefId,
            tileX: Math.max(1, tileX),
            tileY: Math.max(1, tileY),
          });
          world.spawnOrderPulse(worldPt.x, worldPt.z, 0xf6e05e);
        }
        pendingBuildDefId = null;
        world.updateBuildGhost(0, 0, 2, 2, false);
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
      if (pendingBuildDefId) {
        pendingBuildDefId = null;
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

      // Building rally point
      if (sel.every((e) => e.kind === 'building')) {
        sendCommand({
          type: 'set_rally',
          playerId: 0,
          buildingIds: sel.map((e) => e.id),
          target: targetMilli,
          targetEntityId: targetEntity?.id,
        });
        world.spawnOrderPulse(targetMilli.x / MILLI_TILE, targetMilli.y / MILLI_TILE, 0xf6e05e);
        return;
      }

      const unitIds = sel.filter((e) => e.kind === 'unit').map((e) => e.id);
      if (unitIds.length === 0) return;

      if (targetEntity && targetEntity.kind === 'resource') {
        const vils = sel.filter((e) => e.defId === 'villager').map((e) => e.id);
        if (vils.length > 0) {
          sendCommand({ type: 'gather', playerId: 0, entityIds: vils, resourceEntityId: targetEntity.id });
          world.spawnOrderPulse(targetEntity.x / MILLI_TILE, targetEntity.y / MILLI_TILE, 0x38bdf8);
          return;
        }
      }

      if (targetEntity && targetEntity.ownerId >= 0 && targetEntity.ownerId !== 0) {
        sendCommand({ type: 'attack_target', playerId: 0, entityIds: unitIds, targetEntityId: targetEntity.id });
        world.spawnOrderPulse(targetEntity.x / MILLI_TILE, targetEntity.y / MILLI_TILE, 0xef4444);
        return;
      }

      sendCommand({ type: 'move', playerId: 0, entityIds: unitIds, target: targetMilli });
      world.spawnOrderPulse(targetMilli.x / MILLI_TILE, targetMilli.y / MILLI_TILE, 0x48bb78);
    }
  });

  window.addEventListener('pointermove', (ev) => {
    if (!world) return;
    const rect = canvas.getBoundingClientRect();

    if (pendingBuildDefId) {
      const pt = world.cameraRig.screenToWorld(ev.clientX, ev.clientY, rect);
      const bDef = registry.entities.get(pendingBuildDefId);
      if (pt && bDef) {
        const wt = bDef.footprint.tilesX ?? 2;
        const ht = bDef.footprint.tilesY ?? 2;
        world.updateBuildGhost(Math.floor(pt.x - wt * 0.5), Math.floor(pt.z - ht * 0.5), wt, ht, true);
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
        if (hit) selectedIds.add(hit.id);
      } else {
        const minX = Math.min(startX, ev.clientX);
        const maxX = Math.max(startX, ev.clientX);
        const minY = Math.min(startY, ev.clientY);
        const maxY = Math.max(startY, ev.clientY);

        for (const e of latestSnapshot.entities) {
          if (e.ownerId !== 0 || e.kind !== 'unit') continue;
          const pos = world.getEntityWorldPosition(e.id);
          if (!pos) continue;
          const sp = world.cameraRig.projectWorldToScreen(pos, rect);
          if (sp.x >= minX && sp.x <= maxX && sp.y >= minY && sp.y <= maxY) {
            selectedIds.add(e.id);
          }
        }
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
    world?.cameraRig.setKey(ev.code, true);

    if (ev.code === 'KeyH') {
      centerOnTownCenter();
    } else if (ev.code === 'Period') {
      selectNextIdleVillager();
    } else if (ev.code === 'Escape') {
      pendingBuildDefId = null;
      world?.updateBuildGhost(0, 0, 2, 2, false);
      lastCommandKey = '';
      updateHud();
    } else if (ev.code === 'KeyS' && selectedIds.size > 0) {
      const own = getSelectedEntities().filter((e) => e.ownerId === 0);
      if (own.length > 0) sendCommand({ type: 'stop', playerId: 0, entityIds: own.map((e) => e.id) });
    } else if (ev.code.startsWith('Digit')) {
      const num = Number(ev.code.slice(5));
      if (num >= 1 && num <= 9) {
        if (ev.ctrlKey) {
          controlGroups.set(num, Array.from(selectedIds));
          showToast(`已编队至 [${num}]`);
        } else {
          const ids = controlGroups.get(num);
          if (ids && ids.length > 0) {
            selectedIds.clear();
            for (const id of ids) selectedIds.add(id);
            lastCommandKey = '';
            updateHud();
          }
        }
      }
    }
  });

  window.addEventListener('keyup', (ev) => {
    world?.cameraRig.setKey(ev.code, false);
  });

  window.addEventListener('resize', () => {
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
  lastCommandKey = '';
  updateHud();
}

function startMatch(playerCivId: string, seed: number): void {
  if (worker) worker.terminate();
  if (world) {
    world.dispose();
    world = null;
  }
  selectedIds.clear();
  pendingBuildDefId = null;
  lastCommandKey = '';

  worker = new Worker(new URL('./worker/sim.worker.ts', import.meta.url), { type: 'module' });
  worker.onmessage = (ev: MessageEvent<WorkerToClientMsg>) => {
    const msg = ev.data;
    if (msg.type === 'ready') {
      currentMap = msg.map;
      latestSnapshot = msg.snapshot;
      world = new WorldRenderer(canvas, currentMap, assets);
      minimap = new MinimapRenderer(minimapCanvas, currentMap, (tx, ty) => {
        world?.cameraRig.focusOnTile(tx, ty);
      });
      // Select player's starting Town Center & focus camera on it
      const tc = latestSnapshot.entities.find((e) => e.ownerId === 0 && e.defId === 'town_center');
      if (tc) {
        selectedIds.add(tc.id);
        world.cameraRig.focusOnTile(tc.x / MILLI_TILE, tc.y / MILLI_TILE);
      }
      world.syncSnapshot(latestSnapshot, selectedIds);
      updateHud();
      showToast(`欢迎来到《代号：帝国》—— 已加载 Blender 5.3.0 3D 资产与确定性 20 TPS 模拟核`);
    } else if (msg.type === 'snapshot') {
      latestSnapshot = msg.snapshot;
      for (const e of latestSnapshot.events) {
        if (e.type === 'age_advanced' && e.playerId === 0) {
          showToast(`帝国晋升至【${registry.ages.get(e.newAge)?.displayName ?? e.newAge}】！`);
        } else if (e.type === 'building_completed' && e.ownerId === 0) {
          const bName = registry.entities.get(e.defId)?.displayName ?? e.defId;
          showToast(`【${bName}】建造完成！`);
        }
      }
      world?.syncSnapshot(latestSnapshot, selectedIds);
      updateHud();
    }
  };

  const enemyPool = ['steppe_khanate', 'xuanyao_dynasty', 'crescent_sultanate', 'aegis_kingdom'];
  const enemyCivId = enemyPool.find((c) => c !== playerCivId) ?? 'steppe_khanate';
  const initMsg: ClientToWorkerMsg = {
    type: 'init',
    seed,
    playerCivId,
    enemyCivId,
    templateId: 'open_plains',
  };
  worker.postMessage(initMsg);
}

async function bootstrap(): Promise<void> {
  await assets.init();
  bindInputEvents();

  document.getElementById('btn-idle-vil')?.addEventListener('click', selectNextIdleVillager);
  document.getElementById('btn-center-tc')?.addEventListener('click', centerOnTownCenter);
  document.querySelectorAll<HTMLButtonElement>('.speed-btn').forEach((btn) => {
    btn.addEventListener('click', () => setSpeed(Number(btn.dataset.speed)));
  });
  document.getElementById('btn-new-match')?.addEventListener('click', () => {
    matchSeed += 73;
    startMatch(civSelectEl.value, matchSeed);
  });
  civSelectEl.addEventListener('change', () => {
    matchSeed += 17;
    startMatch(civSelectEl.value, matchSeed);
  });

  startMatch(civSelectEl.value, matchSeed);

  let prevTime = performance.now();
  let fpsFrames = 0;
  let fpsAccum = 0;

  const loop = (now: number) => {
    const dt = Math.min(0.05, (now - prevTime) / 1000);
    prevTime = now;
    fpsFrames++;
    fpsAccum += dt;
    if (fpsAccum >= 0.5) {
      fpsEl.textContent = `${Math.round(fpsFrames / fpsAccum)} FPS`;
      fpsFrames = 0;
      fpsAccum = 0;
    }

    if (world) {
      world.renderFrame(dt);
      if (minimap && latestSnapshot) {
        minimap.render(latestSnapshot, world.cameraRig, canvas.getBoundingClientRect());
      }
    }
    requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
}

void bootstrap();
