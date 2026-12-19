import { realpathSync } from 'node:fs';
import { basename, dirname, join, resolve, sep } from 'node:path';
import { CAPACITY } from './queue.mjs';

export const THREAD_BUDGET = 16;
export const SIM_BUDGET = 8;
const defaults = { compile: 8, sim: SIM_BUDGET, gpu: 2, light: 2 };

// Resolve even a not-yet-created output through its nearest existing parent.
// Two different worktree paths may share a junction on Windows.
function outputKey(path) {
  let parent = resolve(path);
  const tail = [];
  for (;;) {
    try { return join(realpathSync.native(parent), ...tail).toLowerCase(); }
    catch (error) {
      if (error.code !== 'ENOENT' || dirname(parent) === parent) throw error;
      tail.unshift(basename(parent));
      parent = dirname(parent);
    }
  }
}

export function request({ resource, threads, exclusive, output = [] }) {
  if (resource === undefined) {
    if (threads !== undefined || output.length) throw Error('--threads and --output require --resource');
    return { slots: exclusive ? CAPACITY : 1 };
  }
  if (exclusive || !Object.hasOwn(defaults, resource)) {
    throw Error('Choose either --exclusive or --resource compile|sim|gpu|light');
  }
  const count = threads === undefined ? defaults[resource] : Number(threads);
  if (!Number.isSafeInteger(count) || count < 1 || count > 8 || (resource === 'compile' && count !== 8)) {
    throw Error('Use --threads 1..8 (compile requires 8)');
  }
  // Older clients see every typed job occupying *both* legacy slots. They
  // therefore cannot start an unclassified cargo command alongside it.
  return { slots: CAPACITY, resource, threads: count, outputs: output.map(outputKey) };
}

export function describe(job) {
  return {
    resource: job.resource ?? (job.slots === CAPACITY ? 'exclusive' : 'shared'),
    threads: job.threads ?? job.slots * (THREAD_BUDGET / CAPACITY),
  };
}

function contains(parent, path) {
  return path === parent || path.startsWith(parent.endsWith(sep) ? parent : parent + sep);
}

function overlaps(a, b) {
  return a.outputs?.some(left => b.outputs?.some(right => contains(left, right) || contains(right, left)));
}

function conflicts(ticket, active) {
  if (active.some(other => overlaps(ticket, other))) return true;
  if (ticket.resource === 'light') return false;
  const same = active.filter(job => job.resource === ticket.resource);
  if (ticket.resource === 'sim') {
    return same.reduce((n, job) => n + job.threads, ticket.threads) > SIM_BUDGET;
  }
  return same.length > 0;
}

export function admissible(ticket, running, ahead) {
  if (!ticket.resource) {
    return !ahead.length && running.reduce((n, job) => n + job.slots, ticket.slots) <= CAPACITY;
  }
  if (running.some(job => !job.resource) || conflicts(ticket, running)) return false;
  // FIFO per lane/output. Backfill unrelated work while a lane is busy,
  // never jump a legacy/exclusive barrier or starve a waiter short on CPU.
  const used = running.reduce((n, job) => n + job.threads, 0);
  for (const other of ahead) {
    if (!other.resource || overlaps(ticket, other)) return false;
    const blocked = conflicts(other, running);
    // Light jobs have no dedicated lane: a waiting dist writer should not
    // block an unrelated read-only check just because both are light.
    if (ticket.resource === other.resource && !(blocked && ticket.resource === 'light')) return false;
    if (!blocked && used + other.threads + ticket.threads > THREAD_BUDGET) return false;
  }
  return used + ticket.threads <= THREAD_BUDGET;
}
