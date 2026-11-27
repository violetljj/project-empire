import type {
  DebugFlags,
  EntityDef,
  EntityId,
  IAIController,
  MapDocument,
  PlayerId,
  PlayerView,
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
import {
  buildingCompleted,
  killEntity,
  rebuildResolvedDefs,
  recomputePopulations,
  refreshEntityHealth,
  resourceDepleted,
  spawnEntityAtTile,
} from './engine/entity-lifecycle.js';
import { stepProduction } from './engine/production-phase.js';
import { computeStateHash, exportReplay, getPlayerView, getRenderSnapshot } from './engine/snapshot-builder.js';
import { cancelMarch, stepGarrisonOrders } from './engine/unit-orders.js';
import { NavGrid } from './nav/nav-grid.js';
import { addPrestige, applyAgeBranch, edictGoldIncome, stepAbilityEdictTimers } from './systems/abilities-edicts.js';
import { stepBuildingAuras } from './systems/building-auras.js';
import { stepCombatSystem } from './systems/combat.js';
import { matchParam, onCivKill, startCivHooks, stepCivHooks } from './systems/civ-hooks.js';
import { initializeDiplomacy, isHostile } from './systems/diplomacy.js';
import { stepEconomySystem } from './systems/economy.js';
import { FogOfWarSystem } from './systems/fog.js';
import { computeInfluenceBonuses } from './systems/influence.js';
import { stepM10aDepth } from './systems/m10a-depth.js';
import { stepRelicMonkSystem } from './systems/relic-monk.js';
import { stepTradeAndGatesSystem } from './systems/trade-civic.js';
import { startRegicide, stepVictorySystem } from './systems/victory.js';
import { WildlifeSystem } from './systems/wildlife.js';
import type { SimEntity, SimInitConfig, SimPlayerState, SimProjectile } from './types.js';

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

export class SimEngine {
  readonly registry: ContentRegistry;
  readonly map: MapDocument;
  readonly nav: NavGrid;
  private readonly state: EngineState;
  private readonly wildlife = new WildlifeSystem();
  readonly fog: FogOfWarSystem;
  readonly rng: SeededRng;
  readonly spatial = new SpatialHashGrid(4000);

  readonly players = new Map<PlayerId, SimPlayerState>();
  readonly entities: EntityStore;
  readonly projectiles: SimProjectile[] = [];
  readonly aiControllers = new Map<PlayerId, IAIController>();

  tick = 0;

  get debugFlags(): Readonly<DebugFlags> { return this.state.flags; }
  /** Authoritative finish, retained even after a viewer consumes its event queue. */
  get officialResult() { return this.state.gameOver; }

  constructor(registry: ContentRegistry, config: SimInitConfig) {
    this.registry = registry;
    this.entities = new EntityStore(registry);
    this.map = config.map;
    this.rng = new SeededRng(config.seed);
    this.nav = new NavGrid(config.map);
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
        age: 'dark',
        resources: { ...civ.startingResources },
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
    this.fog = new FogOfWarSystem(config.map.width, config.map.height, Array.from(this.players.values()));

    // Spawn Gaia / Map placements
    for (const pl of config.map.placements) {
      this.spawnEntityAtTile(pl.defId, pl.ownerId, pl.tileX, pl.tileY, true, pl.facingMilliDeg);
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

    startRegicide(this, this.state);
    recomputePopulations(this, this.state);
    this.fog.update(this.entities.values(), this.players, this.registry);
  }

  setAIController(playerId: PlayerId, controller: IAIController): void {
    this.aiControllers.set(playerId, controller);
  }

  getDefForEntity(entity: SimEntity): EntityDef {
    const owner = this.players.get(entity.ownerId);
    if (owner) {
      const resolved = owner.resolvedDefs.get(entity.defId);
      if (resolved) return resolved;
    }
    return this.registry.getEntity(entity.defId);
  }

  spawnEntityAtTile(
    defId: string,
    ownerId: PlayerId,
    tileX: number,
    tileY: number,
    isComplete: boolean,
    facingMilliDeg = 0,
  ): SimEntity {
    return spawnEntityAtTile(this, this.state, defId, ownerId, tileX, tileY, isComplete, facingMilliDeg);
  }

  private dispatchTick(externalCommands: readonly SimCommand[]): void {
    // Hand a seat over before polling it; disabling on a decision tick issues no last AI order.
    for (const cmd of externalCommands) {
      if (cmd.type === 'set_player_autopilot') executeCommand(this, this.state, cmd);
    }
    const recorded: SimCommand[] = [...externalCommands];
    const autopilot: SimCommand[] = [];

    // Poll AI controllers via strict Fog-of-War PlayerView
    const aiPlayerIds = Array.from(this.aiControllers.keys()).sort((a, b) => a - b);
    for (const pid of aiPlayerIds) {
      const ai = this.aiControllers.get(pid);
      const player = this.players.get(pid);
      if (!ai || !player || player.defeated) continue;
      if (ai.shouldDecide && !ai.shouldDecide(this.tick)) continue;
      const cmds: SimCommand[] = [];
      for (const proposed of ai.decide(this.getPlayerView(pid))) {
        const order = deputyOrder(this, player, proposed);
        if (order) cmds.push(order);
      }
      if (cmds.length === 0) continue;
      player.autopilotStatus = describeOrders(cmds);
      (player.autopilotEnabled ? autopilot : recorded).push(...cmds);
    }

    // Ordinary AI seats play back from the command log. Toggled seats regenerate their
    // decisions from the recorded handoff and the same pre-command fog view, exactly once.
    if (recorded.length) this.state.commandLog.push({ tick: this.tick, commands: structuredClone(recorded) });
    for (const cmd of recorded) {
      if (cmd.type !== 'set_player_autopilot') executeCommand(this, this.state, cmd);
    }
    for (const cmd of autopilot) executeCommand(this, this.state, cmd);
  }

  step(externalCommands: readonly SimCommand[] = []): void {
    this.dispatchTick(externalCommands);

    stepGarrisonOrders(this, this.state);

    const auraBonus = stepBuildingAuras(this, this.state.maxPopCap);
    const bonuses = computeInfluenceBonuses(this, auraBonus);
    const influenceBonusPct = (entity: SimEntity) => bonuses.get(entity.id) ?? 0;
    stepEconomySystem({
      tick: this.tick,
      candidates: this.entities.roster.actors,
      registry: this.registry,
      entities: this.entities,
      players: this.players,
      nav: this.nav,
      events: this.state.pendingEvents,
      getDef: (e) => this.getDefForEntity(e),
      influenceBonusPct,
      auraBonus,
      carriedFarmIds: this.state.carriedFarmIds,
      onBuildingCompleted: site => buildingCompleted(this, this.state, site, applyAgeBranch),
      onResourceDepleted: node => resourceDepleted(this, this.state, node),
    });

    const waystationVisionChanged = stepM10aDepth(this);
    stepTradeAndGatesSystem(this, this.state, bonuses);
    stepProduction(this, this.state, bonuses);

    stepCivHooks(this);
    stepCombatSystem({
      tick: this.tick,
      candidates: this.entities.roster.actors,
      spatial: this.spatial,
      registry: this.registry,
      entities: this.entities,
      players: this.players,
      projectiles: this.projectiles,
      nextProjectileId: () => this.state.nextProjectileSeq++,
      nav: this.nav,
      elevation: this.map.elevation,
      mapWidth: this.map.width,
      isTileVisible: (playerId, x, y) => this.fog.isTileVisibleForPlayer(playerId, x, y),
      events: this.state.pendingEvents,
      getDef: (e) => this.getDefForEntity(e),
      influenceBonusPct,
      unitAttackBonusPct: entity => auraBonus(entity, 'unitAttackPct'),
      chargeBonusPct: player => matchParam(this, player, 'chargeBonusPct'),
      onKill: (ownerId, victim) => {
        onCivKill(this, this.state.pendingEvents, ownerId, victim);
        const victor = this.players.get(ownerId), defender = this.players.get(victim.ownerId);
        if (!victor || !defender || !isHostile(victor, defender)) return;
        const kind = this.getDefForEntity(victim).kind;
        if (kind === 'unit' || kind === 'building') addPrestige(victor, kind === 'building' ? 8 : 3);
      },
      onEntityDied: (entity) => {
        killEntity(this, this.state, entity);
        recomputePopulations(this, this.state);
      },
    });

    this.stepRelics();
    this.wildlife.stepWildlifeSystem(this, this.state.initSeed);
    this.state.motion.step({
      mobile: this.entities.roster.mobile,
      registry: this.registry,
      march: this.state.march,
      tick: this.tick,
      entities: this.entities,
      players: this.players,
      spatial: this.spatial,
      nav: this.nav,
      elevation: this.map.elevation,
      mapWidth: this.map.width,
      mapHeight: this.map.height,
      getDef: (e) => this.getDefForEntity(e),
    });

    // Update Fog of War every 2 ticks (10 Hz) to keep CPU lean
    if (this.tick % 2 === 0 || waystationVisionChanged) {
      this.fog.update(this.entities.values(), this.players, this.registry);
    }

    if (!this.state.gameOver) stepVictorySystem(this, this.state);
    stepAbilityEdictTimers(this);

    // Periodic deterministic state hash checkpoint
    if (this.tick % 100 === 0) {
      this.state.checksums.push({ tick: this.tick, stateHash: this.computeStateHash() });
    }

    this.tick++;
  }

  private stepRelics(): void {
    // This phase credits monastery gold. Scale only that income, including relics deposited this tick.
    const balances = new Map<SimPlayerState, number>();
    if ((this.tick + 1) % 40 === 0) {
      for (const p of this.players.values()) if (p.activeEdictId) balances.set(p, p.resources.gold);
    }
    stepRelicMonkSystem(this, this.state.pendingEvents, target => {
      cancelMarch(this.state, target);
      refreshEntityHealth(this, target);
      recomputePopulations(this, this.state);
    });
    for (const [p, before] of balances) {
      p.resources.gold = before + edictGoldIncome(this.registry, p, p.resources.gold - before);
    }
  }

  computeStateHash(): number {
    return this.state.hashFarmCargo(computeStateHash(this, this.state));
  }

  getPlayerView(playerId: PlayerId): PlayerView {
    return getPlayerView(this, this.state, playerId);
  }

  getRenderSnapshot(viewerPlayerId: PlayerId, includeDebugOverlays = false): RenderSnapshot {
    return getRenderSnapshot(this, this.state, viewerPlayerId, includeDebugOverlays);
  }

  exportReplay(): ReplayDocument {
    return exportReplay(this, this.state);
  }
}
