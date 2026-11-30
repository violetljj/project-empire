import * as THREE from 'three/webgpu';
import { createScene } from './scene.mjs';

const mode = new URLSearchParams(location.search).get('mode');
const bundles = mode === 'gpu-bundle';
const forceWebGL = mode === 'gl';
const nextFrame = () => new Promise(resolve => requestAnimationFrame(resolve));

async function start() {
  if (!['gl', 'gpu', 'gpu-bundle'].includes(mode)) throw new Error(`Unknown backend ${mode}`);
  const response = await fetch('/fixture.json');
  if (!response.ok) throw new Error(`Cannot load the battlefield capture: ${response.status}`);
  const fixture = await response.json();
  const renderer = new THREE.WebGPURenderer({ forceWebGL, powerPreference: 'high-performance',
    antialias: false, trackTimestamp: true });
  await renderer.init();
  const backend = renderer.backend;
  const webGPU = backend.isWebGPUBackend === true;
  if (webGPU === forceWebGL) throw new Error(`Expected ${mode}, but initialized ${backend.constructor.name}`);
  const gl = backend.gl;
  const debug = gl?.getExtension('WEBGL_debug_renderer_info');
  const deviceInfo = backend.device?.adapterInfo ?? backend.adapter?.info;
  const adapter = webGPU
    ? Object.fromEntries(['vendor', 'architecture', 'device', 'description', 'isFallbackAdapter'].map(key => [key, deviceInfo?.[key]]))
    : { vendor: debug && gl.getParameter(debug.UNMASKED_VENDOR_WEBGL),
      description: debug && gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) };
  if (adapter.isFallbackAdapter || /swiftshader|microsoft basic|software rasterizer/i.test(adapter.description ?? '')) {
    throw new Error(`Software renderer selected for ${mode}: ${JSON.stringify(adapter)}`);
  }
  const gpuTiming = backend.trackTimestamp && (webGPU || Boolean(backend.disjoint));
  backend.trackTimestamp = false;
  renderer.info.autoReset = false;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1;
  renderer.setPixelRatio(1);
  renderer.setSize(innerWidth, innerHeight);
  document.body.appendChild(renderer.domElement);
  renderer.domElement.addEventListener('webglcontextlost', () => { lost = 'WebGL context lost'; });
  let lost;
  backend.device?.lost.then(info => { lost = info.message || info.reason; });
  backend.device?.addEventListener('uncapturederror', event => { lost = event.error.message; });

  const { scene, camera, sun, counts, pose, selectSectors } = await createScene(fixture, innerWidth / innerHeight, bundles);
  if (!counts.rigid || !counts.skinned || !counts.animated) throw new Error('The fixture must contain rigid and animated skinned assets');
  const originalRender = renderer.render.bind(renderer);
  const originalCreatePipeline = backend.createRenderPipeline.bind(backend);
  const originalBeginBundle = backend.beginBundle?.bind(backend);
  const originalAddBundle = backend.addBundle?.bind(backend);
  let shadowMs = 0, shadowDraws = 0, shadowTriangles = 0, shadowPasses = 0;
  let bundleEncodes = 0, bundleUses = 0, pipelineBuilds = 0, gpuScope;
  let lastShadowSlot = -1;

  if (originalBeginBundle) backend.beginBundle = context => { bundleEncodes++; return originalBeginBundle(context); };
  if (originalAddBundle) backend.addBundle = (...args) => { bundleUses++; return originalAddBundle(...args); };
  backend.createRenderPipeline = (...args) => { pipelineBuilds++; return originalCreatePipeline(...args); };
  renderer.render = (root, view) => {
    const shadow = view === sun.shadow.camera;
    const previous = backend.trackTimestamp;
    if (gpuScope === 'shadow') backend.trackTimestamp = shadow;
    const started = shadow ? performance.now() : 0;
    const { drawCalls, triangles } = renderer.info.render;
    if (shadow) selectSectors(true);
    try { return originalRender(root, view); }
    finally {
      backend.trackTimestamp = previous;
      if (shadow) {
        selectSectors(false);
        shadowMs += performance.now() - started;
        shadowDraws += renderer.info.render.drawCalls - drawCalls;
        shadowTriangles += renderer.info.render.triangles - triangles;
        shadowPasses++;
      }
    }
  };

  function draw(seconds, { forceShadow = false, shadows = true } = {}) {
    if (lost) throw new Error(lost);
    if (document.hidden) throw new Error('The benchmark page is hidden');
    const start = performance.now();
    const sectors = pose(seconds, renderer.coordinateSystem);
    const shadowSlot = Math.floor(seconds * 8);
    // Test shadow coverage with the same textures, pipelines and caster lists.
    sun.shadow.intensity = shadows ? 1 : 0;
    sun.shadow.needsUpdate = forceShadow || shadowSlot !== lastShadowSlot;
    lastShadowSlot = shadowSlot;
    renderer.info.reset();
    shadowMs = shadowDraws = shadowTriangles = shadowPasses = bundleEncodes = bundleUses = 0;
    const preRender = performance.now();
    const existingPipelines = pipelineBuilds;
    renderer.render(scene, camera);
    const end = performance.now();
    return { phase: seconds, cpuMs: end - start, renderMs: end - preRender, shadowMs, ...sectors,
      shadowDraws, shadowTriangles, shadowPasses, bundleEncodes, bundleUses, pipelineBuilds: pipelineBuilds - existingPipelines,
      draws: renderer.info.render.drawCalls, triangles: renderer.info.render.triangles };
  }

  async function warm() {
    const started = performance.now();
    // Exercise the real shadow render pass so texture bindings are initialized in render order.
    for (let i = 0; i < 16; i++) {
      await nextFrame();
      draw(i / 2, { forceShadow: true });
    }
    if (webGPU) await backend.device.queue.onSubmittedWorkDone();
    else gl.finish();
    return { elapsedMs: performance.now() - started, pipelines: pipelineBuilds };
  }

  async function measure(seconds) {
    lastShadowSlot = -1;
    const frames = [];
    let first, previous;
    do {
      const timestamp = await nextFrame();
      first ??= timestamp;
      const elapsed = (timestamp - first) / 1000;
      if (elapsed > seconds) break;
      const frameMs = previous === undefined ? null : timestamp - previous;
      previous = timestamp;
      frames.push({ frameMs, ...draw(elapsed) });
    } while (true);
    return frames;
  }

  async function measureGPU() {
    if (!gpuTiming) return [];
    const samples = [];
    for (const phase of [0, 1, 2, 3, 4, 5, 6, 7]) {
      const values = { phase };
      for (const scope of ['full', 'shadow']) {
        gpuScope = scope;
        backend.trackTimestamp = scope === 'full';
        try {
          draw(phase, { forceShadow: true });
          backend.trackTimestamp = true;
          const ms = await renderer.resolveTimestampsAsync();
          values[scope] = Number.isFinite(ms) && ms > 0 ? ms : null;
        } finally {
          gpuScope = undefined;
          backend.trackTimestamp = false;
        }
      }
      samples.push(values);
    }
    return samples;
  }

  return {
    meta: { mode, backend: webGPU ? 'webgpu' : 'webgl2', adapter, gpuTiming, counts, three: THREE.REVISION,
      viewport: [innerWidth, innerHeight], stateHash: fixture.stateHash, tick: fixture.tick },
    warm, measure, measureGPU,
    async picture(phase, shadows = true) {
      await nextFrame();
      const result = draw(phase, { forceShadow: true, shadows });
      await nextFrame();
      return result;
    },
  };
}

window.battlefield = start();
