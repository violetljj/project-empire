// Standalone Windows test runner. Only built-ins and the receipt helpers travel.
// Do not print child logs: they may contain a private relay endpoint or code.
import { spawn } from 'node:child_process';
import { createHash, randomUUID } from 'node:crypto';
import { once } from 'node:events';
import { createReadStream } from 'node:fs';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { createInterface } from 'node:readline/promises';
import { Writable } from 'node:stream';
import { fileURLToPath } from 'node:url';
import { checkpoint, compareReports } from './checkpoints.mjs';
import { ComparisonIssue, describeMatch, fieldRole, flowCase, parseFieldLine } from './field-flow.mjs';

const dir = fileURLToPath(new URL('.', import.meta.url));
const executable = join(dir, 'field-test.exe');
const reportDir = process.env.LOCALAPPDATA
  ? join(process.env.LOCALAPPDATA, 'ProjectEmpire-QA') : join(dir, 'reports');
const digest = /^[0-9a-f]{64}$/;
const duel = 'network::tests::teams::two_vs_two';
const auditFormat = 'network::tests::teams::legacy_tapes_do_not_claim_world_hashes';
const storage = [
  'compatibility::before_seals_v1_resumes_and_corrupt_trailers_are_not_ignored',
  'compatibility::new_capture_checks_the_active_pack_even_if_the_tape_begins_on_old_rules',
  'recovery::truncation_corruption_and_bad_headers_leave_the_original_intact',
  'recovery::quickload_can_reverse_the_same_tick_and_practice_never_overwrites_the_original',
  'practice_quickload_keeps_both_the_last_step_and_the_source_match',
  'recovery::completed_surrender_can_be_replayed_and_refused_in_practice',
].map(name => 'saves::tests::' + name);

export async function sha256(file) {
  const hash = createHash('sha256');
  for await (const chunk of createReadStream(file)) hash.update(chunk);
  return hash.digest('hex');
}

async function ask(label, privateInput = false) {
  if (!process.stdin.isTTY) return '';
  // Never echo an invitation or a relay URL in a captured console transcript.
  const output = privateInput ? new Writable({ write(_data, _encoding, done) { done(); } }) : process.stdout;
  const prompt = createInterface({ input: process.stdin, output, terminal: true });
  process.stdout.write(label);
  try {
    return (await prompt.question('')).trim();
  } finally {
    prompt.close();
    if (privateInput) process.stdout.write('\n');
  }
}

export async function checkKit(folder) {
  const manifest = JSON.parse(await readFile(join(folder, 'build.json'), 'utf8'));
  const { revision, dirty, dirtyFiles, exeSha256, inputSha256 } = manifest;
  if (!/^[a-f0-9]{40,64}$/.test(revision) || !Number.isSafeInteger(dirtyFiles) ||
      dirtyFiles < 0 || dirty !== (dirtyFiles > 0) || !digest.test(inputSha256)) return;
  for (const name of ['field-test.exe', 'node.exe', 'NODE-LICENSE.txt', 'field-player.mjs',
    'checkpoints.mjs', 'compare.mjs', 'field-flow.mjs']) {
    const expected = name === 'field-test.exe' ? exeSha256 : manifest.companions?.[name];
    if (!digest.test(expected) || await sha256(join(folder, name)) !== expected) return;
  }
  // Deliberate allowlist: never forward arbitrary keys from imported metadata.
  return { revision, dirty, dirtyFiles, exeSha256, inputSha256 };
}

export function available(binary) {
  return new Promise(resolveResult => {
    const proc = spawn(binary, ['--list', '--format', 'terse'], {
      stdio: ['ignore', 'pipe', 'ignore'], windowsHide: true, timeout: 20_000,
    });
    let listing = '';
    proc.stdout.setEncoding('utf8');
    proc.stdout.on('data', text => { listing += text; });
    proc.on('error', () => resolveResult(false));
    proc.on('close', code => {
      const rows = new Set(listing.split(/\r?\n/));
      resolveResult(code === 0 && [duel, flowCase, auditFormat, ...storage].every(id => rows.has(id + ': test')));
    });
  });
}

