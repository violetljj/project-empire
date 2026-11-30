import { setTimeout as delay } from 'node:timers/promises';

const house = '#command-grid button[aria-label^="房屋"]:not(:disabled):not(.cant-afford)';

export async function installVillagerProbe(page) {
  await page.addInitScript(() => {
    const devtools = window.__THREE_DEVTOOLS__ ??= new EventTarget();
    const scenes = new Set();
    devtools.addEventListener('observe', event => {
      if (event.detail?.isScene) scenes.add(new WeakRef(event.detail));
    });
    // Scene observations are in construction order. Screen-space effect scenes
    // have no unit counter; the newest world supersedes a previous sandbox.
    window.__empireQaWorldScene = () => {
      let world;
      for (const reference of scenes) {
        const scene = reference.deref();
        if (!scene) scenes.delete(reference);
        else if (Number.isInteger(scene.userData.visibleUnitCount)) world = scene;
      }
      return world;
    };
    window.__empireQaBuildPreview = () => {
      for (const reference of scenes) {
        const scene = reference.deref();
        if (!scene) { scenes.delete(reference); continue; }
        const preview = scene.getObjectByName('Construction previews');
        if (preview?.visible) return true;
      }
      return false;
    };
  });
}

// Watch actual draw submissions for the hologram's validity uniform and relief attribute.
// Checking the active build button alone misses an invisible or broken world preview.
function rendersBuildPreview() {
  const gl = window.__empireQaGameContext;
  if (!gl) throw new Error('Villager preview requires the battlefield WebGL context');
  const programs = new Map();
  const previousProgram = gl.useProgram;
  const previousDraw = gl.drawElements;
  let current = gl.getParameter(gl.CURRENT_PROGRAM), drew = false;
  const programDescriptor = Object.getOwnPropertyDescriptor(gl, 'useProgram');
  const drawDescriptor = Object.getOwnPropertyDescriptor(gl, 'drawElements');
  gl.useProgram = function(program) {
    previousProgram.call(this, program);
    current = program;
  };
  gl.drawElements = function(mode, count, type, offset) {
    if (current && count > 0 && !drew) {
      if (!programs.has(current)) programs.set(current,
        gl.getUniformLocation(current, 'valid') !== null && gl.getAttribLocation(current, 'relief') >= 0);
      drew = programs.get(current);
    }
    previousDraw.call(this, mode, count, type, offset);
  };
  // Observe a complete game frame, independent of which rAF callback was queued first.
  return new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))).then(() => drew)
    .finally(() => {
      if (programDescriptor) Object.defineProperty(gl, 'useProgram', programDescriptor); else delete gl.useProgram;
      if (drawDescriptor) Object.defineProperty(gl, 'drawElements', drawDescriptor); else delete gl.drawElements;
    });
}

function readSelection(houseSelector) {
  const visible = el => Boolean(el?.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && el.getClientRects().length);
  const title = document.querySelector('#sel-title');
  const tabs = document.querySelector('#vil-build-tabs');
  const houseButton = document.querySelector(houseSelector);
  const canvas = document.querySelector('#game-canvas');
  const rect = canvas.getBoundingClientRect();
  // Idle-villager selection centres the camera on friendly terrain.
  const x = rect.left + rect.width * .52, y = rect.top + rect.height * .51;
  return {
    title: title?.textContent.trim(), panel: visible(document.querySelector('#selection-panel')) && visible(title),
    tabs: visible(tabs) && [...tabs.querySelectorAll('button')].some(visible),
    house: visible(houseButton), armed: houseButton?.getAttribute('aria-pressed') === 'true',
    toast: document.querySelector('#toast-banner:not(.hidden)')?.textContent ?? '',
    ghost: window.__empireQaBuildPreview(),
    worldPoint: document.elementFromPoint(x, y) === canvas ? { x, y } : null,
  };
}

function planGather() {
  const { map, snapshot, lastGather } = window.__empireQaBattlefield;
  const player = snapshot.players.find(p => p.playerId === snapshot.viewerPlayerId);
  const idle = snapshot.entities.filter(e => player.idleVillagerIds.includes(e.id));
  if (!idle.length) throw new Error('Villager gathering needs an idle local villager');
  const resources = snapshot.entities.filter(e => e.kind === 'resource' && e.resourceRemaining > 0
    && /_tree$|_mine$|^berry_bush$/.test(e.defId)
    && snapshot.fogGrid[Math.floor(e.y / 1000) * map.width + Math.floor(e.x / 1000)] === 2);
  const distance = e => Math.min(...idle.map(v => Math.hypot(e.x - v.x, e.y - v.y)));
  resources.sort((a, b) => distance(a) - distance(b));
  const target = resources[0];
  if (!target) throw new Error('No visible harvestable tree, mine or berries near the starting villagers');

  // Navigate using the chart's visible map extent so the test also works at narrow aspect ratios.
  // The HUD may rotate or squash the chart (desktop shows it as an isometric diamond): map through its transform.
  const minimap = document.querySelector('#minimap-canvas'), bounds = minimap.getBoundingClientRect();
  const w = minimap.clientWidth, h = minimap.clientHeight, transform = getComputedStyle(minimap).transform;
  const m = new DOMMatrix(transform === 'none' ? undefined : transform);
  const scale = Math.min(w / map.width, h / map.height);
  const lx = (w - map.width * scale) / 2 + target.x / 1000 * scale - w / 2;
  const ly = (h - map.height * scale) / 2 + target.y / 1000 * scale - h / 2;
  const x = bounds.left + bounds.width / 2 + m.a * lx + m.c * ly;
  const y = bounds.top + bounds.height / 2 + m.b * lx + m.d * ly;
  if (document.elementFromPoint(x, y) !== minimap) throw new Error('Minimap is covered at the gathering site');
  return {
    x, y, target: target.id, defId: target.defId, idle: idle.map(v => ({id:v.id, carried:v.carryAmount ?? 0})),
    viewer: snapshot.viewerPlayerId, sequence: lastGather?.sequence ?? 0,
  };
}

