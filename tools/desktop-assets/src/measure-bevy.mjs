import { execFile, spawn } from 'node:child_process';
import { delimiter, dirname, resolve } from 'node:path';
import { createInterface } from 'node:readline';
import { promisify } from 'node:util';
import { applyProbeDefaults } from '../../desktop-review/gpu-env.mjs';

const exec = promisify(execFile);
const executable = resolve(process.argv[2] ?? 'target/debug/examples/ktx2-probe.exe');
const assets = resolve(process.argv[3] ?? 'crates/empire-client/assets');
const repeats = Number(process.argv[4] ?? '5');
if (!Number.isInteger(repeats) || repeats < 1) throw new Error('The repeat count must be a positive integer');
const profile = dirname(dirname(executable));
const { stdout: targetLibDir } = await exec('cmd.exe', ['/d', '/c', 'rustc --print target-libdir'], {
  windowsHide: true,
});
const pathKey = Object.keys(process.env).find(key => key.toUpperCase() === 'PATH') ?? 'PATH';
const probeEnv = {
  ...process.env,
  RUST_LOG: 'warn',
  [pathKey]: [profile, resolve(profile, 'deps'), targetLibDir.trim(), process.env[pathKey] ?? ''].join(delimiter),
};
applyProbeDefaults(probeEnv);

async function gpuMemory(pid) {
  const script = [
    '$rows = Get-CimInstance -ClassName Win32_PerfRawData_GPUPerformanceCounters_GPUProcessMemory',
    `$match = $rows | Where-Object { $_.Name -like 'pid_${pid}_*' }`,
    "if ($match) { $d = ($match | Measure-Object -Property DedicatedUsage -Sum).Sum; $s = ($match | Measure-Object -Property SharedUsage -Sum).Sum; Write-Output ('{0} {1}' -f [uint64]$d, [uint64]$s) }",
  ].join('\n');
  const { stdout } = await exec('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command', script], {
    windowsHide: true,
    timeout: 15_000,
  });
  const values = stdout.trim().match(/^(\d+) (\d+)$/u);
  return values
    ? { dedicatedBytes: Number(values[1]), sharedBytes: Number(values[2]) }
    : null;
}

async function probe(backend, format) {
  const child = spawn(executable, [backend, format, assets, '--sample-wddm'], {
    env: probeEnv,
    windowsHide: true,
    stdio: ['pipe', 'pipe', 'pipe'],
  });
  const finished = new Promise(resolve => {
    child.once('exit', (code, signal) => resolve({ code, signal }));
    child.once('error', error => resolve({ error }));
  });
  const lines = createInterface({ input: child.stdout });
  let stderr = '';
  child.stderr.on('data', bytes => { stderr += bytes.toString(); });
  let before, after, sample;
  const timeout = setTimeout(() => child.kill(), 90_000);
  try {
    for await (const line of lines) {
      if (line === 'KTX2_PROBE_ready') {
        before = await gpuMemory(child.pid);
        child.stdin.write('\n');
      } else if (line === 'KTX2_PROBE_sample') {
        after = await gpuMemory(child.pid);
        child.stdin.write('\n');
      } else if (line.startsWith('KTX2_PROBE ')) {
        sample = JSON.parse(line.slice('KTX2_PROBE '.length));
      }
    }
    const status = await finished;
    if (status.error) throw status.error;
    if (status.code !== 0 || !sample) {
      throw new Error(`${backend} ${format} probe failed (${status.signal ?? status.code}): ${stderr.trim()}`);
    }
  } finally {
    clearTimeout(timeout);
    if (child.exitCode === null && child.signalCode === null) child.kill();
  }
  return {
    ...sample,
    wddmBaseline: before,
    wddmAfter: after,
    wddmDelta: before && after ? {
      dedicatedBytes: after.dedicatedBytes - before.dedicatedBytes,
      sharedBytes: after.sharedBytes - before.sharedBytes,
    } : null,
  };
}

function median(values) {
  const observed = values.filter(value => value !== null && value !== undefined).sort((a, b) => a - b);
  if (!observed.length) return null;
  const middle = Math.floor(observed.length / 2);
  const value = observed.length % 2 ? observed[middle] : (observed[middle - 1] + observed[middle]) / 2;
  return +value.toFixed(3);
}

const results = [];
for (const backend of ['dx12', 'vulkan']) {
  // Discard one run from each image format so both measured arms have warm disk cache.
  for (const format of ['png', 'ktx2']) await probe(backend, format);
  const runs = { png: [], ktx2: [] };
  for (let i = 0; i < repeats; i++) {
    for (const format of (i % 2 ? ['png', 'ktx2'] : ['ktx2', 'png'])) {
      runs[format].push(await probe(backend, format));
    }
  }
  for (const format of ['png', 'ktx2']) {
    const samples = runs[format];
    results.push({
      backend,
      format,
      adapter: samples[0].adapter,
      maps: samples[0].textures.length,
      diskBytes: samples[0].diskBytes,
      texturePayloadBytes: samples[0].texturePayloadBytes,
      medianDecodedMs: median(samples.map(x => x.decodedMs)),
      medianGpuReadyMs: median(samples.map(x => x.gpuReadyMs)),
      medianWgpuAllocatedBytes: median(samples.map(x => x.wgpuAllocatorDelta?.allocatedBytes)),
      medianWddmDedicatedBytes: median(samples.map(x => x.wddmDelta?.dedicatedBytes)),
      medianWddmSharedBytes: median(samples.map(x => x.wddmDelta?.sharedBytes)),
      samples,
    });
  }
}
console.log(JSON.stringify({ bevy: '0.20.1', repeatedWarmSamples: repeats, results }, null, 2));
