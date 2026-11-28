// Serialized alongside installPage. Keep dependencies inside the factory.
export function createFrameTelemetry() {
  const fallback = { entityMs: 0, matrixMs: 0, batchMs: 0, webGlMs: 0 };
  const fields = Object.keys(fallback);
  const offenders = new Map();
  const drawKeys = new WeakMap();

  function renderFrame(render, world, dt, supplied, row, args) {
    if (!row) return render.call(world, dt, supplied, ...args);
    const timings = supplied ?? fallback;
    const { entityMs, matrixMs, batchMs, webGlMs } = timings;
    try { return render.call(world, dt, timings, ...args); }
    finally {
      const prior = { entityMs, matrixMs, batchMs, webGlMs };
      for (const field of fields) {
        const delta = timings[field] - prior[field];
        if (Number.isFinite(delta) && (render.length >= 2 || delta !== 0)) {
          row[field] = (row[field] ?? 0) + delta;
        }
        if (!supplied) fallback[field] = 0;
      }
      if (Number.isFinite(row.matrixMs)) {
        row.updateMatrixWorldMs = row.matrixMs;
        row.matrixSource = 'WorldFrameTimings.matrixMs';
      } else if (row.matrixSource === 'scene.updateMatrixWorld') {
        row.matrixMs = row.updateMatrixWorldMs;
      }
    }
  }

  function beautyDraw(frame, role, object, material, draws, triangles, instanceCount) {
    let materials = drawKeys.get(object);
    if (!materials) drawKeys.set(object, materials = new Map());
    let cached = materials.get(material);
    if (cached?.role !== role || !cached) {
      const key = `${role} | ${object.name || '(unnamed)'} | ${material?.name || material?.type || 'mat'}`;
      let record = offenders.get(key);
      if (!record) {
        record = { key, draws: 0, triangles: 0, instances: 0, frames: 0, lastFrame: -1 };
        offenders.set(key, record);
      }
      cached = { role, record };
      materials.set(material, cached);
    }
    const record = cached.record;
    record.draws += draws;
    record.triangles += triangles;
    record.instances += instanceCount * draws;
    if (record.lastFrame !== frame) {
      record.lastFrame = frame;
      record.frames++;
    }
  }

  return {
    renderFrame, beautyDraw,
    beautyOffenders: () => [...offenders.values()].map(({ lastFrame, ...record }) => record),
  };
}
