import {
  AGE_ORDER, SIM_TPS, type AIDifficulty, type CivAIProfile, type CivilizationDef, type EntityDef, type PlayerView, type ProsperityTierDef, type ResourceBundle,
  type ResourceType, type SimCommand, type StatModifier, type TechDef, type Vec2i, type VisibleEntityView,
} from '@empire/contracts';
import type { CountdownPlan } from './countdown-crisis.js';
import type { AISpatialIndex } from './ai-spatial.js';
import type { CampaignPlan } from './adaptive-campaign.js';

export interface DifficultyRules {
  cadence: number;
  apm: number;
  burst: number;
  counterWeight: number;
  microDepth: number;
  attackSize: number;
  targetWorkers: number;
  campDistance: number;
}

export const DIFFICULTIES: Record<AIDifficulty, DifficultyRules> = {
  casual:      { cadence: 60,  apm: 30,  burst: 3, counterWeight: 0, microDepth: 0, attackSize: 7, targetWorkers: 18, campDistance: 9000 },
  standard:    { cadence: 30,  apm: 72,  burst: 7, counterWeight: 2, microDepth: 1, attackSize: 4, targetWorkers: 24, campDistance: 7000 },
  hard:        { cadence: 16,  apm: 120, burst: 9, counterWeight: 4, microDepth: 2, attackSize: 3, targetWorkers: 28, campDistance: 6000 },
  grandmaster: { cadence: 10,  apm: 200, burst: 12, counterWeight: 7, microDepth: 3, attackSize: 3, targetWorkers: 32, campDistance: 5500 },
};

export const resourceKeys = ['food', 'wood', 'gold', 'stone'] as const;

export function acceleratedOpening(view: PlayerView): boolean {
  if (view.tick >= 180 * SIM_TPS) return false;
  return view.startingResourcesMode === 'deathmatch' || view.startingResourcesMode === 'high' ||
    (view.startingAge !== undefined && AGE_ORDER.indexOf(view.startingAge) >= AGE_ORDER.indexOf('castle')) ||
    (view.age !== 'dark' && view.resources.food >= 3000 && view.resources.wood >= 3000);
}

export function entitiesById(entities: readonly VisibleEntityView[]): readonly VisibleEntityView[] {
  for (let i = 1; i < entities.length; i++) {
    if (entities[i - 1]!.id > entities[i]!.id) return [...entities].sort((a, b) => a.id - b.id);
  }
  return entities;
}

export interface ResourceInterests {
  readonly fish: readonly VisibleEntityView[];
  readonly animals: readonly VisibleEntityView[];
  readonly sacred: readonly VisibleEntityView[];
}

/** Specialized planners share the subsets prepared when reconciling sightings. */
export function resourceInterests(frame: AIFrame, kind: keyof ResourceInterests): readonly VisibleEntityView[] {
  return frame.resourceInterests?.[kind] ?? frame.view.visibleResources;
}

export function uniqueBuildingIds(civ: CivilizationDef): string[] {
  return [...(civ.uniqueBuildingId ? [civ.uniqueBuildingId] : []), ...(civ.extraUniqueBuildingIds ?? [])];
}

export function isNavalBuilding(def: EntityDef): boolean {
  return def.kind === 'building' && (def.tags.includes('naval') || def.tags.includes('dock') ||
    def.footprint.placementRule === 'coastal' || def.footprint.placementRule === 'shore_land');
}

/** Reassess an ongoing engagement more often than a march to a distant sighting. */
export function combatInterval(rules: DifficultyRules): number {
  return Math.min(90, 40 + (3 - rules.microDepth) * 16);
}

export function advanceInterval(rules: DifficultyRules): number {
  return Math.min(180, 140 + (3 - rules.microDepth) * 20);
}

/** Each seat owns one rolling-minute command history; sleeping decisions accumulate no debt. */
export class OrderBudget {
  readonly commands: SimCommand[] = [];
  readonly funds: ResourceBundle;
  private readonly busy = new Set<number>();
  private readonly limit: number;
  private readonly emergencyReserve: number;
  private mobilizing = false;
  private tactical = false;
  private reserved = 0;

  constructor(private view: PlayerView, private rules: DifficultyRules, private history: number[],
    private tacticalHistory: number[] = []) {
    this.funds = { ...view.resources };
    while (history.length && history[0]! <= view.tick - SIM_TPS * 60) history.shift();
    while (tacticalHistory.length && tacticalHistory[0]! <= view.tick - SIM_TPS * 60) tacticalHistory.shift();
    // A clock or enemy contact gives advance notice to keep a few orders for a recall.
    const enemyContact = rules.microDepth === 2 && view.visibleEnemies.some(e => e.ownerId >= 0);
    this.emergencyReserve = view.victoryCountdown || enemyContact ? Math.min(4, rules.apm) : 0;
    this.limit = Math.min(Math.max(rules.burst, this.emergencyReserve), rules.apm - history.length);
  }

