import { mkdtemp, mkdir, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { expect, it } from 'vitest';
import { isAppPage } from '../src/app-window.js';
import { stageRuntime } from '../src/package-desktop.js';

it('tracks the redirected game window on its own origin', () => {
  const origin = 'http://127.0.0.1:18787';
  expect(isAppPage(origin + '/index.html?scenario=siege_battle#ready', origin)).toBe(true);
  expect(isAppPage('http://127.0.0.1:18788/', origin)).toBe(false);
  expect(isAppPage('about:blank', origin)).toBe(false);
  expect(isAppPage('', origin)).toBe(false);
});

it.each([true, false])('publishes the files supplied by a Node runtime (license present: %s)', async hasLicense => {
  const root = await mkdtemp(path.join(tmpdir(), 'empire-desktop-runtime-'));
  try {
    const stage = path.join(root, 'stage');
    await mkdir(stage);
    const runtime = path.join(root, 'portable-node.exe');
    await writeFile(runtime, 'portable Node');
    if (hasLicense) await writeFile(path.join(root, 'LICENSE'), 'Node license');
    const artifacts = await stageRuntime(stage, runtime);
    const files = await readdir(stage);
    expect(files.includes('NODE-LICENSE.txt')).toBe(hasLicense);
    expect(artifacts.includes('NODE-LICENSE.txt')).toBe(hasLicense);
    if (hasLicense) expect(await readFile(path.join(stage, 'NODE-LICENSE.txt'), 'utf8')).toBe('Node license');
    expect(await readFile(path.join(stage, 'node.exe'), 'utf8')).toBe('portable Node');
    const batch = await readFile(path.join(stage, '启动《代号：帝国》.bat'), 'ascii');
    expect(batch).toContain('"%~dp0node.exe" "%~dp0launcher.mjs" %*\r\n');
  } finally {
    await rm(root, { recursive: true });
  }
});
