import { execFileSync, spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../../../../', import.meta.url));
const args = process.argv.slice(2);
// The named browser sandbox scenarios and its LAN relay retain their explicit developer entry.
// A normal launch (including EMPIRE_MAP_* overrides) always opens the native desktop client.
const browserTool = args.some(arg => /^(--scenario|--port)(=|$)/.test(arg));
let program;
const env = { ...process.env };
if (browserTool) {
  program = ['--import', 'tsx', 'tools/desktop-launcher/src/launcher.ts', ...args];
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
  program = ['tools/build-cache/cargo.mjs', 'run', '-p', 'empire-client', '--bin', 'empire-client'];
  if (args.length) program.push('--', ...args);
}
const child = spawn(process.execPath, program, { cwd: root, env, stdio: 'inherit' });
child.on('error', error => { console.error(error.message); process.exitCode = 1; });
child.on('close', (code, signal) => { process.exitCode = code ?? (signal === 'SIGINT' ? 130 : 1); });
