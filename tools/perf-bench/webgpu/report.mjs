import { writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { launchBrowser } from '../../qa-visual/browser.mjs';
import { distribution } from '../report.mjs';

export async function comparePictures(url, runs) {
  const first = runs.filter(run => run.round === 1 && !run.error);
  const pairs = first.map(run => [run.pictures.far.file, run.pictures['far-unlit'].file, `${run.mode} shadow coverage`]);
  for (let i = 0; i < first.length; i++) for (const later of first.slice(i + 1)) for (const view of ['near', 'far']) {
    pairs.push([first[i].pictures[view].file, later.pictures[view].file, `${first[i].mode} / ${later.mode} ${view}`]);
  }
  if (!pairs.length) return [];
  const browser = await launchBrowser();
  try {
    const page = await browser.newPage(640, 480);
    await page.goto(`${url}captures/${pairs[0][0]}`);
    return await page.evaluate(async pairs => {
      const decoded = new Map();
      async function pixels(file) {
        if (decoded.has(file)) return decoded.get(file);
        const image = await createImageBitmap(await (await fetch(`/captures/${file}`)).blob());
        const canvas = new OffscreenCanvas(image.width, image.height);
        const ctx = canvas.getContext('2d', { willReadFrequently: true });
        ctx.drawImage(image, 0, 0);
        const data = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
        image.close();
        decoded.set(file, data);
        return data;
      }
      const results = [];
      for (const [a, b, label] of pairs) {
        const x = await pixels(a), y = await pixels(b);
        if (x.length !== y.length) throw new Error(`Different image sizes: ${label}`);
        let error = 0, changed = 0;
        for (let i = 0; i < x.length; i += 4) {
          const r = Math.abs(x[i] - y[i]), g = Math.abs(x[i + 1] - y[i + 1]), b = Math.abs(x[i + 2] - y[i + 2]);
          error += r + g + b;
          if (Math.max(r, g, b) > 12) changed++;
        }
        results.push({ label, files: [a, b], meanRgbError: error / (x.length / 4 * 3), pixelsOver12: changed / (x.length / 4) });
      }
      return results;
    }, pairs);
  } finally { await browser.close(); }
}

function summarize(run) {
  if (run.error) return { mode: run.mode, round: run.round, error: run.error };
  const { frames, gpu } = run;
  const stat = field => distribution(frames.map(frame => frame[field]), true);
  const shadow = frames.filter(frame => frame.shadowPasses);
  const sum = field => frames.reduce((total, frame) => total + frame[field], 0);
  return { mode: run.mode, round: run.round, meta: run.meta, pictures: run.pictures, backgroundCpu: run.backgroundCpu,
    contended: run.contended, warmup: run.warmup, interval: stat('frameMs'), cpu: stat('cpuMs'), render: stat('renderMs'),
    shadowCpu: distribution(shadow.map(frame => frame.shadowMs)), shadowFrames: shadow.length,
    gpu: distribution(gpu.map(sample => sample.full)), shadowGpu: distribution(gpu.map(sample => sample.shadow)),
    pipelinesDuringSample: sum('pipelineBuilds'), bundleUses: sum('bundleUses'), bundleEncodes: sum('bundleEncodes') };
}

function median(values) {
  const sorted = values.filter(Number.isFinite).sort((a, b) => a - b);
  const middle = (sorted.length - 1) / 2;
  return sorted.length ? (sorted[Math.floor(middle)] + sorted[Math.ceil(middle)]) / 2 : null;
}

function aggregate(summaries, modes) {
  return modes.map(mode => {
    const runs = summaries.filter(run => run.mode === mode && !run.error);
    const fields = ['interval', 'cpu', 'render', 'shadowCpu', 'gpu', 'shadowGpu'];
    const metrics = Object.fromEntries(fields.map(field => [field, Object.fromEntries(
      ['p50', 'p95', 'p99', 'over33_3'].map(stat => [stat, median(runs.map(run => run[field][stat]))]),
    )]));
    return { mode, n: runs.length, contended: runs.filter(run => run.contended).length, ...metrics };
  });
}

function checkComparison(runs, pictures) {
  const findings = [];
  const first = new Map(runs.filter(run => run.round === 1 && !run.error).map(run => [run.mode, run]));
  const gl = first.get('gl'), gpu = first.get('gpu');
  if (gl && gpu) {
    const fields = ['draws', 'triangles', 'shadowDraws', 'shadowTriangles', 'visibleSectors', 'shadowSectors'];
    for (const pose of ['near', 'far']) {
      if (fields.some(field => gl.pictures[pose][field] !== gpu.pictures[pose][field])) {
        findings.push(`WebGL2 and WebGPU drew different geometry at ${pose}`);
      }
    }
    const vendor = (run) => run.meta.adapter.vendor?.toLowerCase().match(/nvidia|intel|amd|apple/)?.[0];
    if (vendor(gl) && vendor(gpu) && vendor(gl) !== vendor(gpu)) findings.push('The renderers selected different GPU vendors');
  }
  for (const pair of pictures) {
    if (pair.label.endsWith('shadow coverage')) {
      if (pair.pixelsOver12 < 0.002) findings.push(`Missing visible ${pair.label}`);
    } else if (pair.meanRgbError > 0.5 || pair.pixelsOver12 > 0.005) {
      findings.push(`Images differ beyond the comparison tolerance at ${pair.label}`);
    }
  }
  for (const run of runs) {
    if (run.error) findings.push(`${run.mode} round ${run.round} failed`);
    else if (run.pipelinesDuringSample) findings.push(`${run.mode} round ${run.round} built ${run.pipelinesDuringSample} pipelines during timing`);
  }
  return { passed: !findings.length, findings };
}

function markdown(protocol, runs, combined, pairs, comparison) {
  const { fixture, config } = protocol;
  const ms = value => Number.isFinite(value) ? value.toFixed(2) : '—';
  const triple = value => [value.p50, value.p95, value.p99].map(ms).join(' / ');
  const percent = value => Number.isFinite(value) ? (value * 100).toFixed(2) + '%' : '—';
  const rows = ['# Blackwood Pass · WebGL2 / WebGPU', '',
    `Seed ${fixture.seed} · tick ${fixture.tick} · hash ${fixture.stateHash} · ${fixture.players} seats · ${fixture.captured} captured entities · ${fixture.models} GLBs`,
    '', `${config.width} × ${config.height} · DPR 1 · moving camera · recorded poses · 2048² directional shadow at up to 8 Hz.`,
    '', 'Both backends use the same r175 WebGPURenderer scene and node materials. The render bundle variant reuses shadow draw commands for opaque rigid sectors. The fixture uses a recorded battle, simplified terrain shading and a shared shadow pass. The production client has its own shadow cache and gameplay integration.',
    '', '## Median across rounds', '', '| Mode | Valid rounds | Frame interval P50 / P95 / P99 (ms) | >33.3 ms | CPU P50 / P95 / P99 (ms) | Shadow CPU P50 / P95 (ms) | Full / shadow GPU P50 (ms) |',
    '|---|---:|---:|---:|---:|---:|---:|'];
  for (const r of combined) rows.push(`| ${r.mode} | ${r.n} | ${triple(r.interval)} | ${percent(r.interval.over33_3)} | ${triple(r.cpu)} | ${ms(r.shadowCpu.p50)} / ${ms(r.shadowCpu.p95)} | ${ms(r.gpu.p50)} / ${ms(r.shadowGpu.p50)} |`);
  rows.push('', '## Individual rounds', '',
    '| Mode | Round | Frames | Frame interval P50 / P95 / P99 (ms) | >33.3 ms | CPU P50 / P95 / P99 (ms) | Shadow frames | Bundles encoded / used | Background CPU |',
    '|---|---:|---:|---:|---:|---:|---:|---:|---:|');
  for (const r of runs) {
    if (r.error) rows.push(`| ${r.mode} | ${r.round} | failed |`);
    else rows.push(`| ${r.mode} | ${r.round} | ${r.interval.n + 1} | ${triple(r.interval)} | ${percent(r.interval.over33_3)} | ${triple(r.cpu)} | ${r.shadowFrames} | ${r.bundleEncodes} / ${r.bundleUses} | ${percent(r.backgroundCpu)}${r.contended ? ' (contended)' : ''} |`);
  }
  rows.push('', 'GPU timestamps are resolved on separate fixed poses with a forced shadow refresh. `—` indicates unavailable timestamps.',
    '', '## Captured frames', '', '| Comparison | Mean RGB error (0–255) | Pixels with >12 difference |', '|---|---:|---:|');
  for (const pair of pairs) rows.push(`| ${pair.label} | ${pair.meanRgbError.toFixed(4)} | ${(100 * pair.pixelsOver12).toFixed(4)}% |`);
  rows.push('', `Workload and image comparison: ${comparison.passed ? 'PASS' : 'FAIL'}.`,
    'Two poses are compared with mean RGB error ≤0.5 and at most 0.5% of pixels over 12. The shadow-opacity check requires at least 0.2% of pixels to change by more than 12.');
  for (const finding of comparison.findings) rows.push(`- ${finding}`);
  for (const run of runs.filter(run => run.error)) rows.push('', `- ${run.mode} round ${run.round}: ${run.error.replaceAll('\n', ' ')}`);
  return rows.join('\n') + '\n';
}

export async function writeSummary(out, protocol, runs, pictures) {
  const summaries = runs.map(summarize);
  const combined = aggregate(summaries, protocol.config.modes);
  const comparison = checkComparison(summaries, pictures);
  await writeFile(join(out, 'summary.json'), JSON.stringify({ protocol, runs: summaries, combined, pictures, comparison }, null, 2) + '\n');
  await writeFile(join(out, 'summary.md'), markdown(protocol, summaries, combined, pictures, comparison));
  return comparison;
}
