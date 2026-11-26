import {
  AGE_ORDER,
  FogState,
  GAIA_PLAYER_ID,
  MILLI_TILE,
  type AgeId,
  type EntityDef,
  type EntityId,
  type EntityRenderState,
  type IAIController,
  type MapDocument,
  type PlayerHudState,
  type PlayerId,
  type PlayerView,
  type RenderSnapshot,
  type ReplayDocument,
  type ResourceBundle,
  type SimCommand,
  type SimEvent,
  type TickCommandBundle,
  type VisibleEntityView,
} from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import {
  SeededRng,
  SpatialHashGrid,
  StateHasher,
  milliToTile,
  tileToMilliCenter,
} from '@empire/math';
import { StarterAIController } from './ai/starter-ai.js';
import { MarchPlanner } from './nav/march.js';
import { NavGrid } from './nav/nav-grid.js';
import { stepCombatSystem } from './systems/combat.js';
import { stepEconomySystem } from './systems/economy.js';
import { FogOfWarSystem } from './systems/fog.js';
import { MovementSystem } from './systems/movement.js';
import { stepProductionSystem } from './systems/production.js';
import type { SimEntity, SimInitConfig, SimPlayerState, SimProjectile } from './types.js';

export class SimEngine {
  readonly registry: ContentRegistry;
  readonly map: MapDocument;
  readonly nav: NavGrid;
  private readonly march: MarchPlanner;
  private readonly motion = new MovementSystem();
  readonly fog: FogOfWarSystem;
  readonly rng: SeededRng;
  readonly spatial = new SpatialHashGrid(4000);

  readonly players = new Map<PlayerId, SimPlayerState>();
  readonly entities = new Map<EntityId, SimEntity>();
  readonly projectiles: SimProjectile[] = [];
  readonly aiControllers = new Map<PlayerId, IAIController>();

  tick = 0;
  private nextEntityId = 1;
  private nextProjectileSeq = 1;
  private readonly maxPopCap: number;
  private readonly pendingEvents: SimEvent[] = [];
  private readonly commandLog: TickCommandBundle[] = [];
  private readonly checksums: Array<{ tick: number; stateHash: number }> = [];
  private readonly initSeed: number;

