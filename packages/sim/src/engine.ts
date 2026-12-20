import type {
  DebugFlags,
  EntityDef,
  EntityId,
  IAIController,
  MapDocument,
  MatchAnalytics,
  PlayerId,
  RenderSnapshot,
  ReplayDocument,
  SimCommand,
} from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { SeededRng, SpatialHashGrid, tileToMilliCenter } from '@empire/math';
import { StarterAIController } from './ai/starter-ai.js';
import { executeCommand } from './engine/command-dispatcher.js';
import { EngineState } from './engine/engine-state.js';
import { EntityStore } from './engine/entity-store.js';
import { rebuildResolvedDefs, recomputePopulations, spawnEntityAtTile } from './engine/entity-lifecycle.js';
import { TickPipeline } from './engine/tick-pipeline.js';
import { publicPowerRatings } from './engine/power-rating.js';
import { stepTerms } from './systems/terms.js';
import { drainRenderEvents, exportReplay, getPlayerView, getRenderSnapshot, renderStateHash } from './engine/snapshot-builder.js';
import { IncrementalSnapshot, type IncrementalRenderSnapshot } from './engine/incremental-snapshot.js';
import { isBridgeProp, NavGrid } from './nav/nav-grid.js';
import { emptyMatchAnalytics, MatchAnalyticsTracker } from './engine/match-analytics.js';
import { placeStartingBuildings, startingResources } from './engine/match-setup.js';
import { startCivHooks } from './systems/civ-hooks.js';
import { expireFlares, initializeDiplomacy } from './systems/diplomacy.js';
import { FogOfWarSystem, VersionedDiplomacy } from './systems/fog.js';
import { startRegicide } from './systems/victory.js';
import { initializeForestConcealment } from './systems/tactics-m10b.js';
import { withEntityFootprint, type SimEntity, type SimInitConfig, type SimPlayerState, type SimPlayerView, type SimProjectile } from './types.js';

function describeOrders(commands: readonly SimCommand[]): string {
  const types = new Set(commands.map(cmd => cmd.type));
  if (types.has('use_ability')) return '施展战技';
  if (types.has('enact_edict')) return '颁布敕令';
  if (types.has('attack_move') || types.has('attack_target') || types.has('attack_ground')) return '前线进攻';
  if (types.has('advance_age') || types.has('research')) return '攀升科技';
  if (types.has('market_trade') || types.has('trade')) return '商贸调剂';
  if (types.has('repair')) return '抢修城防';
  if (types.has('build')) return '营建扩城';
  if (types.has('train')) return '扩军备战';
  if (types.has('gather')) return '统筹采掘';
  if (types.has('garrison') || types.has('ungarrison')) return '进驻避险';
  if (types.has('move')) return '行军侦察';
  return '调度部队';
}

/** Restrict only commands proposed by the human seat's deputy. Mixed selections
 * keep the owned units in its remit, so the other half stays under manual control. */
