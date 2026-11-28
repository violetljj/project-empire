export const metrics = [
  ['frameMs', 'Frame interval (ms)'], ['mainMs', 'Main rAF callback (ms)'],
  ['workerMs', 'Worker sim.step (ms)'], ['gpuMs', 'WebGL GPU elapsed (ms)'],
  ['projectObjectMs', 'Three projectObject (ms)'], ['renderBufferDirectMs', 'Three renderBufferDirect (ms)'],
  ['updateMatrixWorldMs', 'World updateMatrixWorld (ms)'],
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
    n, p50: at(.5), p95: at(.95), p99: at(.99),
    ...(timed && {
      over20: n ? sorted.filter(value => value > 20).length / n : null,
      over33_3: n ? sorted.filter(value => value > 33.3).length / n : null,
    }),
  };
}

export function summarize(result) {
  const { frames, ticks } = result;
  const sum = name => frames.reduce((total, row) => total + row[name], 0);
  return {
    metrics: Object.fromEntries(metrics.map(([key]) => [key, distribution(
      key === 'workerMs' ? ticks.map(([, ms]) => ms) : frames.map(row => row[key]), key.endsWith('Ms'),
    )])),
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
const median = values => {
  const sorted = values.filter(Number.isFinite).sort((a, b) => a - b);
  if (!sorted.length) return null;
  return (sorted[Math.floor((sorted.length - 1) / 2)] + sorted[Math.floor(sorted.length / 2)]) / 2;
};

export function markdown(runs, config) {
  const lines = [
    '# Blackwood Pass performance bench', '',
    `Seed 1000 · 96×96 · 6 grandmaster seats · ${config.view} camera · ${config.fog} fog · ${config.seconds}s per run`, '',
    '| Run | Tick range | Checkpoint hash | Shared tick hash checks | Shadow cache hit / rebuild / bypass | Skin LOD hits / candidates | GPU disjoint / missing |',
    '|---|---:|---:|---:|---:|---:|---:|',
  ];
  for (const r of runs) {
    const { shadow, skin, gpuQueries } = r.summary;
    lines.push(`| ${r.id} | 13000–${r.endTick} | ${r.checkpoint.stateHash} | ${r.hashChecks ?? 'reference'} | ${shadow.hits} / ${shadow.rebuilds} / ${shadow.bypass} | ${skin.hits} / ${skin.candidates} (${pct(skin.hitRate)}) | ${gpuQueries.disjoint} / ${gpuQueries.missing} |`);
  }
  for (const label of new Set(runs.map(run => run.label))) {
    const group = runs.filter(run => run.label === label);
    lines.push('', `## ${label} · median of ${group.length} run-level statistics`, '',
      '| Metric | P50 | P95 | P99 | >20 ms | >33.3 ms |',
      '|---|---:|---:|---:|---:|---:|');
    for (const [key, title] of metrics) {
      const m = group.map(run => run.summary.metrics[key]);
      const get = field => median(m.map(stat => stat[field]));
      lines.push(`| ${title} | ${cell(get('p50'))} | ${cell(get('p95'))} | ${cell(get('p99'))} | ${pct(get('over20'))} | ${pct(get('over33_3'))} |`);
    }
  }
  lines.push('', 'Per-run distributions, valid sample counts, raw timings, and comparable checkpoint PNGs are stored alongside this table.', '');
  return lines.join('\n');
}
