import type { AIDifficulty, IAIController, PlayerView, SimCommand } from '@empire/contracts';
import { distMilli } from '@empire/math';

/**
 * Fog-of-war-honest baseline AI controller for M0 & sim-arena smoke tests.
 * Codex TASK-003 builds the full 4-tier strategic/economy/city/micro AI atop this exact interface.
 */
export class StarterAIController implements IAIController {
  readonly id = 'starter_ai';
  readonly difficulty: AIDifficulty;
  private readonly cadenceTicks: number;

  constructor(difficulty: AIDifficulty = 'standard') {
    this.difficulty = difficulty;
    this.cadenceTicks =
      difficulty === 'casual' ? 40 : difficulty === 'standard' ? 20 : difficulty === 'hard' ? 12 : 8;
  }

  decide(view: PlayerView): SimCommand[] {
    if (view.tick % this.cadenceTicks !== 0) return [];
    const commands: SimCommand[] = [];

    const tc = view.ownEntities.find((e) => e.defId === 'town_center');
    const idleVillagers = view.ownEntities.filter(
      (e) => e.defId === 'villager' && e.action === 'idle',
    );

    // 1. Train villagers continuously up to pop cap
    if (tc && view.resources.food >= 50 && view.population < view.populationCap) {
      commands.push({
        type: 'train',
        playerId: view.playerId,
        buildingId: tc.id,
        unitDefId: 'villager',
        count: 1,
      });
    }

    // 2. Assign idle villagers to nearest visible resource (alternate food / wood / gold)
    if (idleVillagers.length > 0 && view.visibleResources.length > 0) {
      const preferredOrder = ['berry_bush', 'pine_tree', 'gold_mine', 'stone_mine'];
      for (let i = 0; i < idleVillagers.length; i++) {
        const v = idleVillagers[i]!;
        const prefDef = preferredOrder[i % preferredOrder.length]!;
        let candidates = view.visibleResources.filter((r) => r.defId === prefDef);
        if (candidates.length === 0) candidates = [...view.visibleResources];

        let best = candidates[0]!;
        let bestDist = distMilli(v.x, v.y, best.x, best.y);
        for (const r of candidates) {
          const d = distMilli(v.x, v.y, r.x, r.y);
          if (d < bestDist || (d === bestDist && r.id < best.id)) {
            bestDist = d;
            best = r;
          }
        }
        commands.push({
          type: 'gather',
          playerId: view.playerId,
          entityIds: [v.id],
          resourceEntityId: best.id,
        });
      }
    }

    // 3. Move idle scout around to explore fog of war
    const idleScouts = view.ownEntities.filter(
      (e) => e.defId === 'scout_cavalry' && e.action === 'idle',
    );
    if (idleScouts.length > 0 && view.tick > 0) {
      const angleSlot = Math.floor(view.tick / 120) % 4;
      const targets: Array<[number, number]> = [
        [Math.floor(view.mapWidth * 0.5) * 1000, Math.floor(view.mapHeight * 0.5) * 1000],
        [Math.floor(view.mapWidth * 0.25) * 1000, Math.floor(view.mapHeight * 0.25) * 1000],
        [Math.floor(view.mapWidth * 0.75) * 1000, Math.floor(view.mapHeight * 0.75) * 1000],
        [Math.floor(view.mapWidth * 0.75) * 1000, Math.floor(view.mapHeight * 0.25) * 1000],
      ];
      const [tx, ty] = targets[angleSlot]!;
      commands.push({
        type: 'move',
        playerId: view.playerId,
        entityIds: idleScouts.map((s) => s.id),
        target: { x: tx, y: ty },
      });
    }

    return commands;
  }
}
