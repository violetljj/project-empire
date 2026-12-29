import { createHash } from 'node:crypto';
import { mkdir, readFile, readdir, stat } from 'node:fs/promises';
import { basename, dirname, isAbsolute, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { inheritedLease, JobQueue } from '../job-lock/queue.mjs';

const familyId = /^[a-zA-Z0-9_][a-zA-Z0-9_-]*\/[0-9a-f]{16}$/;
const nonstandard = /^--(?:release|profile|target|test|all-targets|benches?|examples?|bench|doc|features|all-features|no-default-features)(?:=|$)|^-r$|^-F/;
const otherProfile = /^--(?:release|profile|target)(?:=|$)|^-r$/;
const targetSelection = /^--(?:lib|bins?|tests?|all-targets|bench(?:es)?|examples?|doc|features|all-features|no-default-features|exclude)(?:=|$)|^-F/;

async function readIfPresent(path) {
  try { return await readFile(path); }
  catch (error) { if (error.code !== 'ENOENT') throw error; }
}

// Input *contents* distinguish branches with different dependency graphs while allowing
// the same graph to survive a source-only commit or checkout-time timestamp adjustment.
async function inputHash(tree) {
  const crates = await readdir(join(tree, 'crates'), { withFileTypes: true });
  const paths = ['Cargo.toml', 'Cargo.lock', '.cargo/config', '.cargo/config.toml', 'rust-toolchain', 'rust-toolchain.toml',
    ...crates.filter(entry => entry.isDirectory()).map(entry => `crates/${entry.name}/Cargo.toml`)].sort();
  const contents = await Promise.all(paths.map(path => readIfPresent(join(tree, path))));
  const hash = createHash('sha256');
  for (const [i, bytes] of contents.entries()) {
    if (bytes) hash.update(paths[i]).update('\0').update(bytes).update('\0');
  }
  return hash.digest('hex');
}

// Cargo reports promoted binaries (notably debug/examples/foo-bar.exe), not
// their owning build/<package>/<hash>/out/foo_bar.exe. Names and timestamps
// alone cannot distinguish the two worktrees. Match their actual NTFS file IDs.
async function promotedFamily(profile, event, path, buckets) {
  const pkg = event.package_id?.split('#').pop().match(/^([^@]+)@/)?.[1] ?? basename(dirname(event.manifest_path));
  const bucket = join(profile, 'build', pkg);
  if (!buckets.has(pkg)) buckets.set(pkg, readdir(bucket));
  const file = await stat(path, { bigint: true });
  const name = basename(path);
  const variants = (await buckets.get(pkg)).filter(id => familyId.test(pkg + '/' + id));
  const matches = await Promise.all(variants.map(async id => {
    for (const leaf of new Set([name, name.replaceAll('-', '_')])) {
      try {
        const output = await stat(join(bucket, id, 'out', leaf), { bigint: true });
        if (file.ino !== 0n && file.dev === output.dev && file.ino === output.ino) return pkg + '/' + id;
      } catch (error) { if (error.code !== 'ENOENT') throw error; }
    }
  }));
  const family = matches.find(Boolean);
  if (!family) throw new Error('Could not resolve promoted Cargo unit for ' + path);
  return family;
}

function workloadSlot(action, args, tree, members) {
  const packages = args.flatMap((arg, i) => {
    if (arg === '-p' || arg === '--package') return [args[i + 1]];
    const match = /^(?:-p=?|--package=)(.+)$/.exec(arg);
    return match ? [match[1]] : [];
  });
  const manifest = args.find(arg => arg.startsWith('--manifest-path='))?.slice('--manifest-path='.length)
    ?? (args.includes('--manifest-path') ? args[args.indexOf('--manifest-path') + 1] : undefined);
  const cwd = manifest ? dirname(resolve(manifest)) : process.cwd();
  const implicit = relative(tree, cwd).replaceAll('\\', '/').match(/^crates\/([^/]+)(?:\/|$)/)?.[1];
  let root = members.has(implicit) ? implicit : '@default';
  if (args.includes('--workspace') || args.includes('--all')) root = '@workspace';
  // A combined package selection can unify different features than either package alone.
  if (packages.length) root = packages.length === 1 && members.has(packages[0]) ? packages[0] : '@selection';
  // The daily core tests and the optimized gate must not evict each other.
  // One bounded variant, not a cache slot for every possible --config string.
  const quick = action === 'test' && args.includes('profile.test.package.empire-sim.opt-level=0');
  return action + ':' + root + (args.some(arg => targetSelection.test(arg)) ? ':selected' : '') + (quick ? ':quick' : '');
}

async function checkGraph(action, args, tree, target, trace) {
  const testCheck = action === 'check' && args.includes('--tests');
  const families = new Set();
  const profile = join(target, 'debug');
  const members = new Set(), promotions = [], buckets = new Map();
  let desktop = false;
  for (const line of trace) {
    const event = JSON.parse(line);
    let files;
    if (event.reason === 'compiler-artifact') {
      if (action === 'check' && event.profile.test && !testCheck) return;
      files = event.filenames;
      const member = /^crates\/([^/]+)\/Cargo\.toml$/i.exec(relative(tree, event.manifest_path).replaceAll('\\', '/'));
      if (member && (action !== 'check' || (!event.executable && files.some(file => file.endsWith('.rmeta'))))) {
        members.add(member[1]);
        if (event.target.name === 'empire-client' && event.target.kind.includes('bin')) desktop = true;
      }
    } else if (event.reason === 'build-script-executed') {
      files = [event.out_dir];
    } else continue;
    let direct = false;
    for (const file of files) {
      const location = relative(profile, file).replaceAll('\\', '/');
      const [layout, pkg, id] = location.split('/');
      if (layout === 'build' && familyId.test(pkg + '/' + id)) {
        families.add(pkg + '/' + id);
        direct = true;
      } else if (action === 'check' || event.reason !== 'compiler-artifact' || isAbsolute(location)
                 || !/^(?:examples\/)?[^/]+$/.test(location) || location.startsWith('..')) {
        return;
      }
    }
    if (files.length && !direct) promotions.push([event, event.executable ?? files[0]]);
  }
  if (!members.size) return;
  const promoted = await Promise.all(promotions.map(([event, path]) => promotedFamily(profile, event, path, buckets)));
  for (const id of promoted) families.add(id);
  // --tests may contain *only* test metadata. Keep it beside, not instead
  // of, normal check metadata and executable tests for this package.
  const slot = action === 'check' && !testCheck
    ? (desktop ? 'desktop' : 'focused') : workloadSlot(action, args, tree, members);
  return { slot, families: [...families].sort() };
}

function receiptFile(target, tree) {
  return join(target, '.desktop-cache', `check-${basename(tree)}.json`);
}

function mergeFocused(previous, current) {
  // A focused check replaces the families of packages it saw. Other packages keep
  // their last successful check, including multiple versions seen together.
  const packageName = id => id.slice(0, id.indexOf('/'));
  const updated = new Set(current.map(packageName));
  return [...previous.filter(id => !updated.has(packageName(id))), ...current].sort();
}

async function readReceipt(target, tree) {
  const path = receiptFile(target, tree);
  const contents = await readIfPresent(path);
  if (!contents) return;
  try {
    const receipt = JSON.parse(contents);
    receipt.workloads ??= {};
    if (typeof receipt.tree !== 'string' || resolve(receipt.tree).toLowerCase() !== resolve(tree).toLowerCase()
        || typeof receipt.workloads !== 'object' || Array.isArray(receipt.workloads)
        || ![receipt.desktop, receipt.focused, ...Object.values(receipt.workloads)]
          .every(a => Array.isArray(a) && a.every(id => typeof id === 'string' && familyId.test(id)))) {
      throw new Error('invalid native check tree or Cargo families');
    }
    // Old receipts know when the file last changed, not which graph was used.
    // Import that bound once: a fresh test must not rejuvenate unrelated slots.
    const touched = receipt.workloadUsedAt;
    receipt.workloadUsedAt = Object.create(null);
    let modified;
    for (const slot of Object.keys(receipt.workloads)) {
      const stamp = touched?.[slot];
      if (Number.isSafeInteger(stamp) && stamp > 0) receipt.workloadUsedAt[slot] = stamp;
      else {
        modified ??= Math.trunc((await stat(path)).mtimeMs);
        receipt.workloadUsedAt[slot] = modified;
      }
    }
    return receipt;
  } catch (error) {
    // A check receipt is additional evidence. The original desktop trace and the
    // normal disk thresholds still apply, and the next successful check repairs it.
    console.error(`[desktop-cache] ignoring unreadable check receipt ${path}: ${error.message}`);
  }
}

async function sharedQueue(target) {
  return JobQueue.open(inheritedLease()?.directory ?? join(target, '..', '.git', 'empire-job-lock'));
}

// The existing job ticket outlives Cargo. Mark graph writers in flight,
// so an automatic sweep cannot race the gap between Cargo releasing its fingerprint lock
// and the wrapper publishing the receipt. Owner death already retires its job ticket.
export async function beginCheckTrace(action, args, target, tree) {
  const kind = action === 'c' ? 'check' : action === 't' ? 'test' : action;
  const excluded = kind === 'check' ? nonstandard : otherProfile;
  if (!['check', 'test', 'clippy'].includes(kind) || args.some(arg => excluded.test(arg))) return;
  const queue = await sharedQueue(target);
  const id = inheritedLease()?.id;
  if (id) await queue.update(jobs => {
    const job = jobs.find(entry => entry.id === id);
    if (job) job.checksPending = (job.checksPending ?? 0) + 1;
  });
  return async (trace, succeeded, atomicFile) => {
    try {
      const graph = succeeded ? await checkGraph(kind, args, tree, target, trace) : null;
      if (graph) {
        const inputs = await inputHash(tree);
        await queue.update(async () => {
          const current = await readReceipt(target, tree);
          const receipt = current?.inputs === inputs ? current
            : { tree, inputs, desktop: [], focused: [], workloads: {}, workloadUsedAt: {} };
          // Test/Clippy graphs belong to the requesting root, not each dependency:
          // testing host and testing sim can need different variants of the same sim library.
          const store = ['desktop', 'focused'].includes(graph.slot) ? receipt : receipt.workloads;
          const units = graph.slot === 'focused' ? mergeFocused(receipt.focused, graph.families) : graph.families;
          const same = store[graph.slot]?.join('\n') === units.join('\n');
          if (store === receipt.workloads) {
            // A successful all-fresh invocation is a cache hit, not an idle
            // graph. Coalesce immediate repeats only while it is still newest.
            const now = Date.now(), used = receipt.workloadUsedAt[graph.slot];
            if (same && now >= used && now - used < 60_000 &&
                Object.keys(store).at(-1) === graph.slot) return;
            receipt.workloadUsedAt[graph.slot] = now;
            delete store[graph.slot]; // stable recency tie-break for same-ms updates
          } else if (same) return;
          store[graph.slot] = units;
          await mkdir(join(target, '.desktop-cache'), { recursive: true });
          await atomicFile(receiptFile(target, tree), JSON.stringify(receipt) + '\n');
        });
      }
    } finally {
      if (id) await queue.update(jobs => {
        const job = jobs.find(entry => entry.id === id);
        if (job?.checksPending > 1) job.checksPending--;
        else if (job) delete job.checksPending;
      });
    }
  };
}

function recentWorkloads(receipt, { slots, hours, now = Date.now() }) {
  if (!slots) return Object.values(receipt.workloads);
  // Keep whole graphs (including every transitive dependency) per action
  // and checkout. A Clippy run cannot force the last test suite cold.
  const actions = new Map(), used = receipt.workloadUsedAt;
  const eligible = Object.keys(receipt.workloads).reverse().sort((a, b) => used[b] - used[a]);
  const keep = [];
  for (const slot of eligible) {
    const action = slot.split(':', 1)[0];
    const group = actions.get(action) ?? { count: 0, units: new Set() };
    if (group.count >= slots || now - used[slot] > hours * 3_600_000) continue;
    // A selected package and --workspace often share the same units.
    // Don't spend two slots on files already protected by a newer graph.
    const graph = receipt.workloads[slot];
    if (graph.every(id => group.units.has(id))) continue;
    for (const id of graph) group.units.add(id);
    group.count++;
    actions.set(action, group);
    keep.push(graph);
  }
  return keep;
}

export async function retainedCheckFamilies(primary, limits = {}) {
  const target = join(primary, 'target');
  const protectedUnits = new Set();
  // The caller already holds the native Cargo profile locks. A check that starts after
  // this snapshot therefore cannot create outputs until this sweep has finished.
  if (inheritedLease()) {
    const queue = await sharedQueue(target);
    if (await queue.update(jobs => jobs.some(job => job.checksPending > 0))) return { publishing: true };
  }
  for (const tree of [primary, `${primary}-art`]) {
    const receipt = await readReceipt(target, tree);
    if (!receipt) continue;
    let inputs;
    try { inputs = await inputHash(tree); }
    catch (error) { if (error.code === 'ENOENT') continue; throw error; }
    if (receipt.inputs === inputs) {
      for (const graph of [receipt.desktop, receipt.focused, ...recentWorkloads(receipt, limits)]) {
        for (const id of graph) protectedUnits.add(id);
      }
    }
  }
  return { families: [...protectedUnits] };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [slots, hours] = process.argv.slice(3).map(Number);
  if (process.argv.length > 3 && ![slots, hours].every(n => Number.isSafeInteger(n) && n > 0)) {
    throw new Error('Expected a positive graph count and lifetime in hours');
  }
  console.log(JSON.stringify(await retainedCheckFamilies(resolve(process.argv[2]), { slots, hours })));
}
