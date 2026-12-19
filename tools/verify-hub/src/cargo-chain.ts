// A strict chain needs one admission, not another trip behind an entire
// tournament between Clippy and the tests it just unblocked.
import { spawnSync } from 'node:child_process';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import type { Step } from './planner.js';
import type { Result } from './report.js';

const entry = fileURLToPath(import.meta.url);

export function cargoChain(steps: Step[]): Step[] {
  const chain = steps.filter(s => s.command === 'cargo');
  if (chain.length < 2 || !chain.every((s, i) => !s.cwd && (i === 0
    ? !s.after?.length : s.after?.length === 1 && s.after[0] === chain[i-1]!.id))) return [];
  return chain;
}

export function chainJob(chain: Step[]): Step {
  const payload = Buffer.from(JSON.stringify(chain.map(({ id, args }) => ({ id, args })))).toString('base64url');
  return { id: 'cargo:chain', command: 'node', args: [
    'tools/job-lock/cli.mjs', 'run', '--name', 'cargo:chain', '--resource', 'compile', '--',
    process.execPath, '--import', 'tsx', entry, payload,
  ] };
}

// Only the first step paid for admission and worker startup. If the worker
// stopped without its final receipt, never report a partial or empty PASS.
export function splitChain(chain: Step[], result: Result): Result[] {
  const marker = /^EMPIRE_CARGO_CHAIN (\d+(?:,\d+)*)\r?$/m.exec(result.tail);
  const durations = marker?.[1]?.split(',').map(Number) ?? [];
  const valid = durations.length > 0 && durations.length <= chain.length
    && (result.status !== 'PASS' || durations.length === chain.length);
  const count = valid ? durations.length : 1;
  const first = Math.max(result.waitMs ?? 0, result.ms - durations.slice(1).reduce((a, b) => a+b, 0));
  return chain.map((step, i): Result => {
    if (i >= count) return { status: 'SKIP', ms: 0, tail: '前置未通过 ' + chain[count-1]!.id };
    const failed = i === count-1 && (!valid || result.status !== 'PASS');
    return { status: failed ? 'FAIL' : 'PASS', ms: i === 0 ? first : durations[i]!,
      waitMs: i === 0 ? result.waitMs : 0,
      tail: !failed ? '' : (valid ? '' : 'Cargo 检查缺少完整回执\n') + result.tail.replace(marker?.[0] ?? '', '') };
  });
}

async function worker() {
  const { requireLease } = await import('../../job-lock/queue.mjs');
  if ((await requireLease()).resource !== 'compile') throw new Error('Cargo chain needs a compile lease');
  const steps: Pick<Step, 'id' | 'args'>[] = JSON.parse(Buffer.from(process.argv[2]!, 'base64url').toString());
  const durations: number[] = [];
  for (const { id, args } of steps) {
    console.log('[cargo-chain] ' + id);
    const start = performance.now();
    const child = spawnSync(process.execPath, ['tools/build-cache/cargo.mjs', ...args],
      { stdio: 'inherit', windowsHide: true });
    durations.push(Math.round(performance.now() - start));
    if (child.error) console.error(child.error);
    if (child.status !== 0) {
      process.exitCode = child.status ?? 1;
      break;
    }
  }
  console.log('\nEMPIRE_CARGO_CHAIN ' + durations.join(','));
}

if (process.argv[1] && resolve(process.argv[1]) === entry) {
  worker().catch(error => { console.error(error); process.exitCode = 1; });
}
