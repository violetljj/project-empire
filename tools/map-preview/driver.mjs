import { createHash, randomUUID } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, renameSync, statSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, isAbsolute, join, parse, relative, resolve, sep } from 'node:path';

const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const overrides = /^(EMPIRE_MAP_PREVIEW_REBUILD|RUSTFLAGS|RUSTC(_.*)?|RUSTUP_TOOLCHAIN|CARGO_(ENCODED_RUSTFLAGS|BUILD_.*|PROFILE_.*|TARGET_.*))$/;

function signature(root, sources, compiler) {
  const files = new Set(), dirs = new Set();
  for (const src of sources) {
    // Require rather than silently skipping a dependency that disappeared.
    if (!existsSync(src)) throw new Error(`Missing Cargo input ${src}`);
    files.add(src);
    for (let dir = dirname(src); !dirs.has(dir); dir = dirname(dir)) {
      dirs.add(dir);
      if (existsSync(join(dir, 'Cargo.toml'))) {
        files.add(join(dir, 'Cargo.toml'));
        files.add(join(dir, 'build.rs'));
      }
      if (dir === resolve(root)) break;
    }
  }
  for (let dir = resolve(root); ; dir = dirname(dir)) {
    files.add(join(dir, '.cargo/config.toml'));
    files.add(join(dir, '.cargo/config'));
    if (dir === dirname(dir)) break;
  }
  const cargoHome = resolve(root, process.env.CARGO_HOME ?? join(homedir(), '.cargo'));
  files.add(join(cargoHome, 'config.toml'));
  files.add(join(cargoHome, 'config'));
  for (const path of ['rust-toolchain', 'rust-toolchain.toml', 'tools/map-preview/Cargo.lock',
    'tools/build-cache/cargo.mjs', 'tools/build-cache/env.mjs', 'tools/build-cache/worktree.mjs',
    'tools/build-cache/worktree-rustc.rs']) files.add(join(root, path));
  const hash = createHash('sha256').update(compiler);
  for (const path of files) hash.update(path).update('\0').update(existsSync(path) ? digest(readFileSync(path)) : '-');
  return hash.digest('hex');
}

export function previewDriver(root, run) {
  const receipt = join(root, 'tools/map-preview/out/.driver/current.json');
  const forced = Object.keys(process.env).some(key => overrides.test(key));
  const compiler = forced ? '' : process.platform === 'win32'
    ? run(process.env.ComSpec ?? 'cmd.exe', ['/d', '/c', 'rustc', '-Vv'])
    : run('rustc', ['-Vv']);
  if (!forced && existsSync(receipt)) {
    try {
      const prior = JSON.parse(readFileSync(receipt, 'utf8'));
      if (prior.root === root && signature(root, prior.sources, compiler) === prior.signature) {
        const bytes = readFileSync(prior.executable);
        if (digest(bytes) === prior.binary) return { bytes, cached: true, buildMs: 0 };
      }
    } catch { /* On a cache miss Cargo verifies and rebuilds as usual. */ }
  }
  const beforeBuild = Date.now();
  const cargoStart = performance.now();
  const output = run(process.execPath, ['tools/build-cache/cargo.mjs', 'build', '--release',
    '--locked', '--manifest-path', 'tools/map-preview/Cargo.toml', '--message-format=json-render-diagnostics']);
  const buildMs = Math.round(performance.now() - cargoStart);
  const executable = output.trim().split(/\r?\n/).map(line => JSON.parse(line))
    .find(row => row.target?.name === 'empire-map-preview' && row.executable)?.executable;
  if (!executable) throw new Error('Cargo did not return the preview executable');
  const bytes = readFileSync(executable);
  if (!forced) {
    try {
      // The Cargo depfile enumerates this binary's transitive local source inputs.
      const dep = readFileSync(join(dirname(executable), parse(executable).name + '.d'), 'utf8').trim();
      const inputs = dep.slice(dep.indexOf(': ') + 2).match(/(?:\\ |[^ ])+/g) ?? [];
      const sources = inputs.map(path => resolve(path.replaceAll('\\ ', ' ')));
      const limit = Math.min(beforeBuild, statSync(executable).mtimeMs);
      if (sources.includes(join(root, 'tools/map-preview/src/main.rs')) && sources.every(path => {
        const rel = relative(root, path);
        return !rel.startsWith('..' + sep) && !isAbsolute(rel) && statSync(path).mtimeMs <= limit;
      })) {
        mkdirSync(dirname(receipt), { recursive: true });
        const pending = receipt + '.' + randomUUID();
        writeFileSync(pending, JSON.stringify({ root, executable, sources,
          binary: digest(bytes), signature: signature(root, sources, compiler) }));
        renameSync(pending, receipt);
      }
    } catch { /* The build succeeded even when an optional cache could not be recorded. */ }
  }
  return { bytes, cached: false, buildMs };
}
