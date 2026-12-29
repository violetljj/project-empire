// Local authoring session. The browser can send recipes, never a command,
// executable, path or arbitrary match document.
import { createServer } from 'node:http';
import { execFileSync, spawn } from 'node:child_process';
import { closeSync, existsSync, openSync, readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { join, dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { applyProbeDefaults } from '../../desktop-review/gpu-env.mjs';
import { compileRecipe } from './recipe.mjs';

const root = fileURLToPath(new URL('../../../', import.meta.url));
const { values } = parseArgs({
  options: {
    driver: { type: 'string' },
    client: { type: 'string' },
    open: { type: 'boolean' },
  },
});
const driver = resolve(values.driver ?? join(root, 'target/release/empire-map-preview.exe'));
const client = resolve(values.client ?? join(root, 'target/debug/empire-client.exe'));
const registry = join(root, 'crates/empire-client/src/host/registry.generated.json');
if (!existsSync(driver)) throw Error('请先运行 tools/map-preview/workshop/start.cmd 构建地图生成器。');
const assets = new Map([
  ['/', 'index.html'],
  ['/app.js', 'app.js'],
  ['/atlas.js', 'atlas.js'],
  ['/style.css', 'style.css'],
]);
const work = join(root, 'tools/map-preview/out/workshop');
let game, timer;

function generate(recipe) {
  const job = compileRecipe(recipe);
  const input = JSON.stringify({ ...job, registry, scratch: work });
  let result;
  try {
    result = JSON.parse(
      execFileSync(driver, [], { input, windowsHide: true, maxBuffer: 16 * 1024 * 1024, timeout: 20000 })
    );
  } catch (error) {
    const detail = String(error.stderr ?? error.message)
      .split('\n')[0]
      .slice(0, 200);
    throw Error('未生成合格地图，请调整资源或换种子。' + detail);
  }
  const [map, report] = result;
  const pass = report.attempts.at(-1);
  return {
    map,
    floor: pass.floor,
    attempts: report.attempts.length,
    skeleton: job.skeleton,
    lots: pass.draws
      .filter((x) => x.siteId.startsWith('lot_'))
      .flatMap((x) => x.picks.map((p) => ({ ...p, cell: x.cell, id: x.siteId.slice(4) }))),
  };
}

async function play(map, preview) {
  if (!existsSync(client)) throw Error('找不到桌面客户端，请先构建 desktop:build。');
  if (game) throw Error('请先退出上一个工作台对局。');
  const size = map.playerStarts.length;
  const players = Array.from({ length: size }, (_, i) => ({
    playerId: i,
    team: i < size / 2 ? 1 : 2,
    colorIndex: i,
    name: i ? '军府 ' + (i + 1) : '主君',
    civId: i < size / 2 ? 'aegis_kingdom' : 'steppe_khanate',
    isAI: !preview && i !== 0,
  }));
  const config = {
    map,
    seed: map.seed,
    players,
    ruleset: 'desktop_v1',
    revealMode: preview ? 'visible' : 'explored',
  };
  mkdirSync(work, { recursive: true });
  const file = join(work, `play-${process.pid}.json`);
  writeFileSync(file, JSON.stringify(config), { flag: 'wx' });
  const env = {
    ...process.env,
    BEVY_ASSET_ROOT: join(root, 'crates/empire-client'),
    EMPIRE_MATCH_CONFIG: file,
    EMPIRE_CONTENT_REGISTRY: registry,
    EMPIRE_GRAPHICS: 'high',
    EMPIRE_AUDIO: '0',
    EMPIRE_ASSET_WATCH: '0',
    WGPU_BACKEND: 'vulkan',
  };
  for (const key of [
    'EMPIRE_MAP_SKELETON',
    'EMPIRE_SCENARIO',
    'EMPIRE_LOOKDEV_FOG',
    'EMPIRE_AI',
    'EMPIRE_LAB_FOCUS',
    'EMPIRE_LAB_ZOOM',
  ])
    delete env[key];
  if (preview) {
    applyProbeDefaults(env);
    Object.assign(env, {
      EMPIRE_WEBVIEW2_HUD: '0',
      EMPIRE_AI: 'off',
      EMPIRE_LAB_FOCUS: `${map.width / 2},${map.width / 2}`,
      EMPIRE_LAB_ZOOM: '40',
    });
  } else env.EMPIRE_WEBVIEW2_HUD = '1';
  await new Promise((resolve, reject) => {
    const log =
      env.EMPIRE_MATCH_PROBE === '1' ? openSync(join(work, `client-${process.pid}.log`), 'w') : null;
    try {
      const stdio = log === null ? 'ignore' : ['ignore', log, log];
      game = spawn(client, [], { cwd: dirname(client), env, stdio, detached: true });
    } finally {
      if (log !== null) closeSync(log);
    }
    game.once('spawn', resolve);
    game.once('error', reject);
    game.once('close', () => {
      // This process created the launch sheet exclusively. Exports belong
      // to the browser; only this transient handoff is ours to retire.
      try {
        execFileSync(
          'pwsh.exe',
          ['-NoProfile', '-Command', 'Remove-Item -LiteralPath $env:EMPIRE_MATCH_CONFIG'],
          { env, windowsHide: true }
        );
      } catch (e) {
        console.warn('临时对局文件未回收：', file, e.message);
      }
      game = null;
    });
    game.unref();
  });
}

const server = createServer(async (req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('Content-Security-Policy', "default-src 'self'; frame-ancestors 'none'; object-src 'none'");
  if (req.headers.host !== address) return res.writeHead(403).end();
  if (req.url === '/favicon.ico') return res.writeHead(204).end();
  clearTimeout(timer);
  timer = setTimeout(() => server.close(), 30 * 60 * 1000);
  if (req.method === 'GET' && assets.has(req.url)) {
    const path = assets.get(req.url);
    const type = path.endsWith('html') ? 'text/html' : path.endsWith('js') ? 'text/javascript' : 'text/css';
    res.setHeader('Content-Type', type + '; charset=utf-8');
    return res.end(readFileSync(new URL(path, import.meta.url)));
  }
  if (
    req.method !== 'POST' ||
    req.headers.origin !== origin ||
    req.headers['content-type'] !== 'application/json' ||
    !['/generate', '/view', '/play'].includes(req.url)
  )
    return res.writeHead(403).end();
  res.setHeader('Content-Type', 'application/json');
  try {
    let body = '';
    for await (const chunk of req) {
      body += chunk;
      if (body.length > 4096) throw Error('配方过长');
    }
    const result = generate(JSON.parse(body));
    if (req.url === '/generate') return res.end(JSON.stringify(result));
    await play(result.map, req.url === '/view');
    res.end('{}');
  } catch (e) {
    res.statusCode = 422;
    res.end(JSON.stringify({ error: e.message }));
  }
});
let address, origin;
server.listen(0, '127.0.0.1', () => {
  address = '127.0.0.1:' + server.address().port;
  origin = 'http://' + address;
  console.log(origin);
  if (values.open)
    spawn('rundll32.exe', ['url.dll,FileProtocolHandler', origin], {
      windowsHide: true,
      stdio: 'ignore',
    }).unref();
});
