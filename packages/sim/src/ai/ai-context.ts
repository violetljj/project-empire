import {
  SIM_TPS, type AIDifficulty, type EntityDef, type PlayerView, type ResourceBundle,
  type SimCommand, type TechDef, type Vec2i, type VisibleEntityView,
} from '@empire/contracts';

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
  casual:      { cadence: 100, apm: 12,  burst: 1, counterWeight: 0, microDepth: 0, attackSize: 7, targetWorkers: 18, campDistance: 9000 },
  standard:    { cadence: 30,  apm: 48,  burst: 4, counterWeight: 2, microDepth: 1, attackSize: 4, targetWorkers: 24, campDistance: 7000 },
  hard:        { cadence: 16,  apm: 90,  burst: 5, counterWeight: 4, microDepth: 2, attackSize: 3, targetWorkers: 28, campDistance: 6000 },
  grandmaster: { cadence: 10,  apm: 150, burst: 7, counterWeight: 7, microDepth: 3, attackSize: 3, targetWorkers: 32, campDistance: 5500 },
};

export const resourceKeys = ['food', 'wood', 'gold', 'stone'] as const;

/** Each seat owns one rolling-minute command history; sleeping decisions accumulate no debt. */
export class OrderBudget {
  readonly commands: SimCommand[] = [];
  readonly funds: ResourceBundle;
  private readonly busy = new Set<number>();
  private readonly limit: number;

  constructor(private view: PlayerView, rules: DifficultyRules, private history: number[]) {
    this.funds = { ...view.resources };
    while (history.length && history[0]! <= view.tick - SIM_TPS * 60) history.shift();
    this.limit = Math.min(rules.burst, rules.apm - history.length);
  }

  available(id: number): boolean { return !this.busy.has(id); }
  hold(ids: readonly number[]): void { for (const id of ids) this.busy.add(id); }
  canAfford(cost: ResourceBundle): boolean {
    return resourceKeys.every(key => this.funds[key] >= cost[key]);
  }

  issue(cmd: SimCommand, cost?: ResourceBundle): boolean {
    if (this.commands.length >= this.limit || (cost && !this.canAfford(cost))) return false;
    const ids = 'entityIds' in cmd ? cmd.entityIds : 'builderIds' in cmd ? cmd.builderIds :
      'buildingIds' in cmd ? cmd.buildingIds : 'buildingId' in cmd ? [cmd.buildingId] : [];
    if (ids.some(id => !this.available(id))) return false;
    this.hold(ids);
    if (cost) for (const key of resourceKeys) this.funds[key] -= cost[key];
    this.commands.push(cmd);
    this.history.push(this.view.tick);
    return true;
  }
}

export interface AIFrame {
  view: PlayerView;
  /** Own civilization's effective definitions and the neutral public unit catalogue. */
  defs: ReadonlyMap<string, EntityDef>;
  enemyDefs: ReadonlyMap<string, EntityDef>;
  buildings: readonly EntityDef[];
  disabled: ReadonlySet<string>;
  uniqueUnit?: string;
  uniqueUnits: ReadonlySet<string>;
  uniqueBuilding?: string;
  uniqueTechs: ReadonlySet<string>;
  techs: readonly TechDef[];
  researched: ReadonlySet<string>;
  safeLeg: (from: Vec2i, to: Vec2i) => boolean;
  rules: DifficultyRules;
  own: VisibleEntityView[];
  workers: VisibleEntityView[];
  army: VisibleEntityView[];
  home: VisibleEntityView | undefined;
  budget: OrderBudget;
}
