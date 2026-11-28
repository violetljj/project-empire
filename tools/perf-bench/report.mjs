export const metrics = [
  ['frameMs', 'Frame interval (ms)'], ['mainMs', 'Main rAF callback (ms)'],
  ['workerMs', 'Worker sim.step (ms)'], ['gpuMs', 'WebGL GPU elapsed (ms)'],
  ['projectObjectMs', 'Three projectObject (ms)'], ['renderBufferDirectMs', 'Three renderBufferDirect (ms)'],
  ['updateMatrixWorldMs', 'World updateMatrixWorld (ms)'],
  ['entityMs', 'World entities (E, ms)'], ['matrixMs', 'World matrices (M, ms)'],
  ['batchMs', 'World batching (B, ms)'], ['webGlMs', 'World WebGL submission (G, CPU ms)'],
  ['snapshotApplyMs', 'World syncSnapshot (ms)'],
  ['draws', 'Draws'], ['triangles', 'Triangles'], ['unitDraws', 'Standalone unit draws (beauty)'],
  ['skinInstances', 'Skin batch instances submitted (beauty)'],
  ['vegetationDraws', 'Vegetation draws (all passes)'], ['vegetationTri', 'Vegetation triangles (all passes)'],
  ['vegetationBeautyDraws', 'Vegetation draws (beauty)'], ['vegetationBeautyTri', 'Vegetation triangles (beauty)'],
];

export function distribution(values, timed = false) {
  const sorted = values.filter(Number.isFinite).sort((a, b) => a - b);
  const n = sorted.length;
  const at = p => n ? sorted[Math.ceil(p * n) - 1] : null;
  return {
    n, mean: n ? sorted.reduce((sum, value) => sum + value, 0) / n : null,
    p50: at(.5), p95: at(.95), p99: at(.99),
    ...(timed && {
      over20: n ? sorted.filter(value => value > 20).length / n : null,
      over33_3: n ? sorted.filter(value => value > 33.3).length / n : null,
    }),
  };
}

export function coldWorkFailure({ compiledDelta, linkedDelta, modelsDelta }, strictShaders) {
  if (modelsDelta > 0) return `New model work entered the sample (+${modelsDelta})`;
  if (strictShaders && (compiledDelta > 0 || linkedDelta > 0)) {
    return `Strict shader check failed (compiled +${compiledDelta}, linked +${linkedDelta})`;
  }
  return null;
}

function topOffenders(records, metric, secondary) {
  return [...records].sort((a, b) => b[metric] - a[metric] || b[secondary] - a[secondary] ||
    (a.key < b.key ? -1 : Number(a.key > b.key))).slice(0, 20);
}

export function summarize(result) {
  const { frames, ticks, snapshotApplies, beautyOffenders, coldWork } = result;
  const separateSamples = {
    workerMs: ticks.map(([, ms]) => ms),
    snapshotApplyMs: snapshotApplies.map(sample => sample.snapshotApplyMs),
  };
  const sum = name => frames.reduce((total, row) => total + row[name], 0);
  return {
    metrics: Object.fromEntries(metrics.map(([key]) => [key, distribution(
      separateSamples[key] ?? frames.map(row => row[key]), key.endsWith('Ms'),
    )])),
    coldWork,
    topBeautyDraws: topOffenders(beautyOffenders, 'draws', 'triangles'),
    topBeautyTriangles: topOffenders(beautyOffenders, 'triangles', 'draws'),
    skin: {
      candidates: sum('skinLodCandidates'), hits: sum('skinLodHits'),
      hitRate: sum('skinLodCandidates') ? sum('skinLodHits') / sum('skinLodCandidates') : null,
    },
    shadow: {
      refreshes: sum('shadowRefreshes'), rebuilds: sum('shadowRebuilds'),
      hits: sum('shadowHits'), bypass: sum('shadowBypass'),
    },
    gpuQueries: result.gpuQueries,
  };
}