function deputyOrder(engine: SimEngine, player: SimPlayerState, cmd: SimCommand): SimCommand | undefined {
  if (cmd.playerId !== player.playerId || cmd.type.startsWith('debug_') || cmd.type === 'set_player_autopilot') return;
  const mode = player.autopilotMode ?? 'full';
  if (player.isAI || !player.autopilotEnabled || mode === 'full') return cmd;
  const economy = mode === 'economy';
  const ecoUnit = (def: EntityDef) => !!def.gatherer || def.tags.includes('trade') || def.tags.includes('herdable');
  const militaryUnit = (def: EntityDef) => def.kind === 'unit' && !def.gatherer && !def.tags.includes('trade') &&
    (def.tags.includes('military') || def.tags.includes('monk') || !!def.combat);
  const ownedUnits = (ids: number[], accepts: (def: EntityDef) => boolean) => ids.filter(id => {
    const e = engine.entities.get(id);
    return e?.ownerId === player.playerId && e.action !== 'dead' && accepts(engine.getDefForEntity(e));
  });
  switch (cmd.type) {
    case 'set_economic_policy':
    case 'adopt_doctrine':
    case 'set_trade_cargo':
    case 'advance_age':
    case 'market_trade':
    case 'trade':
      return economy ? cmd : undefined;
    case 'repair': {
      if (!economy) return;
      const entityIds = ownedUnits(cmd.entityIds, def => !!def.gatherer);
      return entityIds.length ? { ...cmd, entityIds } : undefined;
    }
    case 'gather': {
      const entityIds = ownedUnits(cmd.entityIds, economy ? def => !!def.gatherer : def => def.tags.includes('monk'));
      return entityIds.length ? { ...cmd, entityIds } : undefined;
    }
    case 'build': {
      const def = player.resolvedDefs.get(cmd.buildingDefId);
      const isEcoBuilding = !!def && (def.tags.includes('economic') ||
        (def.populationProvided > 0 && !def.combat && !def.tags.includes('military')) ||
        !!(def.buildingAura && (def.buildingAura.farmBonusPct || def.buildingAura.passiveGoldPer40Ticks ||
          def.buildingAura.spawnEntityDefId || def.buildingAura.isDomesticTradeHub || def.buildingAura.buildSpeedPct)));
      if (!economy || !isEcoBuilding) return;
      const builderIds = ownedUnits(cmd.builderIds, unit => !!unit.gatherer);
      return builderIds.length ? { ...cmd, builderIds } : undefined;
    }
    case 'train': {
      const def = player.resolvedDefs.get(cmd.unitDefId);
      return def && (economy ? (!!def.gatherer || def.tags.includes('trade')) : militaryUnit(def)) ? cmd : undefined;
    }
    case 'research': {
      const tech = engine.registry.techs.get(cmd.techId);
      if (!tech) return;
      // Some castle technologies improve farms or trade. Classify those by their
      // declared beneficiaries, even when the building that researches them is military.
      const economic = tech.modifiers.some(m => m.stat.startsWith('gatherer.') || m.stat.startsWith('resourceNode.') ||
        m.target.tags?.some(t => ['economic', 'villager', 'farm', 'trade'].includes(t)) ||
        m.target.defIds?.some(id => player.resolvedDefs.get(id)?.tags.includes('economic'))) ||
        tech.researchedAtIds.some(id => player.resolvedDefs.get(id)?.tags.includes('economic'));
      return economic === economy ? cmd : undefined;
    }
    case 'enact_edict': {
      const edict = engine.registry.edicts.get(cmd.edictId);
      if (!edict) return;
      const isEcoEdict = edict.effects.gatherRatePct > 0 || edict.effects.goldIncomeMultiplierPct > 0 || edict.effects.buildSpeedPct > 0;
      return isEcoEdict === economy ? cmd : undefined;
    }
    case 'garrison': {
      const entityIds = ownedUnits(cmd.entityIds, economy ? def => !!def.gatherer : militaryUnit);
      return entityIds.length ? { ...cmd, entityIds } : undefined;
    }
    case 'ungarrison': {
      const host = engine.entities.get(cmd.buildingId);
      if (!host || host.ownerId !== player.playerId) return;
      const isRam = engine.getDefForEntity(host).tags.includes('siege');
      return isRam === !economy ? cmd : undefined;
    }
    case 'move': {
      const entityIds = ownedUnits(cmd.entityIds, economy ? ecoUnit : militaryUnit);
      return entityIds.length ? { ...cmd, entityIds } : undefined;
    }
    case 'stop':
    case 'set_stance':
    case 'use_ability':
    case 'attack_move': case 'attack_target': case 'attack_ground': {
      if (economy) return;
      const entityIds = ownedUnits(cmd.entityIds, militaryUnit);
      return entityIds.length ? { ...cmd, entityIds } : undefined;
    }
  }
}