  spendEmergencyReserve(active: boolean): void { this.mobilizing = active; }

  /** Keep room for production, shelter and work orders during an engagement. */
  useTacticalLane(reserve: number): void { this.tactical = true; this.reserved = reserve; }
  useEconomicLane(): void { this.tactical = false; this.reserved = 0; }

  available(id: number): boolean { return !this.busy.has(id); }
  hold(ids: readonly number[]): void { for (const id of ids) this.busy.add(id); }
  canAfford(cost: ResourceBundle): boolean {
    return resourceKeys.every(key => this.funds[key] >= cost[key]);
  }

  canIssueOrder(): boolean {
    const burst = this.mobilizing ? this.limit : Math.min(this.rules.burst, this.limit);
    return this.commands.length < burst - this.reserved &&
      (this.mobilizing || this.history.length < this.rules.apm - this.emergencyReserve) &&
      (this.mobilizing || !this.tactical || !this.rules.microDepth ||
        this.tacticalHistory.length < Math.ceil(this.rules.apm * 2 / 3));
  }

  issue(cmd: SimCommand, cost?: ResourceBundle): boolean {
    if (cost && !this.canAfford(cost)) return false;
    const ids = cmd.type === 'advance_age' ? [cmd.buildingId, ...(cmd.builderIds ?? [])] :
      'entityIds' in cmd ? cmd.entityIds : 'builderIds' in cmd ? cmd.builderIds :
      'buildingIds' in cmd ? cmd.buildingIds : 'buildingId' in cmd ? [cmd.buildingId] : [];
    if (ids.some(id => !this.available(id))) return false;
    if (cmd.type === 'gather' && !cost) {
      const group = this.commands.find(order => order.type === 'gather' &&
        order.playerId === cmd.playerId && order.resourceEntityId === cmd.resourceEntityId);
      if (group?.type === 'gather') {
        group.entityIds.push(...ids);
        this.hold(ids);
        return true;
      }
    }
    if (!this.canIssueOrder()) return false;
    this.hold(ids);
    if (cost) for (const key of resourceKeys) this.funds[key] -= cost[key];
    this.commands.push(cmd);
    this.history.push(this.view.tick);
    if (this.tactical) this.tacticalHistory.push(this.view.tick);
    return true;
  }
}

export interface AIFrame {
  view: PlayerView;
  spatial?: AISpatialIndex;
  resourceInterests?: ResourceInterests;
  /** Survey point inside the scout's own sight, awaiting a legal coastal foundation. */
  scoutedShore?: Vec2i;
  crisis?: CountdownPlan;
  campaign?: CampaignPlan;
  profile?: CivAIProfile;
  civHooks?: CivilizationDef['hooks'];
  /** Own civilization's effective definitions and the neutral public unit catalogue. */
  defs: ReadonlyMap<string, EntityDef>;
  enemyDefs: ReadonlyMap<string, EntityDef>;
  buildings: readonly EntityDef[];
  disabled: ReadonlySet<string>;
  uniqueUnit?: string;
  uniqueUnits: ReadonlySet<string>;
  uniqueBuilding?: string;
  uniqueBuildings: ReadonlySet<string>;
  uniqueTechs: ReadonlySet<string>;
  techs: readonly TechDef[];
  /** The civilization's legal tree, including later ages, for discount forecasts. */
  researchTree?: readonly TechDef[];
  modifierTargets?: (modifier: StatModifier) => readonly string[];
  researched: ReadonlySet<string>;
  prosperityTiers?: readonly ProsperityTierDef[];
  knownStronghold?: VisibleEntityView;
  safeLeg: (from: Vec2i, to: Vec2i, breachTargetId?: number) => boolean;
  harvestJob?: (workerId: number) => ResourceType | undefined;
  harvestNode?: (workerId: number) => number | undefined;
  placeLandmark?: (def: EntityDef) => { landmarkTile: Vec2i; builderIds: number[] } | undefined;
  rules: DifficultyRules;
  own: readonly VisibleEntityView[];
  workers: VisibleEntityView[];
  army: VisibleEntityView[];
  home: VisibleEntityView | undefined;
  budget: OrderBudget;
}
