// Explicitly local staging only. Never ship a checkout, invite or source
// profile. Copy the matching Node license from the very same installation.
import { constants } from 'node:fs';
import { copyFile, mkdir, readFile, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { requireLease } from '../job-lock/queue.mjs';
import { provenance } from './evidence.mjs';
import { available, checkKit, sha256 } from './field-player.mjs';

const launcher = [
  '@echo off',
  'setlocal',
  '"%~dp0node.exe" "%~dp0field-player.mjs"',
  'pause',
  '',
].join('\r\n');

async function prepare(binary, folder) {
  await requireLease();
  if (process.platform !== 'win32' || process.arch !== 'x64' || parseInt(process.versions.node, 10) < 22) {
    throw Error('请用 Windows x64、Node 22 或更高版本生成复核包。');
  }
  const license = join(dirname(process.execPath), 'LICENSE');
  if (!(await readFile(license)).includes('Node.js contributors')) throw Error('未找到匹配的 Node 许可记录。');
  if (!await available(binary)) throw Error('请提供含联机和存档测试的最新宿主单测程序。');
  const origin = await provenance(binary, { kit: 1, seed: 1000, template: 'blackwood_pass', turns: 30 });
  const { revision, dirty, dirtyFiles, exeSha256, inputSha256 } = origin;
  await mkdir(folder);
  await copyFile(binary, join(folder, 'field-test.exe'), constants.COPYFILE_EXCL);
  const locations = { 'node.exe': process.execPath, 'NODE-LICENSE.txt': license };
  const companions = {};
  for (const name of [...Object.keys(locations), 'field-player.mjs', 'compare.mjs', 'checkpoints.mjs',
    'field-flow.mjs', 'field-checklist.md']) {
    const src = locations[name] ?? fileURLToPath(new URL(name, import.meta.url));
    const dst = join(folder, name);
    await copyFile(src, dst, constants.COPYFILE_EXCL);
    companions[name] = await sha256(dst);
  }
  const meta = { revision, dirty, dirtyFiles, exeSha256, inputSha256, node: process.versions.node, companions };
  await writeFile(join(folder, 'build.json'), JSON.stringify(meta, null, 2) + '\n', { flag: 'wx' });
  if (!await checkKit(folder) || !await available(join(folder, 'field-test.exe'))) {
    throw Error('暂存目录不能独立启动，或文件在复制期间发生变化。');
  }
  await writeFile(join(folder, '开始复核.cmd'), launcher, { flag: 'wx' });
  console.log('已生成本地复核目录。打开「开始复核.cmd」，操作说明见 field-checklist.md。尚未联网。');
}

prepare(...process.argv.slice(2)).catch(error => {
  console.error(error.code === 'EEXIST' ? '请选择一个不存在的新目录，原文件未覆盖。'
    : error.code ? '生成复核包失败，请核对目录、宿主测试程序与本地 Node 安装。' : error.message);
  process.exitCode = 1;
});
