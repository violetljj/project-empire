import { REPLAY_SIMULATION_VERSION } from '@empire/contracts';
import { currentSimulation } from './replay-setup.js';

export type ReplaySimulation = typeof currentSimulation;
export const originalBlackwoodVersion = 'm24-7ff0871';
const historical = new Map<string, () => Promise<ReplaySimulation>>([
  ['m19', () => import('./legacy/m19.mjs')],
  ['m20', () => import('./legacy/m20.mjs')],
  ['m21', () => import('./legacy/m21.mjs')],
  ['m22', () => import('./legacy/m22.mjs')],
  ['m23', () => import('./legacy/m23.mjs')],
  [originalBlackwoodVersion, () => import('./legacy/m24-7ff0871.mjs')],
]);

export function candidateVersions(version?: string, hasChecksums = true): string[] {
  // M21, M22 and M23 all shipped with 'm21' stamped on their recordings.
  if (version === 'm21') return ['m23', 'm22', 'm21'];
  if (version) return [version];
  return hasChecksums ? ['m20', 'm19', REPLAY_SIMULATION_VERSION] : ['m20'];
}

export async function loadSimulation(version: string): Promise<ReplaySimulation> {
  if (version === REPLAY_SIMULATION_VERSION) return currentSimulation;
  const load = historical.get(version);
  if (!load) throw new Error(`当前游戏未包含模拟版本 ${version}。`);
  return load();
}
