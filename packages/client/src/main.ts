import { assets, canvas, game, overlayCtx, registry, showBootFailure, showLoadingToast, syncOverlaySize, updateBootProgress } from './app/game-state.js';
import { bindHudControls, mountHudChrome } from './app/hud-controller.js';
import { bindInputEvents, scrollAtViewportEdge, selectNextIdleVillager } from './app/input-controller.js';
import { SessionController } from './app/session-controller.js';
import { renderDebugOverlay } from './render/debug-overlay.js';
import { initTheme } from './ui/theme.js';

function startRenderLoop(session: SessionController): void {
  const fpsEl = document.getElementById('fps-badge')!;
  const compassEl = document.querySelector<HTMLElement>('.map-compass');
  let lastCompassAzimuth = Number.NaN;
  let prevTime = performance.now();
  let fpsFrames = 0;
  let fpsAccum = 0;
  let cachedCanvasRect = canvas.getBoundingClientRect();
  const refreshCanvasRect = () => { cachedCanvasRect = canvas.getBoundingClientRect(); };
  window.addEventListener('resize', refreshCanvasRect);
  if (typeof ResizeObserver !== 'undefined') new ResizeObserver(refreshCanvasRect).observe(canvas);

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

    const { world, currentMap, latestSnapshot, selectedIds, minimap } = game;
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
