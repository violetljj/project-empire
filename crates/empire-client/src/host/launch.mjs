import { execFileSync, spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { configureCompiler } from './dx12.mjs';
import { withPrepared } from '../../../../tools/job-lock/native.mjs';

const root = fileURLToPath(new URL('../../../../', import.meta.url));
const args = process.argv.slice(2);
// The named browser sandbox scenarios and its LAN relay retain their explicit developer entry.
// A normal launch (including EMPIRE_MAP_* overrides) always opens the native desktop client.
const browserTool = args.some(arg => /^(--scenario|--port)(=|$)/.test(arg));
const env = { ...process.env };
if (browserTool) {
  process.exitCode = await launch(process.execPath, ['--import', 'tsx', 'tools/desktop-launcher/src/launcher.ts', ...args]);
} else {
  let client = join(root, 'crates/empire-client');
  if (!env.BEVY_ASSET_ROOT && !existsSync(join(client, 'assets/manifest.json'))) {
    try {
      const common = execFileSync('git', ['rev-parse', '--path-format=absolute', '--git-common-dir'],
        { cwd: root, encoding: 'utf8', windowsHide: true, stdio: ['ignore', 'pipe', 'ignore'] }).trim();
      client = join(dirname(common), 'crates/empire-client');
    } catch { /* Source archives keep assets alongside the client. */ }
  }
  env.BEVY_ASSET_ROOT ??= client;
  env.EMPIRE_WEBVIEW2_HUD ??= '1';
  // Only build + PE staging hold the shared compiler. The game itself runs
  // outside the job object, with the same cwd, assets, HUD and arguments.
  process.exitCode = await withPrepared('desktop', ({ binary }) => {
    configureCompiler(env, dirname(binary), root);
    return launch(binary, args);
  });
}

function launch(program, argv) {
  return new Promise((done, reject) => {
    const child = spawn(program, argv, { cwd: root, env, stdio: 'inherit' });
    child.once('error', reject);
    child.once('close', (code, signal) => done(code ?? (signal === 'SIGINT' ? 130 : 1)));
  });
}
