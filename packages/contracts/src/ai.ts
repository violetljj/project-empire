import { z } from 'zod';
import type { SimCommand } from './commands.js';
import type { AgeId, EntityActionState, EntityId, PlayerId, ResourceBundle } from './primitives.js';

export const AIDifficultySchema = z.enum(['casual', 'standard', 'hard', 'grandmaster']);
export type AIDifficulty = z.infer<typeof AIDifficultySchema>;

export interface VisibleEntityView {
  id: EntityId;
  defId: string;
  ownerId: PlayerId;
  x: number;
  y: number;
  hp: number;
  maxHp: number;
  action: EntityActionState;
  resourceRemaining?: number;
  constructionProgress?: number;
}

/**
 * Fog-of-war-respecting read-only view exposed to IAIController.
 * Guarantees AI cannot cheat by inspecting unexplored enemy state.
 */
export interface PlayerView {
  tick: number;
  playerId: PlayerId;
  civId: string;
  age: AgeId;
  resources: ResourceBundle;
  population: number;
  populationCap: number;
  mapWidth: number;
  mapHeight: number;
  ownEntities: readonly VisibleEntityView[];
  visibleEnemies: readonly VisibleEntityView[];
  visibleResources: readonly VisibleEntityView[];
  exploredRatio: number;
  prestige?: number;
  activeEdictId?: string;
  edictCooldownTicks?: number;
}

export interface IAIController {
  readonly id: string;
  readonly difficulty: AIDifficulty;
  decide(view: PlayerView): SimCommand[];
}
