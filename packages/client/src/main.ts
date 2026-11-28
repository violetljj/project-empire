import { assets, canvas, game, overlayCtx, registry, showBootFailure, showLoadingToast, syncOverlaySize, updateBootProgress } from './app/game-state.js';
import { bindHudControls, mountHudChrome } from './app/hud-controller.js';
import { bindInputEvents, scrollAtViewportEdge, selectNextIdleVillager } from './app/input-controller.js';
import { SessionController } from './app/session-controller.js';
import { renderDebugOverlay } from './render/debug-overlay.js';
import { readPresentedWorkload } from './render/perf-governor.js';
import { initTheme } from './ui/theme.js';

function startRenderLoop(session: SessionController): void {
  const fpsEl = document.getElementById('fps-badge')!;
  const diagnostics = fpsEl.parentElement!;
  diagnostics.setAttribute('aria-label', '渲染性能与对局同步信息');
  fpsEl.innerHTML = `
    <span class="map-perf-line"><span data-perf-rate title="FPS · 主线程每帧平均耗时"></span><span data-perf-tier title="Relief Tier"></span></span>
    <span data-perf-work title="每帧绘制调用 · 三角面数（千）"></span>
    <span class="map-perf-line"><span data-perf-size title="画布像素分辨率"></span><span data-perf-gpu></span></span>`;
  const rateEl = fpsEl.querySelector<HTMLElement>('[data-perf-rate]')!;
  const tierEl = fpsEl.querySelector<HTMLElement>('[data-perf-tier]')!;
  const workEl = fpsEl.querySelector<HTMLElement>('[data-perf-work]')!;
  const sizeEl = fpsEl.querySelector<HTMLElement>('[data-perf-size]')!;
  const gpuEl = fpsEl.querySelector<HTMLElement>('[data-perf-gpu]')!;
  const compassEl = document.querySelector<HTMLElement>('.map-compass');
  let lastCompassAzimuth = Number.NaN;
  let prevTime = performance.now();
  let diagnosticsWorld: typeof game.world;
  let sampleStart: number | undefined;
  let sampleFrames = 0;
  let sampleCpuMs = 0;
  document.addEventListener('visibilitychange', () => { sampleStart = undefined; });
  let cachedCanvasRect = canvas.getBoundingClientRect();
  const refreshCanvasRect = () => { cachedCanvasRect = canvas.getBoundingClientRect(); };
  window.addEventListener('resize', refreshCanvasRect);
  if (typeof ResizeObserver !== 'undefined') new ResizeObserver(refreshCanvasRect).observe(canvas);

  const loop = (now: number) => {
    const elapsed = (now - prevTime) / 1000;
    const dt = Math.min(0.1, elapsed);
    prevTime = now;
    const { world, currentMap, latestSnapshot, selectedIds, minimap } = game;
    const sample = world && !session.atHome && !diagnostics.hidden && !document.hidden;
    const frameStart = sample ? performance.now() : 0;
    if (world) {
      if (!session.atHome) scrollAtViewportEdge(dt, session);
      world.renderFrame(dt);
      if (compassEl && world.cameraRig.azimuth !== lastCompassAzimuth) {
        lastCompassAzimuth = world.cameraRig.azimuth;
        const deg = ((lastCompassAzimuth - Math.PI / 4) * 180) / Math.PI;
        compassEl.style.transform = Math.abs(deg) < 0.25 ? '' : `rotate(${deg.toFixed(1)}deg)`;
      }
      if (!session.atHome) {
        if (cachedCanvasRect.width === 0 || cachedCanvasRect.height === 0) refreshCanvasRect();
        const rect = cachedCanvasRect;
        world.renderWorldOverlay(overlayCtx, rect, selectedIds, game.currentHoverBadge);
        if (currentMap && latestSnapshot) {
          renderDebugOverlay(
            overlayCtx, rect, world, currentMap, latestSnapshot, registry,
            selectedIds, game.lastCursorWorld, session.devDrawer.getOverlayOptions(),
          );
        }
        if (minimap && latestSnapshot) minimap.render(latestSnapshot, world.cameraRig, rect);
      }
    }
    if (!sample || !world) {
      sampleStart = undefined;
    } else if (sampleStart === undefined || diagnosticsWorld !== world) {
      sampleStart = now;
      sampleFrames = sampleCpuMs = 0;
      diagnosticsWorld = world;
      rateEl.textContent = workEl.textContent = '';
      tierEl.textContent = `R${world.reliefTier}`;
      sizeEl.textContent = `${canvas.width}×${canvas.height}`;
      gpuEl.textContent = world.gpuLabel;
      gpuEl.title = world.gpuRenderer || world.gpuLabel;
    } else {
      sampleCpuMs += performance.now() - frameStart;
      sampleFrames++;
      const sampleMs = now - sampleStart;
      if (sampleMs >= 500) {
        const { drawCalls, triangles } = readPresentedWorkload();
        const fps = Math.round(sampleFrames * 1000 / sampleMs);
        const cpuMs = (sampleCpuMs / sampleFrames).toFixed(1);
        rateEl.textContent = `${fps} FPS CPU ${cpuMs}ms`;
        tierEl.textContent = `R${world.reliefTier}`;
        workEl.textContent = `Draws ${drawCalls}  Tri ${(triangles / 1000).toFixed(triangles < 100_000 ? 1 : 0)}k`;
        sizeEl.textContent = `${canvas.width}×${canvas.height}`;
        sampleStart = now;
        sampleFrames = sampleCpuMs = 0;
      }
    }
    requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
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