  constructor(registry: ContentRegistry, config: SimInitConfig) {
    this.registry = registry;
    this.map = config.map;
    this.initSeed = config.seed;
    this.maxPopCap = config.maxPopulationCap ?? 200;
    this.rng = new SeededRng(config.seed);
    this.nav = new NavGrid(config.map);
    this.march = new MarchPlanner(this.nav);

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
      };
      this.rebuildResolvedDefs(player);
      this.players.set(player.playerId, player);
      if (pCfg.isAI) {
        this.aiControllers.set(
          pCfg.playerId,
          new StarterAIController(pCfg.aiDifficulty ?? 'standard'),
        );
      }
    }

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
    }

    this.recomputePopulations();
    this.fog.update(Array.from(this.entities.values()), this.players, this.registry);
  }

  setAIController(playerId: PlayerId, controller: IAIController): void {
    this.aiControllers.set(playerId, controller);
  }

  private rebuildResolvedDefs(player: SimPlayerState): void {
    player.resolvedDefs.clear();
    for (const defId of this.registry.entities.keys()) {
      player.resolvedDefs.set(
        defId,
        this.registry.resolveEntityDef(defId, player.civId, player.age, player.researchedTechIds),
      );
    }
  }

  getDefForEntity(entity: SimEntity): EntityDef {
    const owner = this.players.get(entity.ownerId);
    if (owner) {
      const resolved = owner.resolvedDefs.get(entity.defId);
      if (resolved) return resolved;
    }
    return this.registry.getEntity(entity.defId);
  }

  private getElevationAtTile(tx: number, ty: number): number {
    const cx = Math.max(0, Math.min(this.map.width - 1, tx));
    const cy = Math.max(0, Math.min(this.map.height - 1, ty));
    return this.map.elevation[cy * this.map.width + cx] ?? 1;
  }

  spawnEntityAtTile(
    defId: string,
    ownerId: PlayerId,
    tileX: number,
    tileY: number,
    isComplete: boolean,
    facingMilliDeg = 0,
  ): SimEntity {
    const owner = this.players.get(ownerId);
    const def = owner?.resolvedDefs.get(defId) ?? this.registry.getEntity(defId);
    const id = this.nextEntityId++;

    let x: number;
    let y: number;
    if (def.footprint.shape === 'grid') {
      const w = def.footprint.tilesX ?? 1;
      const h = def.footprint.tilesY ?? 1;
      x = tileX * MILLI_TILE + Math.trunc((w * MILLI_TILE) / 2);
      y = tileY * MILLI_TILE + Math.trunc((h * MILLI_TILE) / 2);
      if (def.footprint.blocksMovement) {
        this.nav.stampObstacle(tileX, tileY, w, h, 1, def.footprint.isGate ? owner?.team : undefined);
      }
    } else {
      x = tileToMilliCenter(tileX);
      y = tileToMilliCenter(tileY);
    }

    const elev = this.getElevationAtTile(milliToTile(x), milliToTile(y));
    const maxHp = def.health?.maxHp ?? 100;
    const workTotal = Math.max(1, def.buildTicks);

    const entity: SimEntity = {
      id,
      defId,
      ownerId,
      x,
      y,
      z: elev * 750,
      facingMilliDeg,
      hp: isComplete ? maxHp : Math.max(1, Math.floor(maxHp * 0.1)),
      maxHp,
      action: 'idle',
      stance: def.kind === 'unit' ? 'aggressive' : 'stand_ground',
      formation: 'box',
      waypoints: [],
      commandQueue: [],
      carryAmount: 0,
      gatherAccumMilli: 0,
      resourceRemaining: def.resourceNode?.initialAmount,
      tileX: def.footprint.shape === 'grid' ? tileX : undefined,
      tileY: def.footprint.shape === 'grid' ? tileY : undefined,
      constructionWorkDone: isComplete ? workTotal : 0,
      constructionWorkTotal: workTotal,
      isComplete,
      productionQueue: [],
      garrisonedIds: [],
      attackCooldownTicks: 0,
    };

    this.entities.set(id, entity);
    this.pendingEvents.push({
      type: 'entity_spawned',
      tick: this.tick,
      entityId: id,
      defId,
      ownerId,
      x,
      y,
    });
    return entity;
  }

  private hasResources(player: SimPlayerState, cost: ResourceBundle): boolean {
    return (
      player.resources.food >= cost.food &&
      player.resources.wood >= cost.wood &&
      player.resources.gold >= cost.gold &&
      player.resources.stone >= cost.stone
    );
  }

  private spendResources(player: SimPlayerState, cost: ResourceBundle): void {
    player.resources.food -= cost.food;
    player.resources.wood -= cost.wood;
    player.resources.gold -= cost.gold;
    player.resources.stone -= cost.stone;
  }

  private recomputePopulations(): void {
    for (const p of this.players.values()) {
      p.population = 0;
      p.populationCap = 0;
    }
    for (const e of this.entities.values()) {
      if (e.action === 'dead') continue;
      const owner = this.players.get(e.ownerId);
      if (!owner) continue;
      const def = this.getDefForEntity(e);
      owner.population += def.populationCost;
      if (e.isComplete) {
        owner.populationCap += def.populationProvided;
      }
    }
    for (const p of this.players.values()) {
      p.populationCap = Math.min(this.maxPopCap, p.populationCap);
    }
  }

  private marchingUnits(ids: readonly EntityId[], playerId: PlayerId): SimEntity[] {
    const result: SimEntity[] = [];
    for (const id of [...new Set(ids)].sort((a, b) => a - b)) {
      const unit = this.entities.get(id);
      if (!unit || unit.ownerId !== playerId || unit.action === 'dead' || unit.garrisonedInId !== undefined) continue;
      if ((this.getDefForEntity(unit).locomotion?.speedMilliPerTick ?? 0) > 0) result.push(unit);
    }
    return result;
  }

  private cancelMarch(unit: SimEntity): void {
    this.march.orders.delete(unit.id);
    unit.attackMoveTarget = undefined;
  }

  private executeCommand(cmd: SimCommand): void {
    const player = this.players.get(cmd.playerId);
    if (!player || player.defeated) return;

    switch (cmd.type) {
      case 'move':
      case 'attack_move': {
        const units = this.marchingUnits(cmd.entityIds, cmd.playerId);
        const formation = cmd.formation ?? units[0]?.formation;
        if (formation) {
          this.march.issue(units, cmd.target, formation, cmd.type === 'attack_move',
            player.team, e => this.getDefForEntity(e));
        }
        break;
      }

      case 'gather': {
        const res = this.entities.get(cmd.resourceEntityId);
        if (!res || res.action === 'dead') return;
        const resDef = this.getDefForEntity(res);

        // Allow right-clicking an incomplete friendly building to send/resume villagers building it
        if (res.ownerId === cmd.playerId && resDef.kind === 'building' && !res.isComplete) {
          for (const eid of cmd.entityIds) {
            const e = this.entities.get(eid);
            if (!e || e.ownerId !== cmd.playerId || e.action === 'dead') continue;
            const def = this.getDefForEntity(e);
            if (!def.gatherer) continue;
            this.cancelMarch(e);
            e.action = 'building';
            e.targetEntityId = res.id;
            e.gatherTargetId = undefined;
            e.waypoints = this.nav.findPath(
              { x: e.x, y: e.y },
              { x: res.x, y: res.y },
              def.footprint.passabilityMask, undefined, player.team,
            );
          }
          break;
        }

        // Allow right-clicking a friendly drop-off building to force manual resource deposit
        if (
          res.ownerId === cmd.playerId &&
          resDef.kind === 'building' &&
          res.isComplete &&
          resDef.dropOffResources &&
          resDef.dropOffResources.length > 0
        ) {
          for (const eid of cmd.entityIds) {
            const e = this.entities.get(eid);
            if (!e || e.ownerId !== cmd.playerId || e.action === 'dead') continue;
            const def = this.getDefForEntity(e);
            if (!def.gatherer || e.carryAmount <= 0 || !e.carryType) continue;
            if (!resDef.dropOffResources.includes(e.carryType)) continue;
            this.cancelMarch(e);
            e.action = 'returning';
            e.dropOffTargetId = res.id;
            e.waypoints = this.nav.findPath(
              { x: e.x, y: e.y },
              { x: res.x, y: res.y },
              def.footprint.passabilityMask, undefined, player.team,
            );
          }
          break;
        }

        if ((res.resourceRemaining ?? 0) <= 0) return;
        for (const eid of cmd.entityIds) {
          const e = this.entities.get(eid);
          if (!e || e.ownerId !== cmd.playerId || e.action === 'dead') continue;
          const def = this.getDefForEntity(e);
          if (!def.gatherer) continue;
          this.cancelMarch(e);
          e.gatherTargetId = res.id;
          e.targetEntityId = undefined;
          e.action = 'gathering';
          e.waypoints = this.nav.findPath(
            { x: e.x, y: e.y },
            { x: res.x, y: res.y },
            def.footprint.passabilityMask, undefined, player.team,
          );
        }
        break;
      }

      case 'attack_target': {
        const target = this.entities.get(cmd.targetEntityId);
        if (!target || target.action === 'dead') return;
        for (const eid of cmd.entityIds) {
          const e = this.entities.get(eid);
          if (!e || e.ownerId !== cmd.playerId || e.action === 'dead') continue;
          const def = this.getDefForEntity(e);
          if (!def.combat) continue;
          this.cancelMarch(e);
          e.targetEntityId = target.id;
          e.gatherTargetId = undefined;
          e.action = 'attacking';
          if (def.locomotion) {
            e.waypoints = this.nav.findPath(
              { x: e.x, y: e.y },
              { x: target.x, y: target.y },
              def.footprint.passabilityMask, undefined, player.team,
            );
          }
        }
        break;
      }

      case 'build': {
        const bDef = player.resolvedDefs.get(cmd.buildingDefId);
        if (!bDef || bDef.kind !== 'building' || !bDef.cost) return;
        if (AGE_ORDER.indexOf(player.age) < AGE_ORDER.indexOf(bDef.age)) return;
        const w = bDef.footprint.tilesX ?? 2;
        const h = bDef.footprint.tilesY ?? 2;
        if (!this.nav.canPlaceBuilding(cmd.tileX, cmd.tileY, w, h)) {
          this.pendingEvents.push({
            type: 'command_rejected',
            tick: this.tick,
            playerId: cmd.playerId,
            reason: 'invalid_placement',
          });
          return;
        }
        if (!this.hasResources(player, bDef.cost)) {
          this.pendingEvents.push({
            type: 'command_rejected',
            tick: this.tick,
            playerId: cmd.playerId,
            reason: 'insufficient_resources',
          });
          return;
        }
        this.spendResources(player, bDef.cost);
        const site = this.spawnEntityAtTile(cmd.buildingDefId, cmd.playerId, cmd.tileX, cmd.tileY, false);
        for (const bid of cmd.builderIds) {
          const builder = this.entities.get(bid);
          if (!builder || builder.ownerId !== cmd.playerId || builder.action === 'dead') continue;
          const uDef = this.getDefForEntity(builder);
          if (!uDef.gatherer) continue;
          this.cancelMarch(builder);
          builder.action = 'building';
          builder.targetEntityId = site.id;
          builder.gatherTargetId = undefined;
          builder.waypoints = this.nav.findPath(
            { x: builder.x, y: builder.y },
            { x: site.x, y: site.y },
            uDef.footprint.passabilityMask, undefined, player.team,
          );
        }
        break;
      }

      case 'train': {
        const building = this.entities.get(cmd.buildingId);
        if (!building || building.ownerId !== cmd.playerId || !building.isComplete) return;
        const bDef = this.getDefForEntity(building);
        if (!bDef.production?.trainableIds.includes(cmd.unitDefId)) return;
        const uDef = player.resolvedDefs.get(cmd.unitDefId);
        if (!uDef || !uDef.cost) return;
        if (AGE_ORDER.indexOf(player.age) < AGE_ORDER.indexOf(uDef.age)) return;

        for (let i = 0; i < cmd.count; i++) {
          if (building.productionQueue.length >= 15) break;
          if (!this.hasResources(player, uDef.cost)) break;
          this.spendResources(player, uDef.cost);
          building.productionQueue.push({
            kind: 'unit',
            id: uDef.id,
            progressTicks: 0,
            totalTicks: Math.max(1, uDef.trainTicks),
          });
        }
        break;
      }

      case 'research': {
        const building = this.entities.get(cmd.buildingId);
        if (!building || building.ownerId !== cmd.playerId || !building.isComplete) return;
        if (player.researchedTechIds.has(cmd.techId)) return;
        const tech = this.registry.techs.get(cmd.techId);
        if (!tech || !tech.researchedAtIds.includes(building.defId)) return;
        if (AGE_ORDER.indexOf(player.age) < AGE_ORDER.indexOf(tech.age)) return;
        if (building.productionQueue.some((q) => q.kind === 'tech' && q.id === tech.id)) return;
        if (!this.hasResources(player, tech.cost)) return;

        this.spendResources(player, tech.cost);
        building.productionQueue.push({
          kind: 'tech',
          id: tech.id,
          progressTicks: 0,
          totalTicks: Math.max(1, tech.researchTicks),
        });
        break;
      }

      case 'advance_age': {
        const building = this.entities.get(cmd.buildingId);
        if (!building || building.ownerId !== cmd.playerId || !building.isComplete) return;
        const bDef = this.getDefForEntity(building);
        if (!bDef.production?.canAdvanceAge) return;
        const curIdx = AGE_ORDER.indexOf(player.age);
        const targetIdx = AGE_ORDER.indexOf(cmd.targetAge);
        if (targetIdx !== curIdx + 1) return;
        const ageDef = this.registry.getAge(cmd.targetAge);
        if (building.productionQueue.some((q) => q.kind === 'age')) return;
        if (!this.hasResources(player, ageDef.advanceCost)) return;

        this.spendResources(player, ageDef.advanceCost);
        building.productionQueue.push({
          kind: 'age',
          id: cmd.targetAge,
          progressTicks: 0,
          totalTicks: Math.max(1, ageDef.advanceTicks),
        });
        break;
      }

      case 'set_rally': {
        for (const bid of cmd.buildingIds) {
          const b = this.entities.get(bid);
          if (!b || b.ownerId !== cmd.playerId || b.action === 'dead') continue;
          b.rallyPoint = { x: cmd.target.x, y: cmd.target.y };
          b.rallyTargetEntityId = cmd.targetEntityId;
        }
        break;
      }

      case 'set_stance': {
        for (const eid of cmd.entityIds) {
          const e = this.entities.get(eid);
          if (!e || e.ownerId !== cmd.playerId) continue;
          e.stance = cmd.stance;
        }
        break;
      }

      case 'set_formation': {
        const units = this.marchingUnits(cmd.entityIds, cmd.playerId);
        this.march.reform(units, cmd.formation, player.team, e => this.getDefForEntity(e));
        break;
      }

      case 'stop': {
        for (const eid of cmd.entityIds) {
          const e = this.entities.get(eid);
          if (!e || e.ownerId !== cmd.playerId || e.action === 'dead') continue;
          this.cancelMarch(e);
          e.waypoints = [];
          e.targetEntityId = undefined;
          e.gatherTargetId = undefined;
          e.action = 'idle';
        }
        break;
      }

      default:
        break;
    }
  }

  step(externalCommands: readonly SimCommand[] = []): void {
    const tickCommands: SimCommand[] = [...externalCommands];

    // Poll AI controllers via strict Fog-of-War PlayerView
    const aiPlayerIds = Array.from(this.aiControllers.keys()).sort((a, b) => a - b);
    for (const pid of aiPlayerIds) {
      const ai = this.aiControllers.get(pid);
      const player = this.players.get(pid);
      if (!ai || !player || player.defeated) continue;
      const view = this.getPlayerView(pid);
      const cmds = ai.decide(view);
      for (const c of cmds) tickCommands.push(c);
    }

    if (tickCommands.length > 0) {
      this.commandLog.push({ tick: this.tick, commands: tickCommands });
      for (const cmd of tickCommands) {
        this.executeCommand(cmd);
      }
    }

    stepEconomySystem({
      tick: this.tick,
      entities: this.entities,
      players: this.players,
      nav: this.nav,
      events: this.pendingEvents,
      getDef: (e) => this.getDefForEntity(e),
      onBuildingCompleted: (site) => {
        this.recomputePopulations();
        const owner = this.players.get(site.ownerId);
        if (owner) owner.score += 100;
        this.pendingEvents.push({
          type: 'building_completed',
          tick: this.tick,
          entityId: site.id,
          defId: site.defId,
          ownerId: site.ownerId,
        });
      },
      onResourceDepleted: (node) => {
        this.cancelMarch(node);
        node.action = 'dead';
        const def = this.getDefForEntity(node);
        if (def.resourceNode?.clearsObstacleOnDeplete && def.footprint.blocksMovement &&
            node.tileX !== undefined && node.tileY !== undefined) {
          this.nav.stampObstacle(
            node.tileX,
            node.tileY,
            def.footprint.tilesX ?? 1,
            def.footprint.tilesY ?? 1,
            -1,
            def.footprint.isGate ? this.players.get(node.ownerId)?.team : undefined,
          );
        }
        this.pendingEvents.push({
          type: 'resource_depleted',
          tick: this.tick,
          entityId: node.id,
          tileX: node.tileX ?? milliToTile(node.x),
          tileY: node.tileY ?? milliToTile(node.y),
        });
      },
    });

    stepProductionSystem({
      tick: this.tick,
      entities: this.entities,
      players: this.players,
      registry: this.registry,
      events: this.pendingEvents,
      getDef: (e) => this.getDefForEntity(e),
      spawnTrainedUnit: (building, unitDefId) => {
        const bDef = this.getDefForEntity(building);
        const spawnTileX = (building.tileX ?? milliToTile(building.x)) + Math.floor((bDef.footprint.tilesX ?? 2) / 2);
        const spawnTileY = (building.tileY ?? milliToTile(building.y)) + (bDef.footprint.tilesY ?? 2);
        const uDef = this.players.get(building.ownerId)?.resolvedDefs.get(unitDefId) ?? this.registry.getEntity(unitDefId);
        const free = this.nav.findNearestWalkableTile(
          spawnTileX, spawnTileY, uDef.footprint.passabilityMask, 5, this.players.get(building.ownerId)?.team,
        );
        const unit = this.spawnEntityAtTile(
          unitDefId,
          building.ownerId,
          free?.x ?? spawnTileX,
          free?.y ?? spawnTileY,
          true,
        );
        this.recomputePopulations();

        // Execute building rally point automatically
        if (building.rallyTargetEntityId !== undefined) {
          const rTarget = this.entities.get(building.rallyTargetEntityId);
          if (rTarget && (rTarget.resourceRemaining ?? 0) > 0 && uDef.gatherer) {
            this.executeCommand({
              type: 'gather',
              playerId: building.ownerId,
              entityIds: [unit.id],
              resourceEntityId: rTarget.id,
            });
            return;
          }
        }
        if (building.rallyPoint) {
          this.executeCommand({
            type: 'move',
            playerId: building.ownerId,
            entityIds: [unit.id],
            target: building.rallyPoint,
          });
        }
      },
      onAgeAdvanced: (player, newAge) => {
        player.age = newAge;
        player.score += 500;
        this.rebuildResolvedDefs(player);
        this.recomputePopulations();
        this.pendingEvents.push({
          type: 'age_advanced',
          tick: this.tick,
          playerId: player.playerId,
          newAge,
        });
      },
      onTechCompleted: (player, techId) => {
        player.researchedTechIds.add(techId);
        player.score += 150;
        this.rebuildResolvedDefs(player);
        // Apply maxHp increases to existing units/buildings cleanly
        for (const e of this.entities.values()) {
          if (e.ownerId !== player.playerId || e.action === 'dead') continue;
          const def = this.getDefForEntity(e);
          if (def.health && def.health.maxHp > e.maxHp) {
            const delta = def.health.maxHp - e.maxHp;
            e.maxHp = def.health.maxHp;
            e.hp += delta;
          }
        }
        this.recomputePopulations();
      },
    });

    stepCombatSystem({
      tick: this.tick,
      entities: this.entities,
      players: this.players,
      projectiles: this.projectiles,
      nextProjectileId: () => this.nextProjectileSeq++,
      nav: this.nav,
      elevation: this.map.elevation,
      mapWidth: this.map.width,
      events: this.pendingEvents,
      getDef: (e) => this.getDefForEntity(e),
      onEntityDied: (entity) => {
        this.cancelMarch(entity);
        entity.action = 'dead';
        const def = this.getDefForEntity(entity);
        if (def.footprint.blocksMovement && entity.tileX !== undefined && entity.tileY !== undefined) {
          this.nav.stampObstacle(
            entity.tileX,
            entity.tileY,
            def.footprint.tilesX ?? 1,
            def.footprint.tilesY ?? 1,
            -1,
            def.footprint.isGate ? this.players.get(entity.ownerId)?.team : undefined,
          );
        }
        this.recomputePopulations();
        this.pendingEvents.push({
          type: 'entity_died',
          tick: this.tick,
          entityId: entity.id,
          defId: entity.defId,
          ownerId: entity.ownerId,
          x: entity.x,
          y: entity.y,
        });
      },
    });

    this.motion.step({
      march: this.march,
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
    if (this.tick % 2 === 0) {
      this.fog.update(Array.from(this.entities.values()), this.players, this.registry);
    }

    // Periodic deterministic state hash checkpoint
    if (this.tick % 100 === 0) {
      this.checksums.push({ tick: this.tick, stateHash: this.computeStateHash() });
    }

    this.tick++;
  }

  computeStateHash(): number {
    const h = new StateHasher();
    h.writeInt(this.tick);
    const playerIds = Array.from(this.players.keys()).sort((a, b) => a - b);
    for (const pid of playerIds) {
      const p = this.players.get(pid)!;
      h.writeInt(p.playerId);
      h.writeInt(p.resources.food);
      h.writeInt(p.resources.wood);
      h.writeInt(p.resources.gold);
      h.writeInt(p.resources.stone);
      h.writeInt(p.population);
      h.writeString(p.age);
    }
    const entityIds = Array.from(this.entities.keys()).sort((a, b) => a - b);
    for (const eid of entityIds) {
      const e = this.entities.get(eid)!;
      if (e.action === 'dead') continue;
      h.writeInt(e.id);
      h.writeInt(e.ownerId);
      h.writeInt(e.x);
      h.writeInt(e.y);
      h.writeInt(e.hp);
      h.writeInt(e.carryAmount);
      h.writeInt(e.resourceRemaining ?? -1);
      this.motion.hashEntity(h, e, this.march.orders.get(e.id));
    }
    return h.digest();
  }

  getPlayerView(playerId: PlayerId): PlayerView {
    const player = this.players.get(playerId);
    if (!player) throw new Error(`Unknown playerId: ${playerId}`);

    const ownEntities: VisibleEntityView[] = [];
    const visibleEnemies: VisibleEntityView[] = [];
    const visibleResources: VisibleEntityView[] = [];

    const orderedIds = Array.from(this.entities.keys()).sort((a, b) => a - b);
    for (const id of orderedIds) {
      const e = this.entities.get(id)!;
      if (e.action === 'dead' || e.garrisonedInId !== undefined) continue;
      const viewItem: VisibleEntityView = {
        id: e.id,
        defId: e.defId,
        ownerId: e.ownerId,
        x: e.x,
        y: e.y,
        hp: e.hp,
        maxHp: e.maxHp,
        action: e.action,
        resourceRemaining: e.resourceRemaining,
        constructionProgress: e.isComplete
          ? 1
          : e.constructionWorkDone / Math.max(1, e.constructionWorkTotal),
      };

      if (e.ownerId === playerId) {
        ownEntities.push(viewItem);
        continue;
      }

      const tx = milliToTile(e.x);
      const ty = milliToTile(e.y);
      const fogVal = this.fog.getTeamGrid(player.team)[ty * this.map.width + tx] ?? 0;

      if (e.ownerId === GAIA_PLAYER_ID) {
        if (fogVal >= FogState.EXPLORED && (e.resourceRemaining ?? 0) > 0) {
          visibleResources.push(viewItem);
        }
      } else {
        const other = this.players.get(e.ownerId);
        if (other && other.team !== player.team && fogVal === FogState.VISIBLE) {
          visibleEnemies.push(viewItem);
        }
      }
    }

    return {
      tick: this.tick,
      playerId,
      civId: player.civId,
      age: player.age,
      resources: { ...player.resources },
      population: player.population,
      populationCap: player.populationCap,
      mapWidth: this.map.width,
      mapHeight: this.map.height,
      ownEntities,
      visibleEnemies,
      visibleResources,
      exploredRatio: this.fog.getExploredRatio(player.team),
    };
  }

  getRenderSnapshot(viewerPlayerId: PlayerId): RenderSnapshot {
    const viewer = this.players.get(viewerPlayerId);
    const viewerTeam = viewer?.team ?? 0;
    const fogGrid = new Uint8Array(this.fog.getTeamGrid(viewerTeam));

    const idleByPlayer = new Map<PlayerId, EntityId[]>();
    const entities: EntityRenderState[] = [];

    for (const e of this.entities.values()) {
      if (e.action === 'dead' || e.garrisonedInId !== undefined) continue;
      const def = this.getDefForEntity(e);
      const owner = this.players.get(e.ownerId);

      if (def.tags.includes('villager') && e.action === 'idle') {
        let arr = idleByPlayer.get(e.ownerId);
        if (!arr) {
          arr = [];
          idleByPlayer.set(e.ownerId, arr);
        }
        arr.push(e.id);
      }

      // Apply fog visibility filtering for enemies
      const tx = milliToTile(e.x);
      const ty = milliToTile(e.y);
      const fogVal = fogGrid[ty * this.map.width + tx] ?? 0;
      const isFriendly = owner && owner.team === viewerTeam;
      if (!isFriendly) {
        if (def.kind === 'unit' && fogVal < FogState.VISIBLE) continue;
        if (def.kind !== 'unit' && fogVal < FogState.EXPLORED) continue;
      }

      entities.push({
        id: e.id,
        defId: e.defId,
        kind: def.kind,
        ownerId: e.ownerId,
        archStyle: owner?.archStyle ?? 'generic',
        age: owner?.age ?? 'dark',
        x: e.x,
        y: e.y,
        z: e.z,
        facingMilliDeg: e.facingMilliDeg,
        hp: e.hp,
        maxHp: e.maxHp,
        action: e.action,
        stance: e.stance,
        formation: e.formation,
        constructionProgress:
          def.kind === 'building'
            ? e.isComplete
              ? 1
              : e.constructionWorkDone / Math.max(1, e.constructionWorkTotal)
            : undefined,
        resourceRemaining: e.resourceRemaining,
        carryType: e.carryType,
        carryAmount: e.carryAmount,
        garrisonCount: e.garrisonedIds.length,
        rallyX: e.rallyPoint?.x,
        rallyY: e.rallyPoint?.y,
        productionQueue: e.productionQueue.length > 0 ? e.productionQueue.map((q) => ({ ...q })) : undefined,
        footprintTilesX: def.footprint.tilesX,
        footprintTilesY: def.footprint.tilesY,
        radiusMilli: def.footprint.radiusMilli,
      });
    }

    const players: PlayerHudState[] = Array.from(this.players.values()).map((p) => ({
      playerId: p.playerId,
      name: p.name,
      civId: p.civId,
      archStyle: p.archStyle,
      team: p.team,
      colorIndex: p.colorIndex,
      age: p.age,
      resources: { ...p.resources },
      population: p.population,
      populationCap: p.populationCap,
      idleVillagerIds: idleByPlayer.get(p.playerId) ?? [],
      researchedTechIds: Array.from(p.researchedTechIds),
      score: p.score,
      defeated: p.defeated,
    }));

    const events = this.pendingEvents.splice(0, this.pendingEvents.length);

    return {
      tick: this.tick,
      stateHash: this.computeStateHash(),
      mapWidth: this.map.width,
      mapHeight: this.map.height,
      viewerPlayerId,
      players,
      entities,
      projectiles: this.projectiles.map((p) => ({
        id: p.id,
        ownerId: p.ownerId,
        kind: p.kind,
        x: p.x,
        y: p.y,
        z: p.z,
        vx: 0,
        vy: 0,
        vz: 0,
      })),
      fogGrid,
      events,
    };
  }

  exportReplay(): ReplayDocument {
    return {
      formatVersion: 1,
      seed: this.initSeed,
      packIds: [...this.registry.packIds],
      mapTemplateId: this.map.templateId,
      mapSizeTiles: this.map.width,
      players: Array.from(this.players.values()).map((p) => ({
        playerId: p.playerId,
        name: p.name,
        civId: p.civId,
        team: p.team,
        colorIndex: p.colorIndex,
        isAI: p.isAI,
        aiDifficulty: p.aiDifficulty,
      })),
      commandLog: structuredClone(this.commandLog),
      checksums: [...this.checksums],
    };
  }
}
