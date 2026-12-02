import { z } from 'zod';
import type { SimCommand } from './commands.js';
import type { RegionView, RegimentView } from './snapshot.js';
import type {
  AgeId,
  CampaignDirective,
  DiplomaticStance,
  EntityActionState,
  EntityId,
  PlayerId,
  ResourceBundle,
  ResourceType,
  SeasonId,
  StartingResourcesMode,
  TurretUpgradeId,
  VictoryCountdown,
} from './primitives.js';

export const AIDifficultySchema = z.enum(['casual', 'standard', 'hard', 'grandmaster']);
export type AIDifficulty = z.infer<typeof AIDifficultySchema>;

export interface VisibleEntityView {
  id: EntityId;
  regimentId?: number;
  defId: string;
  ownerId: PlayerId;
  x: number;
  y: number;
  hp: number;
  maxHp: number;
  action: EntityActionState;
  resourceRemaining?: number;
  constructionProgress?: number;
  sacredOwnerId?: PlayerId;
  sacredCaptureProgress?: number;
  waystationOwnerId?: PlayerId;
  waystationCaptureProgress?: number;
  tradeCargoResource?: ResourceType;
  turretUpgrade?: TurretUpgradeId;
  pendingTurretUpgrade?: TurretUpgradeId;
  stealthed?: boolean;
  /** Current orders and weapon state of units owned by the viewing seat. */
  workTargetId?: EntityId;
  carryType?: ResourceType;
  carryAmount?: number;
  attackCooldownTicks?: number;
}

export interface AlliedFlareView {
  tick: number;
  playerId: PlayerId;
  intent: 'ping' | 'attack' | 'defend' | 'resources';
  x: number;
  y: number;
  note?: string;
}

/** Public scoreboard & diplomatic state visible to every player without leaking hidden economy or fogged armies. */
export interface RivalDiplomacyView {
  playerId: PlayerId;
  civId: string;
  team: number;
  age: AgeId;
  score: number;
  defeated: boolean;
  ourStance: DiplomaticStance;
  theirStance: DiplomaticStance;
  /** Public 国力 total (the scoreboard figure); endgame terms compare this, not raw score. */
  power?: number;
  /** Public war weariness 0–100. */
  warWeariness?: number;
  /** Their overlord, if they are a sworn vassal. */
  overlordId?: PlayerId;
}

/**
 * Fog-of-war-respecting read-only view exposed to IAIController.
 * Guarantees AI cannot cheat by inspecting unexplored enemy state.
 */
export interface PlayerView {
  tick: number;
  playerId: PlayerId;
  playerTeam?: number;
  civId: string;
  age: AgeId;
  resources: ResourceBundle;
  population: number;
  populationCap: number;
  mapWidth: number;
  mapHeight: number;
  ownEntities: readonly VisibleEntityView[];
  visibleEnemies: readonly VisibleEntityView[];
  regiments?: readonly RegimentView[];
  regions?: readonly RegionView[];
  visibleResources: readonly VisibleEntityView[];
  visibleObjectives?: readonly VisibleEntityView[];
  victoryCountdown?: VictoryCountdown;
  exploredRatio: number;
  prestige?: number;
  activeEdictId?: string;
  edictCooldownTicks?: number;
  economicPolicyId?: string;
  policyCooldownTicks?: number;
  doctrineId?: string;
  prosperityScore?: number;
  prosperityTier?: number;
  researchedTechIds?: readonly string[];
  chosenAgeBranches?: Partial<Record<AgeId, string>>;
  season?: SeasonId;
  waterFrozen?: boolean;
  treatyRemainingTicks?: number;
  startingAge?: AgeId;
  startingResourcesMode?: StartingResourcesMode;
  alliedPlayerIds?: readonly PlayerId[];
  alliedFlares?: readonly AlliedFlareView[];
  diplomacyLocked?: boolean;
  otherPlayers?: readonly RivalDiplomacyView[];
  campaignDirective?: CampaignDirective;
}

export interface IAIController {
  readonly id: string;
  readonly difficulty: AIDifficulty;
  /** Optional cadence hint so SimEngine skips building PlayerView on non-decision ticks. */
  shouldDecide?(tick: number): boolean;
  decide(view: PlayerView): SimCommand[];
}
