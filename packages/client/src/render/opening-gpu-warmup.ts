import type { Object3D, Skeleton, WebGLRenderer } from 'three';
import type { AssetManager } from '../assets/asset-manager.js';
import { isModelSkin } from '../assets/model-nodes.js';
import type { SceneryFog } from './scenery-fog.js';
import type { WallBatches } from './wall-batches.js';
import type { OpeningShadowPrograms } from './opening-shadow-programs.js';
import { BattlefieldOverlay } from './battle-overlay.js';
import type { IsometricCameraRig } from './camera-rig.js';
import { prepareCrowdSkinModels } from './crowd-skin-geometry.js';
import { reflectLinkedProgram } from './linked-program-warmup.js';
import { ScenerySurface } from './scenery-surface.js';
import { SurfaceMaterialPool } from './surface-material-pool.js';

const yieldToBrowser = () => new Promise<void>(resolve => setTimeout(resolve, 0));

/** First contact rasterizes Chinese outlined glyphs on the HUD's canvas. Prime the real font
 * and DPR while covered, using a separate label list so no synthetic event reaches gameplay. */
export function warmOpeningCallouts(ctx: CanvasRenderingContext2D, camera: IsometricCameraRig): void {
  const overlay = new BattlefieldOverlay(() => true);
  const { x, y, z } = camera.target;
  for (const text of ['冲锋!', '拒马!', '伏击!', '反骑!', '城墙破口!', '+0123456789 食物 木材 石料 黄金'])
    overlay.spawnFloatingLabel(x, y, z, text, '#ff994d', 'deposit');
  const rect = new DOMRect(0, 0, window.innerWidth, window.innerHeight);
  overlay.drawOverlay(ctx, rect, camera, [], new Set());
  // Submit the recorded glyphs before clearing. Reading the small copy keeps the game canvas GPU-backed.
  const copy = document.createElement('canvas');
  copy.width = copy.height = 1;
  const scratch = copy.getContext('2d', { willReadFrequently: true });
  if (scratch) {
    scratch.drawImage(ctx.canvas, 0, 0, 1, 1);
    scratch.getImageData(0, 0, 1, 1);
  }
  ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
}

/** Finish first-use reflection on the same HDR/lighting programs that the field will draw. */
async function finishLinks(renderer: WebGLRenderer, current: () => boolean): Promise<void> {
  const gl = renderer.getContext();
  const parallel = gl.getExtension('KHR_parallel_shader_compile');
  const pending = new Set(renderer.info.programs);
  while (pending.size && current() && !gl.isContextLost()) {
    const deadline = performance.now() + 6;
    for (const link of pending) {
      if (reflectLinkedProgram(gl, parallel, link)) pending.delete(link);
      if (performance.now() >= deadline) break;
    }
    if (pending.size) await yieldToBrowser();
  }
}

export async function warmOpeningGpu(renderer: WebGLRenderer, assets: AssetManager, fog: SceneryFog,
  batches: WallBatches, shadowPrograms: OpeningShadowPrograms, battlefield: Object3D,
  compile: (object: Object3D) => void, current: () => boolean): Promise<void> {
  const probes = assets.createOpeningProgramProbes();
  const skeletons = new Set<Skeleton>();
  const upload = assets.prepareOpeningTextures(renderer);
  try {
    // The actual opening lineup includes loaded saves and runtime coat geometry views.
    await prepareCrowdSkinModels(battlefield);
    if (!current()) return;
    // A strategic zoom can reveal farms, hedgerows and rock instances absent from the initial camera.
    // Compiling the bound scene includes their real geometry attributes, fog materials and instancing.
    compile(battlefield);
    batches.prewarm(renderer);
    const surfaces = new SurfaceMaterialPool();
    let sliceStart = performance.now();
    for (const model of probes.children) {
      if (!current()) return;
      let animated = false;
      model.traverse(mesh => {
        if (isModelSkin(mesh)) { animated = true; skeletons.add(mesh.skeleton); }
      });
      if (animated) await prepareCrowdSkinModels(model);
      if (!current()) return;
      const subject = fog.track(model, -1);
      compile(model);
      batches.prewarmModel(model, animated);
      if (renderer.shadowMap.enabled) shadowPrograms.prepare(model, compile);
      if (model.userData.shaderWarmupKind === 'unit') {
        const surface = new ScenerySurface(subject, surfaces);
        try { surface.prepareFade(compile); }
        finally { surface.dispose(); } // The fog materials own the reusable fade variants.
      }
      if (performance.now() - sliceStart >= 8) {
        await yieldToBrowser();
        sliceStart = performance.now();
      }
    }
    while (current() && !renderer.getContext().isContextLost() && !upload()) await yieldToBrowser();
    await finishLinks(renderer, current);
  } finally {
    for (const skeleton of skeletons) skeleton.dispose();
  }
}
