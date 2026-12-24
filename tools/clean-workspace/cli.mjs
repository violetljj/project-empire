import { spawn } from 'node:child_process';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { queueJob } from '../job-lock/run.mjs';

const usage = `node tools/clean-workspace/cli.mjs cache [--preview] [--build-trace <Cargo JSONL>]
  cache protects the promoted native desktop debug build and its dependency closure from the successful Cargo trace.
node tools/clean-workspace/cli.mjs assets [--preview|--apply]
  Preview this checkout's obsolete and redundant desktop texture cache. Only --apply removes verified files.
node tools/clean-workspace/cli.mjs share [--preview|--apply]
  Share identical generated desktop exports across the primary and -art worktrees (preview by default).
node tools/clean-workspace/cli.mjs tmp [--preview]
  tmp cleans this checkout’s known WebView caches of closed desktop probes older than 12 hours, not task evidence.
node tools/clean-workspace/cli.mjs target|stale|stamp
  --evidence <Cargo reference JSON>  (optional for target)
  --plan <file>                     (create a new preview plan)
  --apply --plan <file>              (revalidate a plan under exclusive job-lock)

stamp prints the current Cargo input hashes for the repository's worktrees.
target and stale preview by default. Both use PowerShell 7 on Windows.

Target evidence uses successful --message-format=json logs from the same shared target.
{
  "version": 1,
  "worktrees": [{ "path": "<absolute worktree>", "stamp": "<its stamp>",
    "traces": { "build": "dev.jsonl", "test": "test-no-run.jsonl",
      "check": "check.jsonl", "release": "release.jsonl" } }],
  "retired": ["old-build.jsonl"]
}
Include every existing Cargo worktree and any additional current recipes as extra
traces. Use the same configuration when recording and stamping. Log paths may
be relative to the evidence file. A current trace cannot use a different target.

Stale cleanup accepts known finished fixed-rule replay scratch and producer-owned
tmp/clean-workspace/<32-hex-id> scratch with a .completed.json receipt. The receipt
records version 1, kind "empire-disposable-scratch", id, ownerPid and files as an
exact map of relative file paths to SHA-256 hashes. Each entry must be idle for 24h.`;
const { positionals, values } = parseArgs({ allowPositionals: true, options: {
  evidence: { type: 'string' }, plan: { type: 'string' }, apply: { type: 'boolean' }, help: { type: 'boolean' },
  preview: { type: 'boolean' },
  'build-trace': { type: 'string' },
} });
if (values.help) {
  console.log(usage);
} else if (positionals.length === 1 && ['assets', 'share'].includes(positionals[0])) {
  if (process.platform !== 'win32' || (values.preview && values.apply) || values.evidence || values.plan || values['build-trace']) {
    throw new Error(usage);
  }
  const script = fileURLToPath(new URL(positionals[0] === 'share' ? './share.ps1' : './textures.ps1', import.meta.url));
  const args = ['pwsh', '-NoProfile', '-NonInteractive', '-File', script, ...(values.apply ? ['-Apply'] : [])];
  process.exitCode = await queueJob(positionals[0] === 'share' ? 'assets:share' : 'clean:assets', args, { exclusive: true });
} else if (positionals.length === 1 && ['cache', 'tmp'].includes(positionals[0])) {
  try {
    if (process.platform !== 'win32' || values.apply || values.evidence || values.plan) throw new Error(usage);
    const [mode] = positionals;
    if (mode !== 'cache' && values['build-trace']) throw new Error(usage);
    const script = fileURLToPath(new URL('./maintenance.ps1', import.meta.url));
    const command = ['pwsh', '-NoProfile', '-NonInteractive', '-File', script, '-Mode', mode];
    if (values.preview) command.push('-Preview');
    if (values['build-trace']) command.push('-BuildTrace', resolve(values['build-trace']));
    process.exitCode = await queueJob(`clean:${mode}`, command, { exclusive: true });
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
} else {
  try {
    const [mode] = positionals;
    if (values.preview || values['build-trace'] || positionals.length !== 1 || !['target', 'stale', 'stamp'].includes(mode)
      || (mode !== 'target' && values.evidence) || (values.apply && !values.plan)
      || (mode === 'stamp' && values.plan)) throw new Error(usage);
    if (process.platform !== 'win32') throw new Error('This workspace cleaner requires the Windows file-lock provider');
    const script = fileURLToPath(new URL('./clean.ps1', import.meta.url));
    const args = ['-NoProfile', '-NonInteractive', '-File', script, '-Mode', mode];
    if (values.evidence) args.push('-Evidence', resolve(values.evidence));
    if (values.plan) args.push('-PlanPath', resolve(values.plan));
    if (values.apply) args.push('-Apply');
    const child = spawn('pwsh', args, { stdio: 'inherit', windowsHide: true });
    process.exitCode = await new Promise((done, fail) => {
      child.once('error', fail);
      child.once('close', (code, signal) => done(code ?? (signal === 'SIGINT' ? 130 : 1)));
    });
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
