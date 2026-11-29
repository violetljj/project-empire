import type {
  AIDifficulty,
  AgeId,
  ArchStyleId,
  AutopilotMode,
  CampaignDirective,
  CombatStance,
  DiplomaticStance,
  EntityActionState,
  EntityDef,
  EntityId,
  FormationType,
  MapDocument,
  PlayerId,
  PlayerView,
  ProductionQueueItemView,
  ResourceBundle,
  ResourceType,
  RevealMode,
  SimEvent,
  StartingResourcesMode,
  StrategicIntent,
  TurretUpgradeId,
  Vec2i,
  VictoryMode,
  VisibleEntityView,
  VillagerRole,
} from '@empire/contracts';

/** Simulation projections for fields absent from the shared AI interface. */
export interface SimPlayerView extends PlayerView {
  seasonProgress?: number;
  /** Includes garrisoned troops and ships when measuring directive casualties. */
  campaignArmyCount?: number;
  militaryDelegated?: boolean;
  ownEntities: readonly SimVisibleEntityView[];
  visibleEnemies: readonly SimVisibleEntityView[];
}

/** Decision metadata travels back to the originating seat without exposing its world. */
const intentPublishers = new WeakMap<PlayerView, (intent: StrategicIntent) => void>();

export function bindStrategicIntent(view: PlayerView, publish: (intent: StrategicIntent) => void): void {
  intentPublishers.set(view, publish);
}

export function publishStrategicIntent(view: PlayerView, intent: StrategicIntent): void {
  const publish = intentPublishers.get(view);
  if (publish) {
    intentPublishers.delete(view);
    publish(intent);
  }
}

interface SimVisibleEntityView extends VisibleEntityView {
  turretUpgradeProgress?: number;
}

export type TacticalCallout = (tick: number, kind: Extract<SimEvent, { type: 'tactical_callout' }>['kind'],
  x: number, y: number) => void;

export type QueuedOrder =
  | { kind: 'move' | 'attack_move'; x: number; y: number; formation?: FormationType; slot?: Vec2i; facingMilliDeg?: number }
  | { kind: 'gather' | 'build' | 'attack' | 'repair'; targetId: EntityId };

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
  explicitAttackTargetId?: EntityId;
  guardTargetId?: EntityId;
  commandQueue: QueuedOrder[];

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
  wildlifeHome?: Vec2i;
  wildlifeEnraged?: boolean;
  wildlifeReturning?: boolean;

  // Construction (for buildings)
  tileX?: number;
  tileY?: number;
  constructionWorkDone: number;
  constructionWorkTotal: number;
  isComplete: boolean;
  landmarkAgeTarget?: AgeId;
  landmarkBranchId?: string;

  // Production & rally
  productionQueue: ProductionQueueItemView[];
  rallyPoint?: Vec2i;
  rallyTargetEntityId?: EntityId;

  // Garrison
  garrisonedIds: EntityId[];
  garrisonedInId?: EntityId;
  mountedOnWallId?: EntityId;
  transportLanding?: Vec2i;

  // Civic / Gates / Trade (M4)
  gateLocked?: boolean;
  gateOpen?: boolean;
  townBellActive?: boolean;
  savedJob?: { action: 'gathering' | 'building'; targetId: EntityId };
  tradeHomeMarketId?: EntityId;
  tradeRemoteMarketId?: EntityId;
  tradeLeg?: 'to_remote' | 'to_home';
  tradeGoldCarried?: number;
  tradeCargoResource?: ResourceType;
  waystationOwnerId?: PlayerId;
  waystationCapturingPlayerId?: PlayerId;
  waystationCaptureProgress?: number;

  // Combat cooldown & M5 tactics
  attackCooldownTicks: number;
  /** Omitted while packed. Only weapons that require deployment use these fields. */
  siegeDeployment?: 'unpacking' | 'deployed' | 'packing';
  siegeTransitionTick?: number;
  killCount?: number;
  veteranRank?: number;
  chargeDistMilli?: number;
  chargeReady?: boolean;
  bracing?: boolean;
  convertTargetId?: EntityId;
  convertProgressTicks?: number;
  convertCooldownTicks?: number;
  attackGroundTarget?: Vec2i;
  sacredOwnerId?: PlayerId;
  sacredCaptureProgress?: number;
  sacredCapturingPlayerId?: PlayerId;
  activeAbilityId?: string;
  activeAbilityTicks?: number;
  abilityCooldownTicks?: number;
  // M10B tactics (turrets, forest ambush stealth, anti-cavalry stakes)
  turretUpgrade?: TurretUpgradeId;
  pendingTurretUpgrade?: TurretUpgradeId;
  turretUpgradeTicks?: number;
  turretUpgradeTotalTicks?: number;
  turretCooldownTicks?: number;
  stealthed?: boolean;
  ambushReady?: boolean;
  lastTacticalAttackTick?: number;
  tacticalFormation?: FormationType;
  stakeSlowTicks?: number;
  stakeCooldownTicks?: number;
  frozenLocked?: boolean;
}

export interface SimProjectile {
  id: number;
  ownerId: PlayerId;
  sourceEntityId: EntityId;
  targetEntityId?: EntityId;
  kind: 'arrow' | 'bolt' | 'boulder' | 'spear' | 'cannonball' | 'fire_stream';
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
  ambush?: boolean;
  flankBonus?: boolean;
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
  diplomacy?: Map<PlayerId, DiplomaticStance>;
  autoReseedFarms?: boolean;
  autoShelterVillagers?: boolean;
  autopilotEnabled?: boolean;
  autopilotDifficulty?: AIDifficulty;
  autopilotMode?: AutopilotMode;
  autopilotStatus?: string;
  campaignDirective?: CampaignDirective;
  strategicIntent?: StrategicIntent;
  civKillCounter?: number;
  civKillProgress?: Map<string, number>;
  civAttackBuffTicks?: number;
  civAttackBuffPct?: number;
  civBuffLabel?: string;
  marketFeePercent?: number;
  prestige?: number;
  chosenAgeBranches?: Partial<Record<AgeId, string>>;
  activeEdictId?: string;
  activeEdictTicks?: number;
  edictCooldownTicks?: number;
  economicPolicyId?: string;
  policyCooldownTicks?: number;
  doctrineId?: string;
  prosperityScore?: number;
  prosperityTier?: number;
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
  victoryMode?: VictoryMode;
  diplomacyLocked?: boolean;
  /** Optional M13 match rules (defaults preserve exact legacy behavior). */
  startingAge?: AgeId;
  startingResourcesMode?: StartingResourcesMode;
  revealMode?: RevealMode;
  treatyMinutes?: number;
  seasonsEnabled?: boolean;
  /** Retain commandLog, periodic checksums and snapshot event queues for replays. Default true. */
  retainHistory?: boolean;
}
