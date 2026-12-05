import { createHash } from 'node:crypto';
import { mkdir, readFile, readdir } from 'node:fs/promises';
import { basename, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { inheritedLease, JobQueue } from '../job-lock/queue.mjs';

const familyId = /^[a-zA-Z0-9_][a-zA-Z0-9_-]*\/[0-9a-f]{16}$/;
const nonstandard = /^--(?:release|profile|target|tests?|all-targets|benches?|examples?|bench|doc|features|all-features|no-default-features)(?:=|$)|^-r$|^-F/;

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

function checkGraph(tree, target, trace) {
  const families = new Set();
  const profile = join(target, 'debug');
  let local = false, desktop = false;
  for (const line of trace) {
    const event = JSON.parse(line);
    let files;
    if (event.reason === 'compiler-artifact') {
      if (event.profile.test) return;
      files = event.filenames;
      const member = /^crates\/[^/]+\/Cargo\.toml$/i.test(relative(tree, event.manifest_path).replaceAll('\\', '/'));
      if (member && !event.executable && files.some(file => file.endsWith('.rmeta'))) {
        local = true;
        if (event.target.name === 'empire-client' && event.target.kind.includes('bin')) desktop = true;
      }
    } else if (event.reason === 'build-script-executed') {
      files = [event.out_dir];
    } else continue;
    for (const file of files) {
      const [layout, pkg, id] = relative(profile, file).replaceAll('\\', '/').split('/');
      const unit = `${pkg}/${id}`;
      if (layout !== 'build' || !familyId.test(unit)) return;
      families.add(unit);
    }
  }
  if (local) return { slot: desktop ? 'desktop' : 'focused', families: [...families].sort() };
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
    if (typeof receipt?.tree !== 'string' || resolve(receipt.tree).toLowerCase() !== resolve(tree).toLowerCase()
        || ![receipt.desktop, receipt.focused].every(a => Array.isArray(a) && a.every(id => familyId.test(id)))) {
      throw new Error('invalid native check tree or Cargo families');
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

// The existing job ticket outlives Cargo. Mark only successful-check writers in flight,
// so an automatic sweep cannot race the gap between Cargo releasing its fingerprint lock
// and the wrapper publishing the receipt. Owner death already retires its job ticket.
export async function beginCheckTrace(action, args, target, tree) {
  if (!['check', 'c'].includes(action) || args.some(arg => nonstandard.test(arg))) return;
  const queue = await sharedQueue(target);
  const id = inheritedLease()?.id;
  if (id) await queue.update(jobs => {
    const job = jobs.find(entry => entry.id === id);
    if (job) job.checksPending = (job.checksPending ?? 0) + 1;
  });
  return async (trace, succeeded, atomicFile) => {
    try {
      const graph = succeeded ? checkGraph(tree, target, trace) : null;
      if (graph) {
        const inputs = await inputHash(tree);
        await queue.update(async () => {
          const current = await readReceipt(target, tree);
          const receipt = current?.inputs === inputs ? current : { tree, inputs, desktop: [], focused: [] };
          const units = graph.slot === 'focused' ? mergeFocused(receipt.focused, graph.families) : graph.families;
          if (receipt[graph.slot].join('\n') === units.join('\n')) return;
          receipt[graph.slot] = units;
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

export async function retainedCheckFamilies(primary) {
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
    if (receipt.inputs === inputs) for (const id of [...receipt.desktop, ...receipt.focused]) protectedUnits.add(id);
  }
  return { families: [...protectedUnits] };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  console.log(JSON.stringify(await retainedCheckFamilies(resolve(process.argv[2]))));
}