const cell = value => Number.isFinite(value) ? value.toLocaleString('en-US', { maximumFractionDigits: 2 }) : '—';
const pct = value => Number.isFinite(value) ? `${cell(value * 100)}%` : '—';
const signed = value => value > 0 ? `+${cell(value)}` : cell(value);
const mdCell = value => value.replaceAll('\n', ' ').replaceAll('|', '\\|');
const median = values => {
  const sorted = values.filter(Number.isFinite).sort((a, b) => a - b);
  if (!sorted.length) return null;
  return (sorted[Math.floor((sorted.length - 1) / 2)] + sorted[Math.floor(sorted.length / 2)]) / 2;
};

export function markdown(runs, config) {
  const lines = [
    '# Blackwood Pass performance bench', '',
    `Seed 1000 · 96×96 · 6 grandmaster seats · ${config.view} camera · ${config.fog} fog · ${config.seconds}s per run at ${config.speed}×`, '',
    `## Live cold work · shader policy: ${config.strictShaders ? 'strict' : 'report only'}`, '',
    '| Run | Sample | Shader compiles Δ | Program links Δ | Active programs Δ | Models Δ |',
    '|---|---|---:|---:|---:|---:|',
  ];
  for (const r of runs) {
    const { compiledDelta, linkedDelta, programDelta, modelsDelta } = r.summary.coldWork;
    lines.push(`| ${r.id} | ${r.accepted ? 'Accepted' : 'Rejected'} | ${signed(compiledDelta)} | ${signed(linkedDelta)} | ${signed(programDelta)} | ${signed(modelsDelta)} |`);
  }
  lines.push('', '## Checkpoints and counters', '',
    '| Run | Tick range | Checkpoint hash | Shared tick hash checks | Shadow cache hit / rebuild / bypass | Skin LOD hits / candidates | GPU disjoint / missing |',
    '|---|---:|---:|---:|---:|---:|---:|',
  );
  for (const r of runs) {
    const { shadow, skin, gpuQueries } = r.summary;
    lines.push(`| ${r.id} | 13000–${r.endTick} | ${r.checkpoint.stateHash} | ${r.hashChecks ?? 'reference'} | ${shadow.hits} / ${shadow.rebuilds} / ${shadow.bypass} | ${skin.hits} / ${skin.candidates} (${pct(skin.hitRate)}) | ${gpuQueries.disjoint} / ${gpuQueries.missing} |`);
  }
  for (const label of new Set(runs.map(run => run.label))) {
    const group = runs.filter(run => run.label === label && run.accepted);
    if (!group.length) continue;
    lines.push('', `## ${label} · median of ${group.length} run-level statistics`, '',
      '| Metric | Mean | P50 | P95 | P99 | >20 ms | >33.3 ms |',
      '|---|---:|---:|---:|---:|---:|---:|');
    for (const [key, title] of metrics) {
      const m = group.map(run => run.summary.metrics[key]);
      const get = field => median(m.map(stat => stat[field]));
      lines.push(`| ${title} | ${cell(get('mean'))} | ${cell(get('p50'))} | ${cell(get('p95'))} | ${cell(get('p99'))} | ${pct(get('over20'))} | ${pct(get('over33_3'))} |`);
    }
  }
  for (const r of runs) {
    for (const [title, entries] of [['Draws', r.summary.topBeautyDraws], ['Triangles', r.summary.topBeautyTriangles]]) {
      lines.push('', `## ${r.id} · Top 20 beauty offenders by ${title}`, '',
        '| Rank | Role / object / material | Draws | Triangles | Instances | Frames |',
        '|---:|---|---:|---:|---:|---:|');
      entries.forEach(({ key, draws, triangles, instances, frames }, i) =>
        lines.push(`| ${i + 1} | ${mdCell(key)} | ${cell(draws)} | ${cell(triangles)} | ${cell(instances)} | ${cell(frames)} |`));
    }
  }
  lines.push('', 'Per-run distributions, valid sample counts, raw timings, and comparable checkpoint PNGs are stored alongside this table.', '');
  return lines.join('\n');
}
