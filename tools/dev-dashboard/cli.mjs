import { readFile, mkdir, rename, writeFile, unlink } from 'node:fs/promises';
import { dirname, extname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';
import { spawn } from 'node:child_process';
import { aggregate } from './aggregate.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));

export async function html(data, repository = root) {
  const [css, script] = await Promise.all(['style.css', 'client.js'].map(name => readFile(new URL(name, import.meta.url), 'utf8')));
  // No server, live scripts or external fonts. Never interpolate report text as HTML.
  const json = JSON.stringify({ ...data, base: pathToFileURL(resolve(repository)).href + '/' })
    .replaceAll('<', '\\u003c').replaceAll('>', '\\u003e').replaceAll('&', '\\u0026');
  return `<!doctype html>
<html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src file: data:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>帝国 · 开发控制台</title>
<style>${css}</style></head>
<body><noscript>请启用本地 JavaScript 查看离线报告。</noscript><main id="app"></main>
<dialog id="zoom"><button aria-label="关闭大图">关闭 ×</button><img alt="巡检原图"></dialog>
<div hidden id="toast" role="status"></div>
<script type="application/json" id="snapshot">${json}</script>
<script>${script}</script></body></html>`;
}

async function main() {
  const { values } = parseArgs({ options: {
    out: { type: 'string' }, arena: { type: 'string' }, open: { type: 'boolean' }, quick: { type: 'boolean' },
    json: { type: 'boolean' }, help: { type: 'boolean', short: 'h' },
  } });
  if (values.help) {
    console.log('pnpm dev:dashboard [--arena <联赛目录>] [--quick] [--out <HTML文件>] [--open] | --json\n'
      + '汇总本地报告和队列，默认写入 tmp/dev-dashboard/index.html。--json 只输出数据，不写页面。\n'
      + '--quick 跳过当前默认客户端的源码、运行资产和程序指纹比对。--open 用默认应用打开快照。');
    return;
  }
  if (values.json && (values.open || values.out)) throw new Error('--json 不与 --open 或 --out 合用');
  const path = resolve(root, values.out || 'tmp/dev-dashboard/index.html');
  if (extname(path).toLowerCase() !== '.html') throw new Error('请指定 .html 文件');
  const data = await aggregate(root, values);
  if (values.json) return console.log(JSON.stringify(data));
  const page = await html(data);
  await mkdir(dirname(path), { recursive: true });
  const draft = path + '.' + process.pid + '.part';
  await writeFile(draft, page, { flag: 'wx' });
  try { await rename(draft, path); }
  finally { await unlink(draft).catch(e => { if (e.code !== 'ENOENT') throw e; }); }
  console.log('[dashboard] ' + data.receipts.length + ' 条验收 · ' + data.fixed.length + ' 份回放 · ' + path);
  for (const w of data.warnings) console.warn('[dashboard] ' + w);
  if (values.open) {
    const open = process.platform === 'win32' ? 'explorer.exe' : process.platform === 'darwin' ? 'open' : 'xdg-open';
    const child = spawn(open, [path], { windowsHide: true, detached: true, stdio: 'ignore' });
    child.once('error', e => { console.error(e.message); process.exitCode = 1; });
    child.unref();
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch(error => { console.error('[dashboard]', error.message); process.exitCode = 1; });
}