export function testOutcome(lines, mode, invite) {
  const rows = [];
  const role = fieldRole(mode);
  const seat = role?.seat ?? (mode === 'host' ? 0 : 1);
  let passed = 0;
  for (const line of lines) {
    const point = role ? parseFieldLine(line, mode) : checkpoint(line);
    if (point) rows.push(point);
    const count = /^test result: ok\. (\d+) passed; 0 failed;/.exec(line);
    if (count) passed = Number(count[1]);
    const match = /LAN ROOM ([A-Z0-9]{6}) /.exec(line);
    if (seat === 0 && match) invite?.(match[1]);
  }
  const local = mode === 'storage';
  const expected = local ? storage.length : 1;
  const ok = passed === expected && (local ? rows.length === 0
    : rows.length === 1 && rows[0].seat === seat);
  return { passed, ok, checkpoints: rows };
}

async function run(mode, address, code) {
  const local = mode === 'storage';
  const role = fieldRole(mode);
  const env = Object.fromEntries(Object.entries(process.env).filter(([key]) => !/^EMPIRE_/i.test(key)));
  if (!local) {
    env.EMPIRE_257_RELAY = address;
    env.EMPIRE_LAN_PEER = mode === 'host' || role?.seat === 0 ? 'host' : 'join:' + code;
  }
  if (role) env.EMPIRE_FIELD_MINUTES = String(role.minutes);
  const args = ['--exact', '--test-threads=1', '--nocapture', ...(local ? storage : ['--ignored', role ? flowCase : duel])];
  const child = spawn(executable, args, {
    env, cwd: dir, windowsHide: true, stdio: ['ignore', 'pipe', 'ignore'],
    timeout: role ? (role.minutes * 2 + 8) * 60_000 : 365_000,
  });
  const closed = once(child, 'close');
  // The loopback harness owns a private pipe, not the user's terminal.
  // Do not leave an orphan host waiting five minutes if its peer failed.
  if (process.env.EMPIRE_FIELD_SUPERVISED === '1' && !process.stdin.isTTY) {
    const stop = () => { if (child.exitCode === null) child.kill(); };
    process.stdin.once('end', stop).resume();
    child.once('close', () => { process.stdin.off('end', stop).pause(); });
  }
  const lines = [];
  const deliver = secret => console.log('请私下告诉同伴这组六位码，5 分钟内进入：' + secret);
  for await (const line of createInterface({ input: child.stdout, crlfDelay: Infinity })) {
    if (role && line.includes('LAN FIELD INTERRUPT ')) {
      console.log(role.seat === 0 ? '等访客短断；房主保持在线。'
        : '访客短断：仅在专用测试网络中动手，观察到断线后立即恢复。');
    } else if (role && line.includes('LAN FIELD OFFLINE')) {
      console.log(role.seat === 1 ? '已检测到离线，请立即恢复测试网络。' : '已检测到房间等候访客。');
    } else if (role && line.includes('LAN FIELD RESTORED')) {
      console.log('已重新接入，继续核对下一条指令。');
    } else if (role && /LAN FIELD SYNC (10|20|30|40)$/.test(line)) {
      console.log('本席已同步 ' + line.slice(-2) + ' / 40');
    } else if (line.includes('LAN ROOM ')) testOutcome([line], mode, deliver);
    else if (line.startsWith('test result:') || (role ? line.includes('LAN FIELD RECEIPT ') : checkpoint(line))) lines.push(line);
  }
  const [status] = await closed;
  const result = testOutcome(lines, mode);
  if (status !== 0) result.ok = false;
  if (!result.ok) result.checkpoints = [];
  return result;
}

