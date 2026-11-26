import type {
  AIDifficulty,
  AgeId,
  ArchStyleId,
  CombatStance,
  EntityActionState,
  EntityDef,
  EntityId,
  FormationType,
  MapDocument,
  PlayerId,
  ProductionQueueItemView,
  ResourceBundle,
  ResourceType,
  Vec2i,
  VillagerRole,
} from '@empire/contracts';

export interface SimEntity {
  id: EntityId;
  defId: string;
  ownerId: PlayerId;
  x: number;
  y: number;
  z: number;
  facingMilliDeg: number;
  hp: number;
  maxHp: number;
  action: EntityActionState;
  stance: CombatStance;
  formation: FormationType;

  // Movement & orders
  waypoints: Vec2i[];
  attackMoveTarget?: Vec2i;
  targetEntityId?: EntityId;
  commandQueue: Array<
    | { kind: 'move'; x: number; y: number }
    | { kind: 'gather'; targetId: EntityId }
    | { kind: 'build'; targetId: EntityId }
    | { kind: 'attack'; targetId: EntityId }
  >;

  // Gathering
  carryType?: ResourceType;
  carryAmount: number;
  gatherAccumMilli: number;
  gatherTargetId?: EntityId;
  dropOffTargetId?: EntityId;
  villagerRole?: VillagerRole;
  carryingRelicId?: EntityId;
  relicCount?: number;

  // Resource node
  resourceRemaining?: number;
  resourceFelled?: boolean;

  // Construction (for buildings)
  tileX?: number;
  tileY?: number;
  constructionWorkDone: number;
  constructionWorkTotal: number;
  isComplete: boolean;

  // Production & rally
  productionQueue: ProductionQueueItemView[];
  rallyPoint?: Vec2i;
  rallyTargetEntityId?: EntityId;

  // Garrison
  garrisonedIds: EntityId[];
  garrisonedInId?: EntityId;

  // Combat cooldown
  attackCooldownTicks: number;
}

export interface SimProjectile {
  id: number;
  ownerId: PlayerId;
  sourceEntityId: EntityId;
  targetEntityId?: EntityId;
  kind: 'arrow' | 'bolt' | 'boulder' | 'spear';
  x: number;
  y: number;
  z: number;
  startX: number;
  startY: number;
  startZ: number;
  targetX: number;
  targetY: number;
  targetZ: number;
  arcHeightMilli: number;
  elapsedTicks: number;
  totalTicks: number;
  splashRadiusMilli: number;
  friendlyFire: boolean;
  damageByClass: Record<string, number>;
  sourceElevation: number;
}

export interface SimPlayerState {
  playerId: PlayerId;
  name: string;
  civId: string;
  archStyle: ArchStyleId;
  team: number;
  colorIndex: number;
  isAI: boolean;
  aiDifficulty?: AIDifficulty;
  age: AgeId;
  resources: ResourceBundle;
  population: number;
  populationCap: number;
  researchedTechIds: Set<string>;
  resolvedDefs: Map<string, EntityDef>;
  score: number;
  defeated: boolean;
}

export interface MatchPlayerConfig {
  playerId: PlayerId;
  name: string;
  civId: string;
  team: number;
  colorIndex: number;
  isAI: boolean;
  aiDifficulty?: AIDifficulty;
}

export interface SimInitConfig {
  seed: number;
  map: MapDocument;
  players: MatchPlayerConfig[];
  maxPopulationCap?: number;
}