interface SeatController extends IAIController {
  shouldDecide?(tick: number, playerId?: PlayerId): boolean;
}

/** Replay hosts may clear or replace controllers directly through the public Map. */
class AIControllerMap extends Map<PlayerId, SeatController> {
  private order?: PlayerId[];
  get sortedIds(): readonly PlayerId[] {
    return this.order ??= Array.from(this.keys()).sort((a, b) => a - b);
  }
  override set(id: PlayerId, controller: SeatController): this {
    if (!this.has(id)) this.order = undefined;
    return super.set(id, controller);
  }
  override delete(id: PlayerId): boolean {
    const removed = super.delete(id);
    if (removed) this.order = undefined;
    return removed;
  }
  override clear(): void {
    super.clear();
    this.order = undefined;
  }
}

export class SimEngine {
  readonly registry: ContentRegistry;
  readonly map: MapDocument;
  readonly nav: NavGrid;
  private readonly state: EngineState;
  private readonly pipeline: TickPipeline;
  private readonly retainHistory: boolean;
  readonly fog: FogOfWarSystem;
  readonly rng: SeededRng;
  readonly spatial = new SpatialHashGrid(4000);

  readonly players = new Map<PlayerId, SimPlayerState>();
  readonly entities: EntityStore;
  readonly projectiles: SimProjectile[] = [];
  readonly aiControllers = new AIControllerMap();

  tick = 0;

  get debugFlags(): Readonly<DebugFlags> { return this.state.flags; }
  get treatyRemainingTicks(): number { return this.state.treatyRemainingTicks; }
  /** Authoritative finish, retained even after a viewer consumes its event queue. */
  get officialResult() { return this.state.gameOver; }

  /** Uses the same gameplay kernel with bounded observer memory for unattended matches. */
  static forSettlement(registry: ContentRegistry, config: SimInitConfig): Pick<SimEngine,
    'tick' | 'players' | 'entities' | 'officialResult' | 'runUntilVictory' | 'computeStateHash' | 'getPlayerView'> {
    return new SimEngine(registry, { ...config, retainHistory: false });
  }

