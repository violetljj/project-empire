import { execFile } from 'node:child_process';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs, promisify, stripVTControlCharacters } from 'node:util';
import { inheritedLease, requireExclusiveLease } from '../job-lock/queue.mjs';
import { queueJob } from '../job-lock/run.mjs';
import { prepareClient, runClient } from './client.mjs';
import {
  assetId, backendName, BLACKWOOD_PATH, BLACKWOOD_VIEWS, cameraPath, fixedViews, frameReport,
  gpuFromLog, pngViewport, VERSION, VIEWPORT,
} from './protocol.mjs';

const entry = fileURLToPath(import.meta.url);
const tool = dirname(entry);
const repo = resolve(tool, '../..');
const exec = promisify(execFile);
const commandHelp = `
node tools/desktop-review/cli.mjs capture [--backend dx12|vulkan] [--out <目录>]
  [--exe <客户端程序>] [--asset-root <assets 目录>] [--views <机位 JSON>]
  [--look golden|winter] [--settle-seconds 8] [--timeout-seconds 90]
node tools/desktop-review/cli.mjs review --asset <资产 ID> [--asset <资产 ID> ...]
  [--backend dx12|vulkan] [--exe <客户端程序>] [--asset-root <assets 目录>]
node tools/desktop-review/cli.mjs path [--keyframes <镜头路径 JSON>]
  [--backend dx12|vulkan] [--exe <客户端程序>] [--asset-root <assets 目录>]
node tools/desktop-review/cli.mjs compare --baseline <截图目录> --candidate <截图目录>
  [--out <目录>] [--channel-threshold 12] [--max-changed-percent <0–100>]
动态链接的内部构建产物也可用 --exe <原始程序> --lib-dir <对应 Bevy DLL 所在目录>。
`;

const buildExe = process.platform === 'win32' ? 'empire-client.exe' : 'empire-client';
const common = { out: { type: 'string' }, help: { type: 'boolean', short: 'h' } };
const launch = {
  ...common,
  exe: { type: 'string', default: join(repo, 'target', 'debug', buildExe) },
  'lib-dir': { type: 'string' },
  'asset-root': { type: 'string', default: join(repo, 'crates', 'empire-client', 'assets') },
  backend: { type: 'string', default: 'dx12' },
  'timeout-seconds': { type: 'string', default: '90' },
};
const commands = {
  capture: {
    ...launch,
    views: { type: 'string' },
    look: { type: 'string', default: 'golden' },
    'settle-seconds': { type: 'string', default: '8' },
  },
  review: { ...launch, asset: { type: 'string', multiple: true } },
  path: { ...launch, keyframes: { type: 'string' } },
  compare: {
    ...common,
    baseline: { type: 'string' },
    candidate: { type: 'string' },
    'channel-threshold': { type: 'string', default: '12' },
    'max-changed-percent': { type: 'string' },
  },
};

function numberOption(options, flag, min, max) {
  const value = Number(options[flag]);
  if (!options[flag]?.trim() || !Number.isFinite(value) || value < min || value > max) {
    throw new Error(`--${flag} 应在 ${min} 至 ${max} 之间`);
  }
  return value;
}

async function outputFolder(mode, requested) {
  const stamp = new Date().toISOString().replace(/[.:]/gu, '-');
  const folder = resolve(requested ?? join(tool, 'out', `${mode}-${stamp}`));
  await mkdir(dirname(folder), { recursive: true });
  await mkdir(folder);
  return folder;
}

async function loadJson(path) {
  return JSON.parse((await readFile(path, 'utf8')).replace(/^\uFEFF/u, ''));
}

async function storeJson(path, data) {
  await writeFile(path, `${JSON.stringify(data, null, 2)}\n`, { flag: 'wx' });
}

