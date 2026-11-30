import type { SimEngine } from '../engine.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import { addPrestige, applyAgeBranch, edictGoldIncome, stepAbilityEdictTimers } from '../systems/abilities-edicts.js';
import { stepBuildingAuras, type BuildingAuraBonus } from '../systems/building-auras.js';
import { matchParam, onCivKill, playerHasBallistics, stepCivHooks } from '../systems/civ-hooks.js';
import { stepCombatSystem, type CombatContext } from '../systems/combat.js';
import { isHostile } from '../systems/diplomacy.js';
import { stepEconomySystem, type EconomyContext } from '../systems/economy.js';
import { currentInfluenceBonuses } from '../systems/influence.js';
import { stepM10aDepth } from '../systems/m10a-depth.js';
import type { MovementContext } from '../systems/movement.js';
import { stepRelicMonkSystem } from '../systems/relic-monk.js';
import { noteShelterHit, stepAutoShelter, stepTradeAndGatesSystem } from '../systems/trade-civic.js';
import { stepVictorySystem } from '../systems/victory.js';
import { recordWarLoss, stepWarWeariness } from '../systems/war-weariness.js';
import { WildlifeSystem } from '../systems/wildlife.js';
import { createStealthQuery, stepTurretUpgrades } from '../systems/tactics-m10b.js';
import type { EngineState } from './engine-state.js';
import { buildingCompleted, killEntity, recomputePopulations, refreshEntityHealth, resourceDepleted } from './entity-lifecycle.js';
import { stepProduction } from './production-phase.js';
import { stepTreaty } from './match-setup.js';
import { cancelMarch, stepGarrisonOrders } from './unit-orders.js';

/** The playable game and settlement runners share one ordered sequence of authoritative phases. */
export class TickPipeline {
  private readonly economy: EconomyContext;
  private readonly combat: CombatContext;
  private readonly movement: MovementContext;
  private readonly wildlife = new WildlifeSystem();
  private readonly relicBalances = new Map<SimPlayerState, number>();
  private readonly converted: (entity: SimEntity) => void;
  private bonuses: ReadonlyMap<number, number> = new Map();
  private aura: BuildingAuraBonus = () => 0;

  constructor(private readonly engine: SimEngine, private readonly state: EngineState) {
    const { registry, entities, players, spatial, nav, map } = engine;
    const seasons = state.seasons;
    const shared = { registry, entities, players, nav, tick: 0,
      getDef: (entity: SimEntity) => engine.getDefForEntity(entity) };
    const influenceBonusPct = (entity: SimEntity) => this.bonuses.get(entity.id) ?? 0;
    this.economy = {
      ...shared, events: state.pendingEvents, influenceBonusPct, carriedFarmIds: state.carriedFarmIds,
      auraBonus: (entity, effect) => this.aura(entity, effect),
      seasonalFarmBonusPct: seasons && (() => seasons.farmBonusPct),
      onBuildingCompleted: site => buildingCompleted(engine, state, site, applyAgeBranch),
      onResourceDepleted: node => resourceDepleted(engine, state, node),
    };
    this.combat = {
      ...shared, events: state.pendingEvents, spatial, projectiles: engine.projectiles, influenceBonusPct,
      tacticalCallout: state.tacticalCallout,
      noteShelterHit: (worker, at) => noteShelterHit(players.get(worker.ownerId)!, worker, at),
      concealableUnits: entities.roster.concealableUnits,
      elevation: map.elevation, mapWidth: map.width, nextProjectileId: () => state.nextProjectileSeq++,
      isTileVisible: (id, x, y) => engine.fog.isTileVisibleForPlayer(id, x, y),
      createStealthQuery: () => {
        const visible = createStealthQuery(engine);
        return (id, target) => {
          const viewer = players.get(id);
          return !!viewer && visible(viewer, target);
        };
      },
      unitAttackBonusPct: entity => this.aura(entity, 'unitAttackPct'),
      hasBallistics: owner => playerHasBallistics(engine, owner),
      previousVelocity: id => state.motion.previousVelocity(id),
      chargeBonusPct: player => matchParam(engine, player, 'chargeBonusPct'),
      onKill: (ownerId, victim, frame) => {
        onCivKill(engine, state.pendingEvents, ownerId, victim, frame);
        const victor = players.get(ownerId), defender = players.get(victim.ownerId);
        if (!defender) return;
        const def = engine.getDefForEntity(victim);
        recordWarLoss(defender, def);
        if (!victor) return;
        if (ownerId !== victim.ownerId && (def.kind === 'unit' || def.kind === 'building')) {
          defender.lastHostileKillerId = ownerId;
          if (state.victoryMode === 'regicide' && def.kind === 'unit') state.regicideKills.set(victim.id, ownerId);
        }
        const hostile = isHostile(victor, defender);
        if (!hostile && !state.analytics) return;
        state.analytics?.observeKill(engine, victor, victim, def, hostile);
        if (!hostile) return;
        state.analytics?.recordKill(ownerId, victim, def);
        const kind = def.kind;
        if (kind === 'unit' || kind === 'building') addPrestige(victor, kind === 'building' ? 8 : 3);
      },
      onEntityDied: entity => {
        killEntity(engine, state, entity);
        recomputePopulations(engine, state);
      },
    };
    this.movement = { ...shared, spatial, march: state.march, mobile: [],
      elevation: map.elevation, mapWidth: map.width, mapHeight: map.height,
      seasonSpeedPct: seasons && ((entity, def) => seasons.movementPct(engine, entity, def, influenceBonusPct(entity))) };
    this.converted = entity => {
      cancelMarch(state, entity);
      refreshEntityHealth(engine, entity);
      recomputePopulations(engine, state);
    };
  }

