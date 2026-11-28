import type { EntityRenderState, PlayerHudState } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { afterAll, beforeAll, expect, it, vi } from 'vitest';
import type { ClientBattleSnapshot } from '../src/worker/sim.worker.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
vi.mock('../src/app/game-state.js', () => ({
  game: { localPlayerId: 0, currentMap: null }, registry, assets: { getIconUrl: () => '' },
}));
vi.mock('../src/app/command-panel.js', () => ({ invalidateCommands: vi.fn() }));
vi.mock('../src/app/hud-controller.js', () => ({ updateHud: vi.fn() }));

const nodes = new Map<string, { dataset: Record<string, string>; addEventListener: () => void;
  removeAttribute: () => void; innerHTML: string }>();
let panel: typeof import('../src/app/selection-panel.js');
beforeAll(async () => {
  vi.stubGlobal('document', { getElementById: (id: string) => {
    if (!nodes.has(id)) nodes.set(id, { dataset: {}, addEventListener() {}, removeAttribute() {}, innerHTML: '' });
    return nodes.get(id);
  } });
  panel = await import('../src/app/selection-panel.js');
});
afterAll(() => vi.unstubAllGlobals());

const player: PlayerHudState = {
  playerId: 0, team: 1, name: '', colorIndex: 0, civId: 'solaris_dominion', archStyle: 'meso_sun',
  age: 'feudal', resources: { wood: 20, food: 0, stone: 0, gold: 0 }, population: 1, populationCap: 5,
  researchedTechIds: [], idleVillagerIds: [], score: 0, defeated: false,
};
function inspect(owner: PlayerHudState, amount: number): string {
  const worker: EntityRenderState = {
    id: 7, ownerId: owner.playerId, defId: 'villager', kind: 'unit', age: owner.age, archStyle: owner.archStyle,
    action: 'gathering', x: 0, y: 0, z: 0, facingMilliDeg: 0, hp: 30, maxHp: 30,
    carryAmount: amount, carryType: 'wood',
  };
  const snapshot: ClientBattleSnapshot = { players: [owner], viewerPlayerId: owner.playerId, entities: [worker],
    tick: 1, stateHash: 0, mapWidth: 1, mapHeight: 1, fogGrid: new Uint8Array(1), projectiles: [], events: [] };
  panel.renderSelectionDetails([worker], owner, snapshot, (node, html) => { node.innerHTML = html; });
  return nodes.get('sel-inspector')!.innerHTML;
}

it('reuses one definition across snapshots and shows current, full and upgraded carrying capacity', () => {
  const resolve = vi.spyOn(registry, 'resolveEntityDef');
  try {
    expect(inspect(player, 0)).toContain('0 / 10');
    expect(inspect({ ...player, researchedTechIds: [] }, 8)).toContain('8 / 10 木材');
    expect(inspect(player, 10)).toContain('<strong>满载</strong>');
    expect(resolve).toHaveBeenCalledTimes(1);

    const upgraded = { ...player, researchedTechIds: ['wheelbarrow'] };
    expect(inspect(upgraded, 10)).toContain('10 / 15 木材');
    expect(inspect(upgraded, 10)).not.toContain('<strong>满载</strong>');
    // Loading a different replay position may swap technologies without changing their count.
    expect(inspect({ ...upgraded, researchedTechIds: ['loom'] }, 10)).toContain('10 / 10 木材');
    expect(resolve).toHaveBeenCalledTimes(3);
  } finally {
    resolve.mockRestore();
  }
});