async function launchConfig(values) {
  const executable = resolve(values.exe);
  const assets = resolve(values['asset-root']);
  const libraryDir = values['lib-dir'] ? resolve(values['lib-dir']) : undefined;
  const backend = backendName(values.backend);
  const timeoutSeconds = numberOption(values, 'timeout-seconds', 1, 2_147_483);
  return { executable, assets, backend, timeoutSeconds, client: await prepareClient({ executable, assets, libraryDir, backend, repo }) };
}

async function capturedViewport(png, log) {
  try {
    return pngViewport(await readFile(png));
  } catch (error) {
    throw new Error(`客户端未写出完整截图 ${png}。日志 ${log}`, { cause: error });
  }
}

async function clientReport(log, backend) {
  const diagnostics = stripVTControlCharacters(await readFile(log, 'utf8'));
  const gpu = gpuFromLog(diagnostics);
  if (gpu?.backend !== backend) throw new Error(`无法确认客户端使用 ${backend}。日志 ${log}`);
  return { diagnostics, gpu };
}

async function capture(values) {
  const views = fixedViews(values.views ? await loadJson(values.views) : BLACKWOOD_VIEWS);
  const settleSeconds = numberOption(values, 'settle-seconds', 1, 2_147_482);
  const { look } = values;
  if (look !== 'golden' && look !== 'winter') throw new Error('--look 应为 golden 或 winter');
  const { executable, assets, backend, timeoutSeconds, client } = await launchConfig(values);
  if (timeoutSeconds <= settleSeconds + 1) throw new Error('--timeout-seconds 须大于截图及退出的时间');
  const folder = await outputFolder('capture', values.out);
  const render = { scene: 'slice', look, backend, hook: 'legacy', settleSeconds, skip: ['units'] };
  const images = [];
  for (const view of views) {
    const file = `view-${view.id}.png`;
    const png = join(folder, file);
    const log = join(folder, `view-${view.id}.log`);
    await runClient(client, {
      EMPIRE_SCENE: render.scene,
      EMPIRE_LOOK: look,
      EMPIRE_LAB_FOCUS: view.focus.join(','),
      EMPIRE_LAB_ZOOM: String(view.zoom),
      EMPIRE_SLICE_SKIP: render.skip.join(','),
      EMPIRE_LAB_SECONDS: String(settleSeconds + 1),
      EMPIRE_LAB_SHOT: png,
    }, log, timeoutSeconds * 1000);
    const viewport = await capturedViewport(png, log);
    const { diagnostics, gpu } = await clientReport(log, backend);
    if (!/slice: \d+ buildings and props, \d+ squads/u.test(diagnostics)) {
      throw new Error(`客户端未确认进入黑林竖切片。日志 ${log}`);
    }
    if (images.length && images[0].viewport.some((value, i) => value !== viewport[i])) {
      throw new Error(`截图过程中窗口大小变化。日志 ${log}`);
    }
    images.push({ ...view, file, viewport, gpu });
    console.log(`${view.id} · ${viewport.join('×')} · ${gpu.backend}`);
  }
  await storeJson(join(folder, 'capture.json'), { version: VERSION, render, executable, assets, images });
  console.log(folder);
}

async function review(values) {
  const ids = (values.asset ?? []).map(assetId);
  if (!ids.length || new Set(ids).size !== ids.length) throw new Error('提供一个或多个互异的 --asset ID');
  const { executable, assets, backend, timeoutSeconds, client } = await launchConfig(values);
  const folder = await outputFolder('review', values.out);
  const [width, height] = VIEWPORT;
  const images = [];
  for (const id of ids) {
    const file = `${id}.png`;
    const png = join(folder, file);
    const log = join(folder, `${id}.log`);
    const request = join(folder, `${id}.request.json`);
    await storeJson(request, { version: VERSION, output: png, settleFrames: 60, width, height });
    await runClient(client, {
      EMPIRE_SCENE: 'review', EMPIRE_LOOK: 'golden', EMPIRE_REVIEW_ASSET: id,
      EMPIRE_SHOT_REQUEST: request,
    }, log, timeoutSeconds * 1000);
    const viewport = await capturedViewport(png, log);
    if (viewport[0] !== width || viewport[1] !== height) {
      throw new Error(`审片视口应为 ${width}×${height}。日志 ${log}`);
    }
    const { gpu } = await clientReport(log, backend);
    images.push({ id, file, viewport, gpu });
    console.log(`${id} · ${width}×${height} · ${backend}`);
  }
  await storeJson(join(folder, 'review.json'), { version: VERSION, executable, assets, images });
  console.log(folder);
}