  startAnalytics(): void {
    const analytics = this.state.analytics!;
    this.economy.onResourceDeposited = (id, type, amount) => analytics.recordDeposit(id, type, amount);
  }

  step(): void {
    const { engine, state } = this;
    const tick = engine.tick;
    state.seasons?.step(engine, state);
    stepGarrisonOrders(engine, state);
    this.aura = stepBuildingAuras(engine, state.maxPopCap, state.analytics);
    this.bonuses = currentInfluenceBonuses(engine, this.aura);
    this.economy.tick = tick;
    this.economy.candidates = engine.entities.roster.liveBuildersAndGatherers;
    stepEconomySystem(this.economy);
    const waystationVisionChanged = stepM10aDepth(engine);
    stepTradeAndGatesSystem(engine, state, this.bonuses);
    stepProduction(engine, state, this.bonuses);
    stepTurretUpgrades(engine, state.pendingEvents);
    stepCivHooks(engine);

    // Production can add actors in this tick. Combat can remove them before movement.
    this.combat.tick = tick;
    this.combat.treatyRemainingTicks = state.treatyRemainingTicks;
    this.combat.candidates = engine.entities.roster.liveActors;
    state.analytics?.beforeCombat(engine);
    stepCombatSystem(this.combat);
    this.stepRelics(tick);
    state.analytics?.observeRegiments(engine);
    this.wildlife.stepWildlifeSystem(engine, state.initSeed);
    this.movement.tick = tick;
    this.movement.mobile = engine.entities.roster.mobile;
    state.motion.step(this.movement);
    if (tick % 2 === 0 || waystationVisionChanged) {
      engine.fog.update(engine.entities.roster.sightSources, engine.players, engine.registry);
    }
    stepAutoShelter(engine, state);
    stepWarWeariness(engine);
    if (!state.gameOver) stepVictorySystem(engine, state);
    state.regicideKills.clear();
    stepAbilityEdictTimers(engine);
    if (state.treatyRemainingTicks > 0) stepTreaty(engine, state);
    state.analytics?.observeTick(engine, state.pendingEvents);
  }

  private stepRelics(tick: number): void {
    const { engine, state, relicBalances } = this;
    if ((tick + 1) % 40 === 0) {
      for (const p of engine.players.values()) if (p.activeEdictId) relicBalances.set(p, p.resources.gold);
    }
    stepRelicMonkSystem(engine, state.pendingEvents, this.converted);
    for (const [p, before] of relicBalances) {
      p.resources.gold = before + edictGoldIncome(engine.registry, p, p.resources.gold - before);
    }
    relicBalances.clear();
  }
}
