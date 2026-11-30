// This observer is prepended only to the pinned production build used for comparison.
// CPU covers the game's render-and-HUD portion of the callback. Frame interval uses rAF timestamps.
globalThis.empireProbe = (() => {
  const probe = { frames: [], hold: 0, lastTick: 0, started: false, world: undefined, errors: [] };
  const post = Worker.prototype.postMessage;
  const cfg = globalThis.blackwoodSetup;
  const heightAt = (x, z) => {
    const m = probe.map, tx = Math.floor(x - 0.5), tz = Math.floor(z - 0.5);
    const sample = (i, j) => m.elevation[Math.max(0, Math.min(m.height - 1, j)) * m.width + Math.max(0, Math.min(m.width - 1, i))] * 0.75;
    const fx = x - .5 - tx, fz = z - .5 - tz;
    return (sample(tx,tz) * (1-fx) + sample(tx+1,tz) * fx) * (1-fz)
      + (sample(tx,tz+1) * (1-fx) + sample(tx+1,tz+1) * fx) * fz;
  };
  Worker.prototype.postMessage = function(msg, ...rest) {
    if (msg?.type === 'init' && msg.templateId) {
      probe.worker = this;
      this.addEventListener('message', ({data}) => {
        if (data.type === 'ready') {
          probe.map = data.map;
          probe.ready = {tick:data.snapshot.tick, hash:data.snapshot.stateHash};
        }
        if (data.snapshot) {probe.lastTick = data.snapshot.tick; probe.lastHash = data.snapshot.stateHash;}
        if (cfg.live && data.snapshot && data.snapshot.tick === cfg.recording.finalTick + cfg.path.seconds*20
            && probe.endSnapshotMs === undefined) probe.endSnapshotMs = performance.now();
        if (data.type === 'bench_live_stats') probe.workerStats = data.stats;
        if (data.type === 'error') probe.errors.push(data.message ?? JSON.stringify(data));
      });
      return post.call(this, { type: 'init_replay', replay: cfg.recording, resume: true });
    }
    if (this === probe.worker && msg?.type === 'set_speed') return;
    return post.call(this, msg, ...rest);
  };
  probe.before = (now, world) => {
    probe.world = world;
    if (!probe.map || !probe.armed) return;
    if (probe.started && probe.epoch === undefined) {
      probe.epoch = now;
      if (cfg.liveClock === 'worker') post.call(probe.worker, {type:'bench_begin_live', startClock:true,
        endTick:cfg.recording.finalTick+cfg.path.seconds*20});
    }
    const phase = probe.started ? (now-probe.epoch)/1000 : probe.hold;
    if (phase > cfg.path.seconds && probe.started) {
      if (cfg.live) {
        probe.tickAtBoundary = probe.lastTick;
        const endTick = cfg.recording.finalTick + cfg.path.seconds*20;
        if (cfg.liveClock !== 'worker' && probe.requested < endTick) {
          post.call(probe.worker, { type:'step_ticks', ticks:endTick-probe.requested });
          probe.requested = endTick;
        }
      }
      probe.started = false;
      probe.hold = 0;
      probe.complete = true;
    }
    probe.cpuStart = performance.now();
    probe.phase = phase;
    if (probe.started && cfg.liveClock !== 'worker') {
      // Step the original worker on the recorded clock; preserve every simulation tick even when painting stalls.
      const due = cfg.recording.finalTick + Math.min(160, Math.floor(phase*20));
      if (due > probe.requested) { post.call(probe.worker,{type:'step_ticks',ticks:due-probe.requested}); probe.requested = due; }
    }
    const cos = (1 - Math.cos(phase/cfg.path.seconds*Math.PI*2))/2;
    const x = cfg.origin.x + cfg.path.x*cos, z = cfg.origin.z + cfg.path.z*cos;
    const rig = world.cameraRig;
    rig.target.set(x, heightAt(x,z), z);
    rig.syncCameraTransform();
  };
  probe.after = now => {
    if (probe.started && probe.cpuStart !== undefined) {
      probe.frames.push({ phase: probe.phase, frameMs: probe.prev === undefined ? null : now-probe.prev,
        cpuMs: performance.now()-probe.cpuStart, tick: probe.lastTick });
      probe.prev = now;
    }
  };
  probe.arm = () => {
    const w=probe.world, rig=w.cameraRig;
    w.perf._tier=2; w.perf.sample=()=>false; w.applyEffectiveQuality(false);
    rig.pitch=Math.atan2(37,Math.hypot(34,34)); rig.azimuth=Math.PI/4;
    rig.frustumHeight=cfg.path.height; rig.resize(innerWidth,innerHeight); rig.updateViewOffset();
    probe.armed = true;
    return { adapter:w.gpuRenderer, reliefTier:w.reliefTier, viewport:[innerWidth,innerHeight],
      buffer:[w.renderer.domElement.width,w.renderer.domElement.height], cameraPitch:rig.pitch,
      installed:probe.ready, startTick:probe.lastTick, cameraNear:rig.camera.near,cameraFar:rig.camera.far };
  };
  probe.begin = () => {
    probe.frames=[]; probe.prev=probe.epoch=undefined; probe.requested=cfg.recording.finalTick;
    if (cfg.live && cfg.liveClock !== 'worker') post.call(probe.worker, {type:'bench_begin_live'});
    probe.complete=false; probe.started=true;
  };
  probe.step = count => post.call(probe.worker,{type:'step_ticks',ticks:count});
  probe.readWorker = () => post.call(probe.worker,{type:'bench_read_live'});
  return probe;
})();