// Executed in the page against the sim worker's actual response and the selected unit's HUD.
export function readGatherResult(plan, battlefield = window.__empireQaBattlefield, hud = document) {
  const { lastGather: order, snapshot } = battlefield;
  if (!order || order.sequence <= plan.sequence) return { reason: 'No gather order from the resource right-click' };
  const before = plan.idle.find(e => order.entityIds.length === 1 && e.id === order.entityIds[0]);
  if (!before || order.playerId !== plan.viewer || order.resourceEntityId !== plan.target) {
    return { reason: 'Gather order did not target the planned resource with the selected idle villager', order };
  }
  const worker = snapshot.entities.find(e => e.id === before.id);
  const carried = worker?.carryAmount ?? 0;
  const status = hud.querySelector('#selection-panel .sel-status-line')?.textContent.trim();
  const load = hud.querySelector('#selection-panel [data-stat="carry"] > span:last-of-type, #selection-panel [title="当前携带资源"] > span:last-child')?.textContent.trim();
  const meter = hud.querySelector('#selection-panel [data-stat="carry"] > meter');
  const resourceName = { food: '食物', wood: '木材', gold: '黄金', stone: '石材' }[worker?.carryType];
  const loadMatches = meter?.max === undefined ? load === `${carried} ${resourceName}`
    : meter.value === carried && Number.isInteger(meter.max) && carried <= meter.max
      && load === `${carried} / ${meter.max} ${resourceName}`;
  const actual = { worker: worker?.id, action: worker?.action, target: worker?.interactTargetId, resource: plan.defId,
    carried, type: worker?.carryType, status, load, tick: snapshot.tick, commandTick: order.tick };
  if (snapshot.tick > order.tick && worker?.action === 'gathering' && worker.interactTargetId === plan.target
      && resourceName && carried > before.carried && status?.includes('采集')
      && loadMatches) return { actual };
  return { reason: 'Awaiting a resource load and gathering feedback in the selected villager HUD', ...actual };
}

export async function exerciseVillager(page, beforeGather) {
  await page.click('#btn-idle-vil');
  const selected = await page.evaluate(readSelection, house);
  if (selected.title !== '村民' || !selected.panel || !selected.tabs || !selected.house || !selected.worldPoint) {
    throw new Error('Idle villager selection/build commands unavailable: ' + JSON.stringify(selected));
  }
  await page.click(house);
  await page.move(selected.worldPoint.x, selected.worldPoint.y);
  const armed = await page.evaluate(readSelection, house);
  if (!armed.armed || !armed.ghost || !armed.toast.includes('放置【房屋】') || !await page.evaluate(rendersBuildPreview)) {
    throw new Error('House placement did not display its hologram: ' + JSON.stringify(armed));
  }
  const dialog = await page.evaluate(() => document.querySelector('dialog[open]')?.id);
  if (dialog) throw new Error('Unexpected open dialog before cancelling the building preview: #' + dialog);
  await page.press('Escape');
  const cleared = await page.evaluate(readSelection, house);
  if (cleared.armed || cleared.ghost || await page.evaluate(rendersBuildPreview)) {
    throw new Error('Escape did not dismiss the house placement preview');
  }

  const plan = await page.evaluate(planGather);
  await page.clickAt(plan.x, plan.y);
  const point = await page.evaluate(() => {
    const canvas = document.querySelector('#game-canvas'), r = canvas.getBoundingClientRect();
    const x = r.left + r.width / 2, y = r.top + r.height * .478;
    if (document.elementFromPoint(x, y) !== canvas) throw new Error('Battlefield is covered at the resource');
    return { x, y };
  });
  if (beforeGather) await beforeGather(page);
  await page.clickAt(point.x, point.y, 'right');
  const deadline = performance.now() + 15_000;
  let last;
  do {
    last = await page.evaluate(readGatherResult, plan);
    if (last.actual) return { selection: selected.title, preview: '房屋', cancelled: true, gather: last.actual };
    if (last.order) break;
    await delay(150);
  } while (performance.now() < deadline);
  throw new Error('Villager gathering failed: ' + JSON.stringify({ expectedTarget: plan.target, ...last }));
}