  constructor(registry: ContentRegistry, config: SimInitConfig) {
    this.registry = registry;
    this.retainHistory = config.retainHistory ?? true;
    this.entities = new EntityStore(registry);
    this.map = config.map;
    this.rng = new SeededRng(config.seed);
    this.nav = new NavGrid(config.map, config.ruleset);
    this.state = new EngineState(this.nav, registry, config);

    // Initialize players from declarative CivilizationDefs
    for (const pCfg of config.players) {
      const civ = registry.getCivilization(pCfg.civId);
      const player: SimPlayerState = {
        playerId: pCfg.playerId,
        name: pCfg.name,
        civId: civ.id,
        archStyle: civ.archStyle,
        team: pCfg.team,
        colorIndex: pCfg.colorIndex,
        isAI: pCfg.isAI,
        aiDifficulty: pCfg.aiDifficulty,
        age: config.startingAge ?? 'dark',
        resources: startingResources(civ.startingResources, config.startingResourcesMode),
        population: 0,
        populationCap: 0,
        researchedTechIds: new Set<string>(),
        resolvedDefs: new Map<string, EntityDef>(),
        score: 0,
        defeated: false,
        prestige: 0,
        economicPolicyId: registry.economicPolicies.get('agrarian')?.id,
        policyCooldownTicks: 0,
        prosperityScore: 0,
        prosperityTier: 0,
      };
      rebuildResolvedDefs(this, player);
      this.players.set(player.playerId, player);
      if (pCfg.isAI) {
        this.aiControllers.set(
          pCfg.playerId,
          new StarterAIController(pCfg.aiDifficulty ?? 'standard'),
        );
      }
    }

    initializeDiplomacy(this.players);
    for (const p of this.players.values()) p.diplomacy = new VersionedDiplomacy(p.diplomacy);
    this.fog = new FogOfWarSystem(config.map.width, config.map.height, Array.from(this.players.values()), config.map.elevation);
    if (config.revealMode && config.revealMode !== 'normal') this.fog.setInitialReveal(config.revealMode);

    // Spawn Gaia / Map placements
    for (const pl of config.map.placements) {
      if (isBridgeProp(pl.defId) && !registry.entities.has(pl.defId)) {
        this.nav.stampBridge(pl.tileX, pl.tileY);
        continue;
      }
      this.spawnEntityAtTile(pl.defId, pl.ownerId, pl.tileX, pl.tileY, true, pl.facingMilliDeg, pl.footprintTilesX, pl.footprintTilesY);
    }

    // Spawn each player's starting Town Center & starting units
    for (const pCfg of config.players) {
      const slot = config.map.playerStarts[pCfg.playerId] ?? config.map.playerStarts[0];
      if (!slot) continue;
      const civ = registry.getCivilization(pCfg.civId);

      // Town center centered around start slot
      const tc = this.spawnEntityAtTile(
        'town_center',
        pCfg.playerId,
        Math.max(1, slot.tileX - 2),
        Math.max(1, slot.tileY - 2),
        true,
        0,
      );
      tc.rallyPoint = {
        x: tileToMilliCenter(slot.tileX + 3),
        y: tileToMilliCenter(slot.tileY + 3),
      };

      let unitOffset = 0;
      for (const stack of civ.startingUnits) {
        for (let i = 0; i < stack.count; i++) {
          const sx = slot.tileX + (unitOffset % 3) - 1;
          const sy = slot.tileY + 3 + Math.floor(unitOffset / 3);
          this.spawnEntityAtTile(stack.defId, pCfg.playerId, sx, sy, true, 0);
          unitOffset++;
        }
      }
      startCivHooks(this, this.players.get(pCfg.playerId)!, tc);
    }

    this.pipeline = new TickPipeline(this, this.state);
    startRegicide(this, this.state);
    placeStartingBuildings(this, config.startingAge);
    recomputePopulations(this, this.state);
    initializeForestConcealment(this);
    this.fog.update(this.entities.roster.sightSources, this.players, this.registry);
    if (this.retainHistory) {
      this.state.analytics = new MatchAnalyticsTracker(this.players);
      this.state.analytics.capture(this, 0);
      this.pipeline.startAnalytics();
    } else this.state.pendingEvents.length = 0;
  }

  setAIController(playerId: PlayerId, controller: SeatController): void {
    this.aiControllers.set(playerId, controller);
  }

  getDefForEntity(entity: SimEntity): EntityDef {
    const owner = this.players.get(entity.ownerId);
    const base = owner?.resolvedDefs.get(entity.defId) ?? this.registry.getEntity(entity.defId);
    return withEntityFootprint(entity, base);
  }

  spawnEntityAtTile(
    defId: string,
    ownerId: PlayerId,
    tileX: number,
    tileY: number,
    isComplete: boolean,
    facingMilliDeg = 0,
    footprintTilesX?: number,
    footprintTilesY?: number,
  ): SimEntity {
    return spawnEntityAtTile(this, this.state, defId, ownerId, tileX, tileY, isComplete, facingMilliDeg, footprintTilesX, footprintTilesY);
  }

