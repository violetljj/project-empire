// Build and run in separate lanes so waiting for a remote partner never holds Cargo.
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { resolve } from 'node:path';
import { createInterface } from 'node:readline';
import { parseArgs } from 'node:util';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../../', import.meta.url));
const usage = `node tools/lan-check/cli.mjs [--test-bin <empire_host-*.exe>] [--long]
默认：临时回环中继，实测组队、托管、断线与抖动；--long 另跑 20 分钟共管。
指定中继：设置 EMPIRE_LAN_RELAY（或 --relay ws://...），只跑四席 2v2。
双机：两端分别设置 EMPIRE_LAN_RELAY，同版测试程序先 --host，再 --join 六位房间码。
比对两端 tick=90 的 hash；每端单独通过不能证明两机一致。含凭证的地址只通过环境传入。`;

async function build() {
  const child = spawn(process.execPath, [
    'tools/job-lock/cli.mjs', 'run', '--name', 'lan-check:build', '--resource', 'compile', '--',
    'cargo', 'test', '--locked', '-p', 'empire-host', '--lib', '--jobs', '8', '--no-run',
    '--message-format=json-render-diagnostics',
  ], { cwd: root, windowsHide: true, stdio: ['ignore', 'pipe', 'inherit'] });
  const done = once(child, 'close');
  let binary;
  for await (const line of createInterface({ input: child.stdout })) {
    if (!line.startsWith('{')) continue;
    const record = JSON.parse(line);
    if (record.reason === 'compiler-artifact' && record.target.name === 'empire_host'
      && record.profile.test && record.executable) binary = record.executable;
  }
  const [code] = await done;
  if (code !== 0 || !binary) throw Error('本轮未能构建 empire-host 测试程序。');
  return binary;
}

async function main() {
  const { values } = parseArgs({ options: {
    help: { type: 'boolean' }, host: { type: 'boolean' }, join: { type: 'string' },
    relay: { type: 'string' }, long: { type: 'boolean' }, 'test-bin': { type: 'string' },
  } });
  if (values.help) return console.log(usage);
  const endpoint = values.relay ?? process.env.EMPIRE_LAN_RELAY;
  const join = values.join?.trim().toUpperCase();
  if ((join !== undefined && (!/^[A-Z0-9]{6}$/.test(join) || values.host))
    || ((values.host || join) && !endpoint) || (endpoint && values.long)
    || (endpoint && (!URL.canParse(endpoint) || !/^wss?:\/\//i.test(endpoint)))) throw Error(usage);
  const binary = values['test-bin'] ? resolve(values['test-bin']) : await build();
  const role = values.host ? 'host' : join ? 'join:' + join : 'local';
  const child = spawn(process.execPath, [
    'tools/job-lock/cli.mjs', 'run', '--name', 'lan-check:play', '--resource', 'sim', '--threads', '4',
    '--', process.execPath, '--import', 'tsx', 'tools/lan-check/run.mjs', binary,
  ], {
    cwd: root, windowsHide: true, stdio: 'inherit',
    env: { ...process.env, EMPIRE_LAN_RELAY: endpoint ?? '', EMPIRE_LAN_PEER: role,
      EMPIRE_LAN_LONG: values.long ? '1' : '0' },
  });
  const [code] = await once(child, 'close');
  process.exitCode = code ?? 1;
}

main().catch(error => { console.error(error.message); process.exitCode = 1; });
