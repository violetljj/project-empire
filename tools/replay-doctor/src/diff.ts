import { isDeepStrictEqual } from 'node:util';
import type { SimEngine } from '../../../packages/sim/dist/index.js';

const display = (v: unknown) => v === undefined ? '<absent>' : JSON.stringify(v);
export const hex = (hash: number) => '0x' + hash.toString(16).padStart(8, '0');

export function stateDiff(left: SimEngine, right: SimEngine) {
  const lines: string[] = [];
  let differences = 0;
  function visit(path: string, a: unknown, b: unknown) {
    if (isDeepStrictEqual(a, b)) return;
    if (a && b && typeof a === 'object' && typeof b === 'object') {
      const av = a as Record<string, unknown>, bv = b as Record<string, unknown>;
      for (const key of new Set([...Object.keys(av), ...Object.keys(bv)])) {
        visit(Array.isArray(a) ? path + '[' + key + ']' : path + '.' + key, av[key], bv[key]);
      }
    } else {
      differences++;
      if (lines.length < 32) lines.push(path + ': ' + display(a) + ' -> ' + display(b));
    }
  }
  for (const id of new Set([...left.players.keys(), ...right.players.keys()])) {
    const a = left.players.get(id), b = right.players.get(id);
    const path = 'player[' + id + ']';
    if (!a || !b) { visit(path + '.civId', a?.civId, b?.civId); continue; }
    visit(path + '.resources', a.resources, b.resources);
    for (const key of ['age', 'population', 'populationCap', 'score', 'defeated'] as const) visit(path + '.' + key, a[key], b[key]);
    visit(path + '.researchedTechIds', [...a.researchedTechIds].sort(), [...b.researchedTechIds].sort());
  }
  for (const id of [...new Set([...left.entities.keys(), ...right.entities.keys()])].sort((a, b) => a - b)) {
    const a = left.entities.get(id), b = right.entities.get(id);
    const path = 'entity[' + id + ' ' + (a ?? b)!.defId + ']';
    if (a && b) visit(path, a, b);
    else visit(path + '.defId', a?.defId, b?.defId);
  }
  visit('debugFlags', left.debugFlags, right.debugFlags);
  visit('projectiles', left.projectiles, right.projectiles);
  if (differences > lines.length) lines.push('… ' + (differences - lines.length) + ' more fields');
  if (!differences) lines.push('No public field difference (the engine hash also covers internal counters and movement orders).');
  return lines;
}