  private dispatchTick(externalCommands: readonly SimCommand[]): void {
    if (!externalCommands.length && !this.aiControllers.size) return;
    // Hand a seat over before polling it; disabling on a decision tick issues no last AI order.
    for (const cmd of externalCommands) {
      if (cmd.type === 'set_player_autopilot') executeCommand(this, this.state, cmd);
    }
    let recorded: SimCommand[] | undefined;
    let autopilot: SimCommand[] | undefined;
    let ratings: ReturnType<typeof publicPowerRatings> | undefined;

    // Poll AI controllers via strict Fog-of-War PlayerView
    for (const pid of this.aiControllers.sortedIds) {
      const ai = this.aiControllers.get(pid);
      const player = this.players.get(pid);
      if (!ai || !player || player.defeated) continue;
      if (ai.shouldDecide && !ai.shouldDecide(this.tick, pid)) continue;
      const cmds: SimCommand[] = [];
      for (const proposed of ai.decide(this.getPlayerView(pid, ratings ??= publicPowerRatings(this)))) {
        const order = deputyOrder(this, player, proposed);
        if (order) cmds.push(order);
      }
      if (cmds.length === 0) continue;
      player.autopilotStatus = describeOrders(cmds);
      if (player.autopilotEnabled) (autopilot ??= []).push(...cmds);
      else (recorded ??= [...externalCommands]).push(...cmds);
    }

    // Ordinary AI seats play back from the command log. Toggled seats regenerate their
    // decisions from the recorded handoff and the same pre-command fog view, exactly once.
    const commands = recorded ?? externalCommands;
    if (this.retainHistory && commands.length) {
      this.state.commandLog.push({ tick: this.tick, commands: structuredClone(recorded ?? [...externalCommands]) });
    }
    for (const cmd of commands) {
      if (cmd.type !== 'set_player_autopilot') executeCommand(this, this.state, cmd);
    }
    if (autopilot) for (const cmd of autopilot) executeCommand(this, this.state, cmd);
  }

  step(externalCommands: readonly SimCommand[] = []): void {
    this.dispatchTick(externalCommands);

    this.pipeline.step();
    if (this.retainHistory) {
      this.state.analytics!.step(this, this.state.gameOver);
      if (this.tick % 100 === 0) {
        this.state.checksums.push({ tick: this.tick, stateHash: this.computeStateHash() });
      }
    } else if (this.state.pendingEvents.length) {
      // Gameplay reads its own state and the official result. Only snapshots consume this queue.
      this.state.pendingEvents.length = 0;
    }
    this.tick++;
    stepTerms(this, this.state);
    if (this.state.recentFlares.length) expireFlares(this.state, this.tick);
  }

  /** Advance the same match to its official ending, an absolute tick boundary, or mutual elimination. */
  runUntilVictory(endTick = Infinity): void {
    if (endTick !== Infinity && (!Number.isSafeInteger(endTick) || endTick < 0)) {
      throw new RangeError('Expected a nonnegative integer tick boundary');
    }
    while (this.tick < endTick && !this.state.gameOver && !this.state.allPlayersDefeated) this.step();
  }

  computeStateHash(): number {
    return renderStateHash(this, this.state);
  }

  getPlayerView(playerId: PlayerId, ratings?: ReturnType<typeof publicPowerRatings>): SimPlayerView {
    return getPlayerView(this, this.state, playerId, ratings);
  }

  getRenderSnapshot(viewerPlayerId: PlayerId, includeDebugOverlays = false): RenderSnapshot {
    return getRenderSnapshot(this, this.state, viewerPlayerId, includeDebugOverlays);
  }

  getIncrementalRenderSnapshot(viewerPlayerId: PlayerId, includeDebugOverlays = false, reset = false,
    client = false): IncrementalRenderSnapshot {
    const snapshots = this.state.renderSnapshots ??= new IncrementalSnapshot();
    return snapshots.read(this, this.state, viewerPlayerId, includeDebugOverlays, reset, client);
  }

  drainRenderEvents(viewerPlayerId: PlayerId): RenderSnapshot['events'] {
    return drainRenderEvents(this, this.state, viewerPlayerId);
  }

  exportReplay(): ReplayDocument {
    if (!this.retainHistory) throw new Error('Create a recording SimEngine to export a replay');
    return exportReplay(this, this.state);
  }

  getMatchAnalytics(): MatchAnalytics {
    return this.state.analytics?.report(this) ?? emptyMatchAnalytics(this.officialResult?.tick ?? this.tick);
  }
}
