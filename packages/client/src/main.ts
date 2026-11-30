import { assets, canvas, game, overlayCtx, registry, showBootFailure, showLoadingToast, showToast, syncOverlaySize, updateBootProgress } from './app/game-state.js';
import { bindHudControls, mountHudChrome } from './app/hud-controller.js';
import { bindInputEvents, scrollAtViewportEdge, selectNextIdleVillager } from './app/input-controller.js';
import { SessionController } from './app/session-controller.js';
import { renderDebugOverlay } from './render/debug-overlay.js';
import { readPresentedWorkload } from './render/perf-governor.js';
import type { WorldFrameTimings } from './render/world-renderer.js';
import { initTheme } from './ui/theme.js';

function startRenderLoop(session: SessionController): void {
  const fpsEl = document.getElementById('fps-badge')!;
  const diagnostics = fpsEl.parentElement!;
  diagnostics.setAttribute('aria-label', '渲染性能与对局同步信息');
  fpsEl.innerHTML = `
    <span class="map-perf-line"><span data-perf-rate title="FPS · 主线程每帧平均耗时"></span><span data-perf-tier title="Relief Tier"></span></span>
    <span data-perf-work title="每帧绘制调用 · 三角面数（千）"></span>
    <span class="map-perf-line"><span data-perf-size title="画布像素分辨率"></span><span data-perf-gpu></span></span>
    <span data-perf-stages></span>`;
  const rateEl = fpsEl.querySelector<HTMLElement>('[data-perf-rate]')!;
  const tierEl = fpsEl.querySelector<HTMLElement>('[data-perf-tier]')!;
  const workEl = fpsEl.querySelector<HTMLElement>('[data-perf-work]')!;
  const sizeEl = fpsEl.querySelector<HTMLElement>('[data-perf-size]')!;
  const gpuEl = fpsEl.querySelector<HTMLElement>('[data-perf-gpu]')!;
  const stagesEl = fpsEl.querySelector<HTMLElement>('[data-perf-stages]')!;
  const stageGuide = '平均每帧 ms · E 实体 · M 矩阵 · B 墙与骨骼合批 · G WebGL 提交（含反射） · U 叠层与小地图';
  stagesEl.title = stageGuide;
  const compassEl = document.querySelector<HTMLElement>('.map-compass');
  let lastCompassAzimuth = Number.NaN;
  let prevTime = performance.now();
  let diagnosticsWorld: typeof game.world;
  let sampleStart: number | undefined;
  let sampleFrames = 0;
  let sampleCpuMs = 0;
  let sampleUiMs = 0;
  let contextLost = false;
  let restorePending = false;
  let restoreNeedsResize = false;
  let lastFrameStamp = -Infinity;
  let renderState = 'waiting';
  canvas.dataset.renderState = renderState;
  const setRenderState = (state: string) => {
    if (renderState !== state) canvas.dataset.renderState = renderState = state;
  };
  const renderErrors = new Map<string, number>();
  const reportRenderError = (stage: string, error: unknown, now: number) => {
    if (now - (renderErrors.get(stage) ?? -Infinity) < 2000) return;
    renderErrors.set(stage, now);
    canvas.dataset.renderFault = `${stage}: ${error instanceof Error ? error.stack ?? error.message : String(error)}`.slice(0, 1200);
    console.error(`Battlefield render frame failed (${stage}).`, error);
  };
  const timings: WorldFrameTimings = { entityMs: 0, matrixMs: 0, batchMs: 0, webGlMs: 0 };
  const resetSample = (now: number) => {
    sampleStart = now;
    sampleFrames = sampleCpuMs = sampleUiMs = 0;
    timings.entityMs = timings.matrixMs = timings.batchMs = timings.webGlMs = 0;
  };
  const average = (ms: number) => (ms / sampleFrames).toFixed(1);
  const listeners = new AbortController();
  const options = { signal: listeners.signal };
  document.addEventListener('visibilitychange', () => { sampleStart = undefined; }, options);
  let cachedCanvasRect = canvas.getBoundingClientRect();
  const refreshCanvasRect = () => { cachedCanvasRect = canvas.getBoundingClientRect(); };
  window.addEventListener('resize', refreshCanvasRect, options);
  const resizeObserver = typeof ResizeObserver === 'undefined' ? undefined : new ResizeObserver(refreshCanvasRect);
  resizeObserver?.observe(canvas);

  // Every WorldRenderer uses this same renderer.domElement across session changes.
  canvas.addEventListener('webglcontextlost', event => {
    event.preventDefault();
    if (contextLost) return;
    contextLost = true;
    restorePending = false;
    restoreNeedsResize = false;
    setRenderState('context-lost');
    canvas.dataset.contextLostAt = new Date().toISOString();
    sampleStart = undefined;
    console.warn('Battlefield WebGL context lost. Waiting for restoration.');
    showToast('图形上下文已中断，正在等待恢复。', 'warn');
  }, options);
  canvas.addEventListener('webglcontextrestored', () => {
    contextLost = false;
    restorePending = true;
    restoreNeedsResize = true;
    setRenderState('restoring');
    canvas.dataset.contextRestoredAt = new Date().toISOString();
  }, options);

  const render = (now: number) => {
    const elapsed = (now - prevTime) / 1000;
    const dt = Math.min(0.1, elapsed);
    prevTime = now;
    const { world, currentMap, latestSnapshot, selectedIds, minimap } = game;
    let sample = world && !contextLost && !session.atHome && !diagnostics.hidden && !document.hidden;
    const frameStart = sample ? performance.now() : 0;
    let uiStart: number | undefined;
    if (world) {
      if (!session.atHome) scrollAtViewportEdge(dt, session);
      if (!contextLost) {
        try {
          if (restoreNeedsResize) {
            // Three.js and the lighting cache have rebound their GPU state.
            world.resize(window.innerWidth, window.innerHeight);
            syncOverlaySize();
            refreshCanvasRect();
            world.renderer.shadowMap.needsUpdate = true;
            restoreNeedsResize = false;
          }
          if (world.renderFrame(dt, sample ? timings : undefined)) {
            setRenderState('drawing');
            if (now - lastFrameStamp >= 500 || restorePending) {
              lastFrameStamp = now;
              canvas.dataset.renderAt = String(Math.round(now));
            }
            if (restorePending) {
              restorePending = false;
              showToast('战场画面已恢复。');
            }
          }
        } catch (error) {
          sample = false;
          setRenderState('frame-error');
          reportRenderError(restorePending ? 'restore' : 'world', error, now);
        }
      } else sample = false;
      if (compassEl && world.cameraRig.azimuth !== lastCompassAzimuth) {
        lastCompassAzimuth = world.cameraRig.azimuth;
        const deg = ((lastCompassAzimuth - Math.PI / 4) * 180) / Math.PI;
        compassEl.style.transform = Math.abs(deg) < 0.25 ? '' : `rotate(${deg.toFixed(1)}deg)`;
      }
      if (!session.atHome) {
        if (sample) uiStart = performance.now();
        if (cachedCanvasRect.width === 0 || cachedCanvasRect.height === 0) refreshCanvasRect();
        const rect = cachedCanvasRect;
        try {
          world.renderWorldOverlay(overlayCtx, rect, selectedIds, game.currentHoverBadge);
          if (currentMap && latestSnapshot) {
            renderDebugOverlay(
              overlayCtx, rect, world, currentMap, latestSnapshot, registry,
              selectedIds, game.lastCursorWorld, session.devDrawer.getOverlayOptions(),
            );
          }
        } catch (error) {
          reportRenderError('overlay', error, now);
        }
        try {
          if (minimap && latestSnapshot) minimap.render(latestSnapshot, world.cameraRig, rect);
        } catch (error) {
          reportRenderError('minimap', error, now);
        }
      }
    } else if (!contextLost) setRenderState('waiting');
    if (!sample || !world) {
      sampleStart = undefined;
    } else if (sampleStart === undefined || diagnosticsWorld !== world) {
      resetSample(now);
      diagnosticsWorld = world;
      rateEl.textContent = workEl.textContent = stagesEl.textContent = '';
      stagesEl.title = stageGuide;
      tierEl.textContent = `R${world.reliefTier}`;
      sizeEl.textContent = `${canvas.width}×${canvas.height}`;
      gpuEl.textContent = world.gpuLabel;
      gpuEl.title = world.gpuRenderer || world.gpuLabel;
    } else {
      const frameEnd = performance.now();
      sampleCpuMs += frameEnd - frameStart;
      if (uiStart !== undefined) sampleUiMs += frameEnd - uiStart;
      sampleFrames++;
      const sampleMs = now - sampleStart;
      if (sampleMs >= 500) {
        const { drawCalls, triangles } = readPresentedWorkload();
        const fps = Math.round(sampleFrames * 1000 / sampleMs);
        const cpuMs = average(sampleCpuMs);
        rateEl.textContent = `${fps} FPS CPU ${cpuMs}ms`;
        tierEl.textContent = `R${world.reliefTier}`;
        workEl.textContent = `Draws ${drawCalls}  Tri ${(triangles / 1000).toFixed(triangles < 100_000 ? 1 : 0)}k`;
        sizeEl.textContent = `${canvas.width}×${canvas.height}`;
        const stageText = `E${average(timings.entityMs)} M${average(timings.matrixMs)} B${average(timings.batchMs)} G${average(timings.webGlMs)} U${average(sampleUiMs)}`;
        stagesEl.textContent = stageText;
        stagesEl.title = `${stageText} · ${stageGuide}`;
        resetSample(now);
      }
    }
  };

  let frameId = 0;
  const loop = (now: number) => {
    if (listeners.signal.aborted) return;
    try {
      render(now);
    } catch (error) {
      sampleStart = undefined;
      reportRenderError('frame', error, now);
    } finally {
      if (!listeners.signal.aborted) frameId = requestAnimationFrame(loop);
    }
  };
  window.addEventListener('pagehide', event => {
    if (event.persisted) return;
    listeners.abort();
    resizeObserver?.disconnect();
    cancelAnimationFrame(frameId);
  }, options);
  frameId = requestAnimationFrame(loop);
}

async function bootstrap(): Promise<void> {
  initTheme();
  syncOverlaySize();
  updateBootProgress(14, '正在载入文明资料');
  showLoadingToast();
  mountHudChrome();
  const session = new SessionController();

  updateBootProgress(28, '正在读取美术资源目录');
  await assets.init({ preload: 'manifest-only' });
  updateBootProgress(48, '正在准备界面');
  bindInputEvents(session);
  bindHudControls({
    selectNextIdleVillager,
    openTechTree: () => session.openTechTree(),
    openLobby: () => session.openLobby(),
    setSpeed: (speed) => session.setSpeed(speed),
  });
  session.startFromUrl(new URLSearchParams(window.location.search));
  startRenderLoop(session);
}

void bootstrap().catch(showBootFailure);