async function main() {
  const choice = process.argv[2] ?? await ask(
    '\n帝国 · 独立复核（不启动游戏、不上传）\n1 本机存读档　2 双机房主　3 双机访客　4 比对两份报告　0 退出\n' +
    '断线对局 · 仅专用测试网络，访客须手动短断\n5 一分钟房主　6 一分钟访客　7 二十分钟房主　8 二十分钟访客\n请选择：');
  const mode = ({ 1: 'storage', 2: 'host', 3: 'guest', 4: 'compare',
    5: 'duelhost', 6: 'duelguest', 7: 'longhost', 8: 'longguest' })[choice] ?? choice;
  const role = fieldRole(mode);
  if (!role && !['host', 'guest', 'storage', 'compare', 'check'].includes(mode)) return;
  const origin = await checkKit(dir);
  if (!origin || !await available(executable)) {
    console.error('文件不匹配或不能启动。请核对完整目录、64 位 Windows 与 Microsoft VC++ x64 运行库。');
    process.exitCode = 1;
    return;
  }
  if (mode === 'check') return console.log('文件和本机测试入口完整；尚未运行联机或存档测试。');
  if (mode === 'compare') {
    const records = [];
    for (const who of ['房主', '访客']) {
      const raw = await ask(who + '报告（可粘贴完整文件名，输入不回显）：', true);
      const file = raw.replace(/^"(.+)"$/, '$1');
      records.push(JSON.parse(await readFile(resolve(reportDir, file), 'utf8')));
    }
    const result = compareReports(records);
    console.log(describeMatch(result));
    return;
  }
  let address, code;
  if (mode !== 'storage') {
    address = process.env.EMPIRE_LAN_RELAY ?? await ask('双方约定的私有中继地址（输入不回显）：', true);
    if (!/^wss?:\/\//i.test(address) || !URL.canParse(address)) {
      console.error('中继地址无效。请使用双方约定的 ws:// 或 wss:// 地址。');
      process.exitCode = 1;
      return;
    }
    if (mode === 'guest' || role?.seat === 1) {
      code = (process.env.EMPIRE_LAN_JOIN ?? await ask('房主提供的六位码（输入不回显）：', true)).toUpperCase();
      if (!/^[A-Z0-9]{6}$/.test(code)) {
        console.error('六位码格式不对。');
        process.exitCode = 1;
        return;
      }
    }
  }
  await mkdir(reportDir, { recursive: true });
  const startedAt = new Date().toISOString();
  const result = await run(mode, address, code);
  const record = { ...origin, runMode: 'fresh', startedAt, finishedAt: new Date().toISOString(),
    kit: 1, mode, ...result };
  const name = mode + '-' + randomUUID() + '.json';
  await writeFile(join(reportDir, name), JSON.stringify(record, null, 2) + '\n', { flag: 'wx' });
  console.log('已写入 ' + (process.env.LOCALAPPDATA ? '%LOCALAPPDATA%\\ProjectEmpire-QA\\' : 'reports\\') + name);
  if (!result.ok) {
    process.exitCode = 1;
    console.error(mode === 'storage' ? '存读档测试未通过。' : role
      ? '未完成断线、恢复、新令与终局验证。须双方选择同一时长，且确实观察到访客离线。'
      : '测试未通过，请核对双方版本、中继和入房时间。');
  } else {
    console.log(mode === 'storage' ? '本账户临时目录 ' + storage.length + ' 项存读档回归通过。'
      : '本席已完成，请比对同一场的双方报告。单份报告不能证明双机一致。');
  }
}

export function failureNotice(error) {
  return error instanceof ComparisonIssue ? '比对未通过：' + error.message
    : '复核未完成。请核对文件、报告匹配情况和当前账户写入权限。';
}

if (resolve(process.argv[1] ?? '') === fileURLToPath(import.meta.url)) {
  main().catch(error => {
    console.error(failureNotice(error));
    process.exitCode = 1;
  });
}
