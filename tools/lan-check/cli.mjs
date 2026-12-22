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
--pair-local：双进程分别控制两席并核对同一局的指令和校验，不替代异地双机。
--escort：单独在本机跑长川王畿三端护车。核对市场、停运、护送、交易、保密与逐回合世界。
--portable：临时打包中继，本机直连、断线转发、中继再断再连、付费命令与双进程终局。加 --long 改为 20 分钟。
--field-kit <新目录>：生成同版双机与账户存读档复核包，不连接中继。可指定 --test-bin。
指定中继：设置 EMPIRE_LAN_RELAY（或 --relay ws://...），只跑四席 2v2。
双机：两端分别设置 EMPIRE_LAN_RELAY，同版测试程序先 --host，再 --join 六位房间码。
node tools/lan-check/compare.mjs <房主报告.json> <访客报告.json> 比对同一局的双方记录。
单端通过不能证明两机一致。含凭证的地址只通过环境传入。`;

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
    'pair-local': { type: 'boolean' }, 'field-kit': { type: 'string' }, escort: { type: 'boolean' },
    portable: { type: 'boolean' },
  } });
  if (values.help) return console.log(usage);
  if (values.portable) {
    if (Object.keys(values).some(key => !['test-bin', 'portable', 'long'].includes(key))) throw Error(usage);
    if (process.platform !== 'win32') throw Error('便携中继检查使用 Windows 桌面版打包器。');
    const binary = values['test-bin'] ? resolve(values['test-bin']) : await build();
    const child = spawn(process.execPath, [
      'tools/job-lock/cli.mjs', 'run', '--name', 'lan-check:portable', '--resource', 'sim', '--threads', '2',
      '--', 'pwsh.exe', '-NoProfile', '-NonInteractive', '-File', 'tools/lan-check/portable.ps1',
      binary, values.long ? '20' : '1',
    ], { cwd: root, windowsHide: true, stdio: 'inherit' });
    const [code] = await once(child, 'close');
    process.exitCode = code ?? 1;
    return;
  }
  if (values['field-kit'] !== undefined) {
    if (!values['field-kit'] || Object.keys(values).some(key => !['test-bin', 'field-kit'].includes(key))) {
      throw Error(usage);
    }
    const binary = values['test-bin'] ? resolve(values['test-bin']) : await build();
    const child = spawn(process.execPath, [
      'tools/job-lock/cli.mjs', 'run', '--name', 'lan-check:field-kit', '--resource', 'light',
      '--', process.execPath, 'tools/lan-check/field-kit.mjs', binary, resolve(values['field-kit']),
    ], { cwd: root, windowsHide: true, stdio: 'inherit' });
    const [code] = await once(child, 'close');
    process.exitCode = code ?? 1;
    return;
  }
  const endpoint = values.relay ?? process.env.EMPIRE_LAN_RELAY;
  const join = values.join?.trim().toUpperCase();
  if ((join !== undefined && (!/^[A-Z0-9]{6}$/.test(join) || values.host))
    || (values.escort && (endpoint || values.long || join || values.host || values['pair-local']))
    || (values['pair-local'] && (endpoint || values.long || join || values.host))
    || ((values.host || join) && !endpoint) || (endpoint && values.long)
    || (endpoint && (!URL.canParse(endpoint) || !/^wss?:\/\//i.test(endpoint)))) throw Error(usage);
  const binary = values['test-bin'] ? resolve(values['test-bin']) : await build();
  const role = values.host ? 'host' : join ? 'join:' + join : values['pair-local'] ? 'pair-local'
    : values.escort ? 'escort' : 'local';
  const child = spawn(process.execPath, [
    'tools/job-lock/cli.mjs', 'run', '--name', values.escort ? 'lan-check:escort' : 'lan-check:play',
    '--resource', 'sim', '--threads', values.escort ? '3' : '2',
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
