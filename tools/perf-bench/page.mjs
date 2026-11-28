// Serialized into the isolated benchmark page before the game's first Worker or rAF.
export function installPage({ opening, replayCommands, checkpoint, view, fog, speed = 1 }, createFrameTelemetry) {
  localStorage.setItem('empire.game.preferences', JSON.stringify({ showFps: true, autosaveMinutes: 0, edgeScroll: false }));
  localStorage.setItem('empire.audio', JSON.stringify({ musicEnabled: false }));
  const probe = globalThis.__empirePerf = {
    hashes: new Map(), workerTicks: [], errors: [], lastTick: 0, compileCount: 0, linkCount: 0,
  };
  // Keep the loaded dev modules stable if another task saves a file during a
  // run. The private instance still uses the actual served module responses.
  const Socket = globalThis.WebSocket;
  globalThis.WebSocket = class extends Socket {
    constructor(url, protocols) {
      super(url, protocols);
      if (protocols === 'vite-hmr' || protocols?.includes('vite-hmr')) {
        this.addEventListener('message', event => {
          const type = JSON.parse(event.data).type;
          if (type === 'update' || type === 'full-reload' || type === 'prune') event.stopImmediatePropagation();
        }, { capture: true });
      }
    }
  };
  const post = Worker.prototype.postMessage;
  function send(msg) { post.call(probe.worker, msg); }
  Worker.prototype.postMessage = function (msg, ...transfer) {
    if (msg.type === 'init' && msg.templateId && !probe.worker) {
      probe.worker = this;
      this.addEventListener('message', event => {
        const data = event.data;
        if (data.type === '__empirePerfProgress') {
          probe.simTick = data.tick;
          event.stopImmediatePropagation();
          return;
        }
        if (data.type === '__empirePerfTicks' || data.type === '__empirePerfFlushed') {
          event.stopImmediatePropagation();
          if (data.samples) probe.workerTicks.push(...data.samples);
          else probe.flushed = true;
        }
        if (data.type === 'error') probe.errors.push(data.message);
        const snapshot = data.snapshot;
        if (!snapshot) return;
        probe.lastTick = snapshot.tick;
        if (snapshot.tick < checkpoint) return;
        if (probe.hashes.has(snapshot.tick) && probe.hashes.get(snapshot.tick) !== snapshot.stateHash) {
          probe.errors.push(`Conflicting stateHash at tick ${snapshot.tick}`);
        }
        probe.hashes.set(snapshot.tick, snapshot.stateHash);
        if (snapshot.tick !== checkpoint) return;
        probe.checkpoint = {
          tick: snapshot.tick, stateHash: snapshot.stateHash, viewer: snapshot.viewerPlayerId,
          width: snapshot.mapWidth, height: snapshot.mapHeight,
          players: snapshot.players.map(player => player.civId),
        };
      }, { capture: true });
      post.call(this, opening, ...transfer);
      send({ type: 'set_speed', speed: 0 });
      for (const { tick, command } of replayCommands) {
        if (tick !== 0) throw new Error('Unsupported fixture command tick');
        send({ type: 'command', command });
      }
      send({ type: 'step_ticks', ticks: 1 });
      if (fog === 'full') send({ type: 'set_viewer', playerId: -1 });
      // Yielding at real Worker message boundaries keeps the protocol identical to
      // gameplay. The main thread is free to finish loading the opening scene.
      for (let remaining = checkpoint - 1; remaining > 0; remaining -= 200) {
        send({ type: 'step_ticks', ticks: Math.min(remaining, 200) });
      }
      return;
    }
    if (this === probe.worker && msg.type === 'set_speed') return;
    return post.call(this, msg, ...transfer);
  };

  const trees = new Set(['oak_tree', 'pine_tree', 'palm_tree', 'sakura_tree', 'bamboo_grove']);
  const vegetation = /grass|scree|meadow|hedgerow|shrubs?|petals?|plant|brush/i;
  let gl, timer, renderer, cache, activeQuery, pending = [];
  let row, captured, projectStart;
  const telemetry = createFrameTelemetry();
  const snapshotApplies = [];
  let lastFrame, startTime;
  const sceneActors = new WeakMap(), drawRoles = new WeakMap(), skinBatches = new WeakSet();
  const staticVegetation = new WeakSet();
  let staticRebuild = false;
  let queryCount = 0, disjointCount = 0, discarded = 0;
  let origin;
  let requestPicture;
  const observedContexts = new WeakSet();
  let shadowAttempts = 0;
  const now = () => performance.now();

  probe.projectStart = () => { if (row) projectStart = now(); };
  probe.projectEnd = () => {
    if (!row) return;
    row.projectObjectMs += now() - projectStart;
    row.projectCalls++;
  };

  probe.observeWorld = world => {
    if (world === probe.world) return;
    if (probe.warmed) throw new Error('World changed after the benchmark checkpoint was warmed');
    probe.world = world;
    renderer = world.renderer;
    gl = renderer.getContext();
    cache = world.lighting?.cache;
    timer = gl.getExtension('EXT_disjoint_timer_query_webgl2');
    if (!observedContexts.has(gl)) for (const [method, count] of [['compileShader', 'compileCount'], ['linkProgram', 'linkCount']]) {
      const native = gl[method];
      gl[method] = function (...args) { probe[count]++; return native.apply(this, args); };
    }
    observedContexts.add(gl);
    const sync = world.syncSnapshot;
    world.syncSnapshot = function (snapshot, ...args) {
      probe.presentedTick = snapshot.tick;
      probe.presentedHash = snapshot.stateHash;
      if (!captured) return sync.call(this, snapshot, ...args);
      const started = now();
      try { return sync.call(this, snapshot, ...args); }
      finally { snapshotApplies.push({ tick: snapshot.tick, snapshotApplyMs: now() - started }); }
    };
    const matrix = world.scene.updateMatrixWorld;
    world.scene.updateMatrixWorld = function (...args) {
      const started = row && now();
      try { return matrix.apply(this, args); }
      finally {
        if (row) {
          row.updateMatrixWorldMs += now() - started;
          row.matrixSource = 'scene.updateMatrixWorld';
        }
      }
    };
    const frame = world.renderFrame;
    world.renderFrame = function (dt, timings, ...args) {
      return telemetry.renderFrame(frame, this, dt, timings, row, args);
    };
    const target = renderer.setRenderTarget;
    renderer.setRenderTarget = function (value, ...args) {
      if (row && value && value === cache?.target) {
        staticRebuild = true;
        for (const caster of cache.settled ?? []) {
          if (drawRole(caster.mesh) === 'vegetation') staticVegetation.add(caster.geometry);
        }
      }
      return target.call(this, value, ...args);
    };
    const shadow = renderer.shadowMap.render;
    renderer.shadowMap.render = function (lights, scene, ...args) {
      if (row && this.enabled && (this.autoUpdate || this.needsUpdate) && lights.length && scene === world.scene) {
        shadowAttempts++;
      }
      return shadow.call(this, lights, scene, ...args);
    };
    const render = renderer.renderBufferDirect;
    renderer.renderBufferDirect = function (camera, scene, geometry, material, object, group) {
      if (!row) return render.apply(this, arguments);
      const started = now();
      const info = renderer.info.render, calls = info.calls, triangles = info.triangles;
      const result = render.call(this, camera, scene, geometry, material, object, group);
      row.renderBufferDirectMs += now() - started;
      const draws = info.calls - calls;
      if (!draws) return result;
      // Three passes a null scene for depth draws, so use the bound target.
      const role = cache?.target && renderer.getRenderTarget() === cache.target && staticVegetation.has(geometry)
        ? 'vegetation' : drawRole(object);
      const beauty = camera === world.cameraRig.camera && scene === world.scene;
      const tris = info.triangles - triangles;
      if (beauty) {
        const isSkinBatch = skinBatches.has(object);
        const count = object.isInstancedMesh ? object.count : 1;
        if (role === 'unit') row.unitDraws += draws;
        if (isSkinBatch) row.skinInstances += count * draws;
        telemetry.beautyDraw(captured.length, isSkinBatch ? 'skin batch' : role, object, material, draws, tris, count);
      }
      if (role === 'vegetation') {
        row.vegetationDraws += draws;
        row.vegetationTri += tris;
        if (beauty) { row.vegetationBeautyDraws += draws; row.vegetationBeautyTri += tris; }
      }
      return result;
    };
  };

  function drawRole(object) {
    let role = drawRoles.get(object);
    if (role !== undefined) return role;
    role = vegetation.test(object.name) ? 'vegetation' : 'other';
    for (let parent = object; parent; parent = parent.parent) {
      const entity = sceneActors.get(parent);
      if (!entity) continue;
      if (trees.has(entity.defId)) role = 'vegetation';
      else if (entity.kind === 'unit') role = 'unit';
      break;
    }
    drawRoles.set(object, role);
    return role;
  }

  function updateDrawRoles() {
    const world = probe.world;
    for (const node of world.entityNodes.values()) sceneActors.set(node.root, node.entity);
    for (const batch of world.walls?.batches?.values() ?? []) {
      if (batch.mesh && trees.has(batch.parts[0]?.node.entity.defId)) drawRoles.set(batch.mesh, 'vegetation');
    }
    for (const pages of world.walls?.skins?.pages?.values() ?? []) {
      for (const page of pages) if (page.mesh) skinBatches.add(page.mesh);
    }
  }

  function observeSkin() {
    const skins = probe.world.walls?.skins;
    for (const pages of skins?.pages?.values() ?? []) for (const page of pages) for (const { node, skin } of page.members) {
      const root = node.root;
      if (!root.visible || node.inView === false || node.fog.state !== 2 ||
          !root.contactShadowOnly || !root.poseThrottled || !root.farGeometryAllowed || root.fullUnitDetail ||
          skin.castShadow || node.entity.action === 'dead' || node.entity.mountedOnWallId !== undefined) continue;
      row.skinLodCandidates++;
      if (skins.geometry?.has(skin.geometry)) row.skinLodHits++;
    }
  }

  function pollGpu() {
    if (!timer) return;
    if (gl.getParameter(timer.GPU_DISJOINT_EXT)) {
      disjointCount++;
      discarded += pending.length;
      for (const entry of pending) gl.deleteQuery(entry.query);
      pending = [];
      return;
    }
    while (pending.length && gl.getQueryParameter(pending[0].query, gl.QUERY_RESULT_AVAILABLE)) {
      const { query, sample } = pending.shift();
      sample.gpuMs = gl.getQueryParameter(query, gl.QUERY_RESULT) / 1e6;
      gl.deleteQuery(query);
    }
  }

  function cameraAt(seconds) {
    const camera = probe.world.cameraRig;
    const phase = (seconds % 8) / 8;
    const excursion = (1 - Math.cos(phase * Math.PI * 2)) * 0.5;
    const height = view === 'zoom' ? 24 - 10 * excursion : 24;
    const x = origin.x + (view === 'pan' ? 14 * excursion : view === 'combat' ? 6 * excursion : 0);
    const z = origin.z + (view === 'pan' ? 6 * excursion : view === 'combat' ? -4 * excursion : 0);
    if (camera.frustumHeight !== height) {
      camera.frustumHeight = height;
      camera.resize(innerWidth, innerHeight);
    }
    if (camera.target.x !== x || camera.target.z !== z) camera.focusOnTile(x, z);
  }

  probe.wrapFrame = callback => time => {
    if (!captured) {
      callback(time);
      // The default WebGL drawing buffer is only guaranteed to hold the frame
      // before it is presented. Copy it inside this rAF, outside timed work.
      if (requestPicture) {
        requestPicture();
        requestPicture = undefined;
      }
      return;
    }
    if (document.hidden || gl.isContextLost() || probe.world.warming || probe.world.budget.modalOpen) {
      probe.errors.push('The battlefield became hidden, lost WebGL or reopened a blocking overlay during sampling');
      callback(time);
      return;
    }
    pollGpu();
    startTime ??= time;
    cameraAt((probe.presentedTick - checkpoint) / 20);
    updateDrawRoles();
    const shadowPass = cache?.pass;
    const shadowStats = cache?.getStats?.();
    staticRebuild = false;
    shadowAttempts = 0;
    row = {
      tick: probe.presentedTick, timeMs: time - startTime, frameMs: lastFrame === undefined ? null : time - lastFrame,
      mainMs: 0, gpuMs: null, draws: 0, triangles: 0, projectObjectMs: 0, projectCalls: 0,
      renderBufferDirectMs: 0, updateMatrixWorldMs: 0, unitDraws: 0, skinInstances: 0,
      entityMs: null, matrixMs: null, batchMs: null, webGlMs: null,
      skinLodCandidates: 0, skinLodHits: 0, shadowRefreshes: 0, shadowRebuilds: 0, shadowHits: 0, shadowBypass: 0,
      vegetationDraws: 0, vegetationTri: 0, vegetationBeautyDraws: 0, vegetationBeautyTri: 0,
    };
    lastFrame = time;
    if (pending.length < 128 && (activeQuery = gl.createQuery())) {
      gl.beginQuery(timer.TIME_ELAPSED_EXT, activeQuery);
      queryCount++;
    }
    const started = now();
    try { callback(time); }
    finally {
      row.mainMs = now() - started;
      if (activeQuery) {
        gl.endQuery(timer.TIME_ELAPSED_EXT);
        pending.push({ query: activeQuery, sample: row });
        activeQuery = undefined;
      }
      row.draws = renderer.info.render.calls;
      row.triangles = renderer.info.render.triangles;
      const currentStats = cache?.getStats?.();
      if (currentStats) {
        row.shadowHits = currentStats.hits - shadowStats.hits;
        row.shadowRebuilds = currentStats.rebuilds - shadowStats.rebuilds;
        row.shadowRefreshes = Math.max(shadowAttempts, row.shadowHits + row.shadowRebuilds);
        row.shadowBypass = row.shadowRefreshes - row.shadowHits - row.shadowRebuilds;
        if (row.shadowRebuilds) row.shadowReason = currentStats.lastReason;
      } else if (cache) {
        row.shadowRefreshes = cache.pass - shadowPass;
        row.shadowRebuilds = Number(staticRebuild);
        if (row.shadowRefreshes && !cache.lastStaticCount) row.shadowBypass = row.shadowRefreshes;
        row.shadowHits = Math.max(0, row.shadowRefreshes - row.shadowRebuilds - row.shadowBypass);
      }
      observeSkin();
      captured.push(row);
      row = undefined;
    }
  };

  const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
  probe.picture = () => {
    if (!probe.warmed || probe.presentedTick !== checkpoint) throw new Error('PNG must use the warmed checkpoint');
    return new Promise(resolve => {
      requestPicture = () => {
        const gameCanvas = renderer.domElement;
        const copy = document.createElement('canvas');
        copy.width = gameCanvas.width;
        copy.height = gameCanvas.height;
        const ctx = copy.getContext('2d', { willReadFrequently: true });
        ctx.drawImage(gameCanvas, 0, 0);
        const overlay = document.getElementById('overlay-canvas');
        if (overlay) ctx.drawImage(overlay, 0, 0, copy.width, copy.height);
        resolve(copy);
      };
    });
  };
  function readiness() {
    const world = probe.world, mgr = world.assets;
    const parallel = gl.getExtension('KHR_parallel_shader_compile');
    const programs = renderer.info.programs ?? [];
    const pendingPrograms = parallel ? programs.filter(p =>
      p.program && !gl.getProgramParameter(p.program, parallel.COMPLETION_STATUS_KHR)).length : 0;
    const inViewWaiting = [...world.deferred.waiting].filter(node => node.inView && node.model.userData.pendingModelId).length;
    return {
      loading: world.warming || document.hidden || world.budget.modalOpen,
      loads: mgr.inFlightLoads.size + mgr.stream.active + mgr.stream.demand.size,
      failures: [...mgr.stream.failed],
      replacements: world.deferred.linking.size + inViewWaiting,
      textures: Number(Boolean(mgr.streamUploads.get(renderer)?.next)),
      pendingPrograms: pendingPrograms + (world.post?.linkedPrograms?.pending?.size ?? 0),
      programCount: programs.length, models: mgr.modelRevision,
      compiled: probe.compileCount, linked: probe.linkCount,
    };
  }
  probe.status = () => ({
    workerTick: probe.lastTick, simTick: probe.simTick, presented: probe.presentedTick,
    checkpoint: probe.checkpoint, errors: probe.errors,
    ready: !!probe.world && probe.presentedTick === checkpoint && !probe.world.warming,
  });

  probe.warm = async () => {
    const world = probe.world;
    if (!timer || !gl.getQuery(timer.TIME_ELAPSED_EXT, timer.QUERY_COUNTER_BITS_EXT)) {
      throw new Error('EXT_disjoint_timer_query_webgl2 is unavailable or has no elapsed-query precision');
    }
    if (probe.presentedHash !== probe.checkpoint.stateHash) throw new Error('Presented and Worker checkpoint hashes disagree');
    if (gl.isContextLost()) throw new Error('The warmed WebGL context was lost');
    const start = now();
    // Pin the adaptive relief tier only in this private page. Keep the resolved
    // High/Medium/etc. preset and every setting in that preset intact.
    world.perf._tier = 2;
    world.perf.sample = () => false;
    world.applyEffectiveQuality(false);
    origin = { x: 16, z: 49 };
    if (view === 'combat') {
      const units = [...world.entityNodes.values()].map(node => node.entity)
        .filter(entity => entity.kind === 'unit' && entity.hp > 0).sort((a, b) => a.id - b.id);
      const hot = units.find(unit => unit.action === 'attack') ?? units[0];
      if (hot) origin = { x: hot.x / 1000, z: hot.y / 1000 };
    }
    for (const phase of view === 'static' ? [0] : [0, 1, 2, 3, 4, 3, 2, 1, 0]) {
      cameraAt(phase);
      // Wait for real draws at each primed camera point.
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    }
    let stableSince = 0, prior = '', state;
    const deadline = now() + 120_000;
    while (now() < deadline) {
      state = readiness();
      if (state.failures.length) throw new Error(`Model streaming failed: ${state.failures.join(', ')}`);
      const quiet = !state.loading && !state.loads && !state.replacements && !state.textures && !state.pendingPrograms;
      const stamp = JSON.stringify(state);
      if (!quiet || stamp !== prior) stableSince = now();
      else if (now() - stableSince >= 1700) {
        // Outside the sample, ensure the warmed draws have reached the GPU.
        gl.finish();
        probe.warmed = state;
        const debug = gl.getExtension('WEBGL_debug_renderer_info');
        return {
          ...state, elapsedMs: now() - start, tier: world.reliefTier, quality: world.activeQuality,
          viewport: [innerWidth, innerHeight], canvas: [gl.drawingBufferWidth, gl.drawingBufferHeight],
          gpu: debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER),
          webgl: gl.getParameter(gl.VERSION), heapBytes: performance.memory?.usedJSHeapSize, origin,
        };
      }
      prior = stamp;
      await pause(150);
    }
    throw new Error(`Model/shader warm-up did not quiesce: ${JSON.stringify(state)}`);
  };

  probe.measure = async (seconds, playbackSpeed = speed) => {
    const world = probe.world;
    if (!probe.warmed || probe.presentedTick !== checkpoint) throw new Error('Sample must start at the warmed checkpoint');
    // Let the screenshot readback and compositor complete before counting frames.
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    gl.finish();
    const before = readiness();
    const start = now();
    captured = [];
    world.setPlaybackSpeed?.(playbackSpeed);
    send({ type: 'set_speed', speed: playbackSpeed });
    await pause(seconds * 1000);
    const frames = captured;
    captured = undefined;
    const elapsedMs = now() - start;
    const after = readiness();
    send({ type: 'set_speed', speed: 0 });
    world.setPlaybackSpeed?.(0);
    send({ type: '__empirePerfFlush' });
    for (let retry = 0; retry < 100 && (pending.length || !probe.flushed); retry++) {
      await pause(20);
      pollGpu();
    }
    const endTick = frames.at(-1)?.tick;
    const ticks = probe.workerTicks.filter(([tick]) => tick <= endTick);
    const hashes = [...probe.hashes].filter(([tick]) => tick <= endTick);
    if (pending.length) {
      discarded += pending.length;
      for (const entry of pending) gl.deleteQuery(entry.query);
      pending = [];
    }
    if (probe.errors.length) throw new Error(probe.errors.join('\n'));
    if (frames.length < 10 || !ticks.length || !probe.flushed ||
        !frames.some(frame => frame.projectCalls) || !frames.some(frame => frame.matrixSource)) {
      throw new Error('Insufficient live frames or missing Worker/Three.js/matrix instrumentation');
    }
    if (!frames.some(frame => frame.gpuMs !== null)) throw new Error('No valid GPU timer results');
    return {
      frames, ticks, hashes, elapsedMs, endTick, speed: playbackSpeed,
      snapshotApplies, beautyOffenders: telemetry.beautyOffenders(),
      coldWork: {
        compiledDelta: after.compiled - before.compiled,
        linkedDelta: after.linked - before.linked,
        programDelta: after.programCount - before.programCount,
        modelsDelta: after.models - before.models,
      },
      gpuQueries: { issued: queryCount, disjoint: disjointCount, discarded, missing: frames.filter(frame => frame.gpuMs === null).length },
    };
  };
}