async function measurePath(values) {
  const path = cameraPath(values.keyframes ? await loadJson(values.keyframes) : BLACKWOOD_PATH);
  const { executable, assets, backend, timeoutSeconds, client } = await launchConfig(values);
  const durationSeconds = path.keyframes.at(-1).atSeconds;
  if (path.warmupSeconds + durationSeconds >= timeoutSeconds) {
    throw new Error('--timeout-seconds 须留出加载、预热和路径播放的时间');
  }
  const folder = await outputFolder('path', values.out);
  const request = join(folder, 'path.request.json');
  const output = join(folder, 'frames.json');
  const log = join(folder, 'client.log');
  await storeJson(request, { ...path, output });
  await runClient(client, {
    EMPIRE_SCENE: 'slice', EMPIRE_LOOK: 'golden', EMPIRE_CAMERA_PATH: request,
  }, log, timeoutSeconds * 1000);
  const data = await loadJson(output);
  const summary = frameReport(data, backend);
  const { gpu } = await clientReport(log, backend);
  await storeJson(join(folder, 'result.json'), { version: VERSION, executable, assets, path, gpu, summary });
  console.log(`${gpu.backend} · ${summary.frames} 帧 · P50 ${summary.p50Ms.toFixed(2)} ms · P99 ${summary.p99Ms.toFixed(2)} ms`);
  console.log(folder);
}

async function compare(values) {
  if (!values.baseline || !values.candidate) throw new Error('compare 需要 --baseline 和 --candidate');
  const threshold = numberOption(values, 'channel-threshold', 0, 255);
  if (!Number.isInteger(threshold)) throw new Error('--channel-threshold 应为整数');
  const limit = values['max-changed-percent'] === undefined ? null
    : numberOption(values, 'max-changed-percent', 0, 100);
  const baseline = resolve(values.baseline);
  const candidate = resolve(values.candidate);
  const folder = await outputFolder('compare', values.out);
  const args = [join(tool, 'compare.py'), baseline, candidate, folder, String(threshold)];
  if (limit !== null) args.push(String(limit));
  try {
    const { stdout } = await exec('python', args, { windowsHide: true, env: { ...process.env, PYTHONUTF8: '1' } });
    console.log(stdout.trim());
  } catch (error) {
    if (error.code === 2 && error.stdout?.trim()) {
      console.error(error.stdout.trim());
      process.exitCode = 2;
    } else {
      throw new Error(error.stderr?.trim() || error.message, { cause: error });
    }
  }
}

async function main() {
  const [mode, ...args] = process.argv.slice(2);
  if (mode === undefined || mode === '--help' || mode === '-h') {
    console.log(commandHelp.trim());
    return;
  }
  if (!Object.hasOwn(commands, mode)) throw new Error(`未知命令 ${mode}。使用 --help 查看用法。`);
  const { values } = parseArgs({ args, options: commands[mode] });
  if (values.help) {
    console.log(commandHelp.trim());
    return;
  }
  if (mode === 'compare') {
    await compare(values);
    return;
  }
  if (!inheritedLease()) {
    process.exitCode = await queueJob(`desktop-${mode}`, [process.execPath, entry, mode, ...args], { exclusive: true });
    return;
  }
  await requireExclusiveLease();
  await { capture, review, path: measurePath }[mode](values);
}

main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
