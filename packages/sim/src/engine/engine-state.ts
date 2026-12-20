import type {
  AlliedFlareView,
  CivilizationDef,
  DebugFlags,
  DiplomaticOffer,
  EntityId,
  MapDocument,
  MarketPrices,
  PlayerId,
  ReplayDocument,
  SimEvent,
  TickCommandBundle,
  VictoryCountdown,
  VictoryMode,
} from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { StateHasher } from '@empire/math';
import { MarchPlanner } from '../nav/march.js';
import type { NavGrid } from '../nav/nav-grid.js';
import type { SimEntity, SimInitConfig, TacticalCallout } from '../types.js';
import { MovementPhase } from './movement-phase.js';
import type { MatchAnalyticsTracker } from './match-analytics.js';
import { treatyTicks } from './match-setup.js';
import { SeasonSystem } from '../systems/seasons.js';
import type { IncrementalSnapshot } from './incremental-snapshot.js';

export const BASE_MARKET_PRICES: Readonly<MarketPrices> = { food: 100, wood: 100, stone: 130 };

/** Per-match state shared by engine modules, owned by a single SimEngine. */
export class EngineState {
  readonly march: MarchPlanner;
  readonly motion = new MovementPhase();
  readonly garrisonOrders = new Map<EntityId, { buildingId: EntityId; revision: number }>();
  readonly carriedFarmIds = new Map<EntityId, EntityId>();
  readonly uniqueUnits = new Set<string>();
  readonly uniqueBuildings = new Set<string>();
  readonly uniqueTechs = new Set<string>();

  nextEntityId = 1;
  nextTermsOfferId = 1;
  readonly termsOffers = new Map<number, DiplomaticOffer>();
  readonly humanTermsOfferIds = new Set<number>();
  readonly regicideKills = new Map<EntityId, PlayerId>();
  nextProjectileSeq = 1;
  readonly maxPopCap: number;
  readonly lastAttackAlertTick = new Map<string, number>();
  readonly recentFlares: { flare: AlliedFlareView; recipients: PlayerId[] }[] = [];
  readonly recentTributes: { tick: number; fromPlayerId: PlayerId; toPlayerId: PlayerId; netAmount: number }[] = [];
  readonly tacticalCallout?: TacticalCallout;
  readonly pendingEvents = Object.assign([] as SimEvent[], {
    reportAttack: (tick: number, target: SimEntity): void => {
      const area = `${target.ownerId}/${Math.floor(target.x / 12000)}/${Math.floor(target.y / 12000)}`;
      const last = this.lastAttackAlertTick.get(area);
      if (last !== undefined && tick - last < 100) return;
      this.lastAttackAlertTick.set(area, tick);
      this.pendingEvents.push({ type: 'under_attack', tick, playerId: target.ownerId,
        entityId: target.id, x: target.x, y: target.y });
    },
  });
  readonly commandLog: TickCommandBundle[] = [];
  readonly checksums: Array<{ tick: number; stateHash: number }> = [];
  readonly initSeed: number;
  readonly victoryMode: VictoryMode;
  readonly diplomacyLocked: boolean;
  readonly replayRules: Pick<ReplayDocument, 'ruleset' | 'victoryMode' | 'maxPopulationCap' | 'diplomacyLocked' |
    'startingAge' | 'startingResourcesMode' | 'revealMode' | 'treatyMinutes' | 'seasonsEnabled'>;
  readonly seasons?: SeasonSystem;
  treatyRemainingTicks: number;
  analytics?: MatchAnalyticsTracker;
  renderSnapshots?: IncrementalSnapshot;
  readonly marketPrices: MarketPrices = { ...BASE_MARKET_PRICES };
  victoryCountdown?: VictoryCountdown;
  gameOver?: Readonly<Extract<SimEvent, { type: 'game_over' }>>;
  allPlayersDefeated = false;
  flags: Readonly<DebugFlags> = Object.freeze({ instantBuild: false, revealMode: 'normal' });

  constructor(nav: NavGrid, registry: ContentRegistry, config: SimInitConfig) {
    this.initSeed = config.seed;
    if (config.retainHistory !== false) {
      const lastCallout = new Map<string, number>();
      this.tacticalCallout = (tick, kind, x, y) => {
        const area = `${kind}/${Math.floor(x / 8000)}/${Math.floor(y / 8000)}`;
        const last = lastCallout.get(area);
        if (last !== undefined && tick - last < 40) return;
        lastCallout.set(area, tick);
        this.pendingEvents.push({ type: 'tactical_callout', tick, kind, x, y });
      };
    }
    this.maxPopCap = config.maxPopulationCap ?? 200;
    this.victoryMode = config.victoryMode ?? 'standard';
    this.diplomacyLocked = config.diplomacyLocked ?? false;
    this.replayRules = {
      ...(config.ruleset ? { ruleset: config.ruleset } : {}),
      victoryMode: config.victoryMode, maxPopulationCap: config.maxPopulationCap,
      diplomacyLocked: config.diplomacyLocked, startingAge: config.startingAge,
      startingResourcesMode: config.startingResourcesMode, revealMode: config.revealMode,
      treatyMinutes: config.treatyMinutes, seasonsEnabled: config.seasonsEnabled,
    };
    this.treatyRemainingTicks = treatyTicks(config.treatyMinutes);
    if (config.seasonsEnabled) this.seasons = new SeasonSystem();
    if (config.revealMode && config.revealMode !== 'normal') this.flags = Object.freeze({ ...this.flags, revealMode: config.revealMode });
    this.march = new MarchPlanner(nav);
    for (const civ of registry.civilizations.values()) {
      this.uniqueUnits.add(civ.uniqueUnitId);
      for (const id of civ.extraUniqueUnitIds ?? []) this.uniqueUnits.add(id);
      if (civ.uniqueBuildingId) this.uniqueBuildings.add(civ.uniqueBuildingId);
      for (const id of civ.extraUniqueBuildingIds ?? []) this.uniqueBuildings.add(id);
      for (const tech of civ.uniqueTechIds) this.uniqueTechs.add(tech);
    }
  }

  allowsUnit(civ: CivilizationDef, id: string): boolean {
    return !civ.disabledEntityIds.includes(id) &&
      (!this.uniqueUnits.has(id) || civ.uniqueUnitId === id || civ.extraUniqueUnitIds?.includes(id) === true);
  }

  hashFarmCargo(worldHash: number): number {
    if (!this.carriedFarmIds.size) return worldHash;
    const h = new StateHasher();
    h.writeInt(worldHash);
    for (const [worker, farm] of [...this.carriedFarmIds].sort(([a], [b]) => a - b)) {
      h.writeInt(worker);
      h.writeInt(farm);
    }
    return h.digest();
  }
}

export function getElevationAtTile(map: MapDocument, tx: number, ty: number): number {
  const cx = Math.max(0, Math.min(map.width - 1, tx));
  const cy = Math.max(0, Math.min(map.height - 1, ty));
  return map.elevation[cy * map.width + cx] ?? 1;
}
