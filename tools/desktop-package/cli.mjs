import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, readFileSync, realpathSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { inheritedLease, requireLease } from '../job-lock/queue.mjs';
import { queueJob } from '../job-lock/run.mjs';

const entry = fileURLToPath(import.meta.url);
const source = realpathSync.native(resolve(dirname(entry), '../..'));
const gitPath = (cwd, flag) => realpathSync.native(execFileSync('git',
  ['rev-parse', '--path-format=absolute', flag], { cwd, encoding: 'utf8', windowsHide: true }).trim());
const same = (a, b) => a.toLowerCase() === b.toLowerCase();

async function main() {
  const { values } = parseArgs({ options: {
    'build-checkout': { type: 'string' }, 'out-dir': { type: 'string' },
    bc: { type: 'boolean' }, png: { type: 'boolean' }, 'assets-dir': { type: 'string' },
    check: { type: 'boolean' }, help: { type: 'boolean', short: 'h' },
  } });
  if (values.help) {
    console.log('pnpm desktop:package [--bc | --png] [--check | --out-dir <new-directory> | --assets-dir <new-directory>] [--build-checkout <checkout>]\n--check checks the complete runtime inventory without compiling or writing an archive.\n--out-dir reserves a new directory instead of replacing the default ZIP.\nDefault: universal with PNG fallback. Use this for unknown or mixed hardware.\n--bc writes a distinct -bc ZIP requiring BC7 hardware.\n--png writes a distinct -png ZIP for hardware without BC7. Prefer --bc on BC7 devices.\n--assets-dir prepares runtime files for a matching BEVY_ASSET_ROOT client (no Cargo or ZIP).\nPython 3.14+ with NumPy enables lossless motion and mapped-model packing. Otherwise retain PNGs and regular GLBs.\nBuild the Windows x64 release in an exclusive job and archive this checkout’s desktop assets.');
    return 0;
  }
  if (process.platform !== 'win32') throw new Error('The desktop release needs Windows x64.');
  if (values.bc && values.png) throw new Error('--bc and --png are mutually exclusive.');
  const profile = values.bc ? ['--bc'] : values.png ? ['--png'] : [];
  const python = ['-B', join(dirname(entry), 'package.py'), ...profile];
  const options = { cwd: source, windowsHide: true, stdio: 'inherit',
    env: { ...process.env, PYTHONUTF8: '1', EMPIRE_PACKAGE_NODE: process.execPath } };
  if (values['assets-dir'] !== undefined) {
    if (values.check || values['out-dir'] !== undefined || values['build-checkout'] !== undefined) {
      throw new Error('--assets-dir accepts only an optional --bc or --png flag.');
    }
    const folder = resolve(values['assets-dir']);
    if (existsSync(folder)) throw new Error('--assets-dir must be a new directory.');
    if (!inheritedLease()) {
      return queueJob('desktop runtime assets', [process.execPath, entry, ...profile, '--assets-dir', folder],
        { cwd: source, resource: 'light', outputs: [folder] });
    }
    await requireLease();
    const result = spawnSync('python.exe', [...python, '--assets-dir', source, folder], options);
    if (result.error) throw result.error;
    return result.status ?? 1;
  }
  if (values.check) {
    if (values['out-dir'] !== undefined) throw new Error('--check does not create an --out-dir.');
    const result = spawnSync('python.exe', [...python, '--check', source], options);
    if (result.error) throw result.error;
    return result.status ?? 1;
  }
  const output = values['out-dir'] === undefined ? [] : [resolve(values['out-dir'])];
  if (output.length && existsSync(output[0])) throw new Error('--out-dir must be a new directory.');
  const build = realpathSync.native(resolve(values['build-checkout'] ?? source));
  const common = gitPath(source, '--git-common-dir');
  if (!same(common, gitPath(build, '--git-common-dir')) || !same(build, gitPath(build, '--show-toplevel'))) {
    throw new Error('--build-checkout must be the root of another worktree of the same repository.');
  }
  if (!inheritedLease()) {
    return queueJob('desktop portable release', [process.execPath, entry, ...profile, '--build-checkout', build,
      ...(output.length ? ['--out-dir', ...output] : [])], { cwd: source, exclusive: true });
  }
  // A nested shared lease cannot upgrade in place or wait on itself.
  await requireLease(true);
  const lab = root => readFileSync(join(root, 'crates/empire-render/src/lab.rs'), 'utf8').replaceAll('\r\n', '\n');
  if (!same(build, source) && lab(source) !== lab(build)) {
    throw new Error('The build checkout has a different lab.rs; its asset_root would not represent this delivery.');
  }
  const target = join(dirname(common), 'target');
  const child = spawnSync('python.exe', [...python, source, build, target, ...output], options);
  if (child.error) throw child.error;
  return child.status ?? 1;
}

try { process.exitCode = await main(); }
catch (error) { console.error('[desktop-package]', error.message); process.exitCode = 1; }
