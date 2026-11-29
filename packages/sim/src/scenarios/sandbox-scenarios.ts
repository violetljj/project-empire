import { GAIA_PLAYER_ID, type DebugFlags, type MapDocument, type SimCommand } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { tileToMilliCenter } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { generateFairMap } from '../mapgen/generator.js';
import { EPIC_WAR_SIZE, epicWarOrders, layOutEpicWar } from '../sandbox.js';
import type { MatchPlayerConfig, SimEntity } from '../types.js';
import { evolutionPlayers, layOutEvolution, layOutDuel, startEvolution } from './evolution-and-duel.js';
import { goldenTownOrders, layOutGoldenTown } from './golden-town.js';
import { layOutMaterialCalib, materialCalibPlayers } from './material-calib.js';

export const SANDBOX_SCENARIOS = [
  { id: 'civ_parade', name: '八文明大阅兵', description: '在同一片草坪上检阅八种阵营色、建筑和文明专属精锐。' },
  { id: 'slope_march', name: '高低坡与浅滩行军', description: '六种部队沿两处浅滩来回穿越河谷与四级台地。' },
  { id: 'siege_battle', name: '城堡攻防战', description: '冲车、投石车与骑兵进攻山堡，僧侣在两翼争夺圣物。' },
  { id: 'epic_late_war', name: '帝王双桥决战', description: '两岸城镇集结 384 名帝王军，龙骑与塔盾前锋在双石桥交战，后方炮阵同时推进。' },
  { id: 'naval_clash', name: '两岸海战', description: '两支舰队交锋于海峡，渔船沿岸作业，十二名骑士在运输船上待命登陆。' },
  { id: 'eco_stress', name: '采集微操压测', description: '八名村民在城镇中心旁伐木、采矿、采果、猎鹿、牧羊、种田和建房，另有一羊一鹿在草地漫步。' },
  { id: 'ai_watch', name: '上帝视角 AI 观战', description: '全图观看最高难度与困难 AI 在公平随机平原上的对局。' },
  { id: 'age_evolution', name: '时代跃迁与奇观阅兵场', description: '沿检阅道逐列比较四代城镇中心、升代地标、军备与八文明精锐。' },
  { id: 'm10a_duel', name: 'M10A 高级 AI 对决', description: '苍穹汗国与紫宸拜占庭两位宗师在平原商道上争夺驿站与富矿。' },
  { id: 'golden_town', name: '黄金中世纪城镇样板', description: '登上双重城垣，俯瞰磨坊麦田、往返石桥的商车与南门巡防队。' },
  { id: 'material_calib', name: '基础材质校准场', description: '在同一片草坪与石坪上，对照石木、屋瓦、布篷、金属甲胄与树冠。' },
] as const;

export type SandboxScenarioId = typeof SANDBOX_SCENARIOS[number]['id'];

export interface SandboxScenario {
  map: MapDocument;
  players: MatchPlayerConfig[];
  initialDebugFlags: DebugFlags;
  /** Run once on a fresh engine. Opening orders are included in the replay. */
  setup(engine: SimEngine): void;
}

function place(map: MapDocument, defId: string, ownerId: number, tileX: number, tileY: number, facingMilliDeg = 0): void {
  map.placements.push({ defId, ownerId, tileX, tileY, facingMilliDeg });
}

function actors(engine: SimEngine, ownerId: number, defId?: string): SimEntity[] {
  return [...engine.entities.values()].filter(e => e.ownerId === ownerId && (!defId || e.defId === defId))
    .sort((a, b) => a.id - b.id);
}

function parade(map: MapDocument, players: MatchPlayerConfig[], registry: ContentRegistry): void {
  for (let y = 0; y < map.height; y++) {
    for (let x = 0; x < map.width; x++) {
      map.terrain[y * map.width + x] = x % 16 === 0 || y % 32 === 0 ? 'dirt' :
        (Math.floor(x / 4) + Math.floor(y / 4)) % 2 ? 'grass' : 'meadow';
    }
  }
  for (const p of players) {
    const x = (p.playerId % 4) * 16;
    const y = Math.floor(p.playerId / 4) * 32;
    const uniqueUnit = registry.getCivilization(p.civId).uniqueUnitId;
    const exhibits = [
      ['town_center', 1, 2], ['castle', 10, 2], ['house', 2, 9], ['blacksmith', 10, 9],
      ['university', 1, 15], ['wonder', 9, 14], ['monastery', 1, 21], ['siege_workshop', 10, 22],
      [uniqueUnit, 2, 28], ['battering_ram', 5, 28], ['mangonel', 9, 28], ['monk', 13, 28],
    ] as const;
    for (const [id, dx, dy] of exhibits) place(map, id, p.playerId, x + dx, y + dy, 90000);
    place(map, 'relic', GAIA_PLAYER_ID, x + 7, y + 16);
  }
}

const marchLanes = [
  ['militia', 11], ['villager', 13], ['knight', 15],
  ['archer', 29], ['battering_ram', 31], ['mangonel', 33],
] as const;
const northEnd = 9;
const southEnd = 38;

function slopeMarch(map: MapDocument): void {
  for (let y = 0; y < map.height; y++) {
    const bankDistance = Math.max(0, Math.abs(y - 24) - 1);
    const height = Math.min(4, Math.floor(bankDistance / 3));
    for (let x = 0; x < map.width; x++) {
      const i = y * map.width + x;
      const ford = (x >= 10 && x <= 16) || (x >= 28 && x <= 34);
      map.elevation[i] = height;
      // A three-tile channel with dry banks at +/-2 also marks both timber
      // bridge sites for the renderer using only existing terrain vocabulary.
      map.terrain[i] = bankDistance === 0 ? (ford ? 'shallow_water' : 'deep_water') :
        bankDistance === 1 ? 'sand' : ford ? 'dirt' : height === 4 ? 'meadow' : 'grass';
    }
  }
  for (const [defId, x] of marchLanes) place(map, defId, 0, x, southEnd, -90000);
}

function startPatrol(engine: SimEngine): void {
  // Each reversal goes through the public command stream; a replay only needs
  // the map and recorded orders. A manually diverted unit leaves the patrol.
  const lanes = new Map(actors(engine, 0).map(e => [e.id, e.x]));
  engine.setAIController(0, {
    id: 'sandbox_slope_patrol', difficulty: 'casual',
    decide(view) {
      if (view.tick % 10) return [];
      const commands: SimCommand[] = [];
      for (const e of [...view.ownEntities].sort((a, b) => a.id - b.id)) {
        const x = lanes.get(e.id);
        if (x === undefined || e.action !== 'idle' || Math.abs(x - e.x) > 500) continue;
        const atNorth = Math.abs(e.y - tileToMilliCenter(northEnd)) <= 500;
        if (!atNorth && Math.abs(e.y - tileToMilliCenter(southEnd)) > 500) continue;
        commands.push({ type: 'move', playerId: 0, entityIds: [e.id],
          target: { x, y: tileToMilliCenter(atNorth ? southEnd : northEnd) } });
      }
      return commands;
    },
  });
}

function siegeBattle(map: MapDocument): void {
  for (let y = 0; y < map.height; y++) {
    for (let x = 0; x < map.width; x++) {
      const i = y * map.width + x;
      map.elevation[i] = x < 31 ? 0 : x < 35 ? 1 : x < 38 ? 2 : 3;
      if (y >= 31 && y <= 33) map.terrain[i] = 'dirt';
    }
  }
  place(map, 'monastery', 0, 19, 22);
  place(map, 'monastery', 1, 43, 42);
  place(map, 'castle', 1, 38, 30);
  place(map, 'watch_tower', 1, 35, 25);
  place(map, 'watch_tower', 1, 35, 38);
  for (let y = 23; y <= 40; y++) {
    if (y < 31 || y > 33) place(map, 'stone_wall', 1, 34, y);
  }
  for (const y of [27, 32, 37]) place(map, 'mangonel', 0, 28, y);
  for (const y of [29, 32, 35]) place(map, 'battering_ram', 0, 30, y);
  for (const y of [29, 31, 33]) {
    place(map, 'knight', 0, 32, y);
    place(map, 'spearman', 0, 29, y);
    place(map, 'archer', 0, 26, y);
    place(map, 'spearman', 1, 35, y, 180000);
    place(map, 'archer', 1, 37, y, 180000);
  }
  place(map, 'monk', 0, 23, 22);
  place(map, 'monk', 0, 25, 43);
  place(map, 'monk', 1, 36, 43);
  place(map, 'relic', GAIA_PLAYER_ID, 27, 22);
  place(map, 'relic', GAIA_PLAYER_ID, 31, 43);
}

function siegeOrders(engine: SimEngine): SimCommand[] {
  const orders: SimCommand[] = [];
  const relics = actors(engine, GAIA_PLAYER_ID, 'relic');
  for (const playerId of [0, 1]) {
    orders.push({ type: 'debug_set_age', playerId, age: playerId === 0 ? 'castle' : 'imperial' });
    orders.push({ type: 'debug_grant_resources', playerId, resources: { food: 5000, wood: 5000, gold: 5000, stone: 5000 } });
    const army = actors(engine, playerId).filter(e => {
      const def = engine.getDefForEntity(e);
      return def.locomotion && def.combat;
    });
    orders.push({ type: 'attack_move', playerId, entityIds: army.map(e => e.id),
      target: { x: tileToMilliCenter(playerId === 0 ? 39 : 30), y: tileToMilliCenter(32) } });
    for (const monk of actors(engine, playerId, 'monk')) {
      const relic = [...relics].sort((a, b) => Math.abs(a.y - monk.y) - Math.abs(b.y - monk.y) || a.id - b.id)[0]!;
      orders.push({ type: 'gather', playerId, entityIds: [monk.id], resourceEntityId: relic.id });
    }
  }
  return orders;
}

const warships = ['war_galley', 'fire_ship', 'demolition_raft', 'cannon_galleon'] as const;

function navalClash(map: MapDocument): void {
  for (let y = 0; y < map.height; y++) {
    // The southern tidal shelf is shared by mounted troops and shallow-draft ships.
    const westShelf = 16 + Math.max(0, 3 - Math.abs(y - 45));
    for (let x = 0; x < map.width; x++) {
      const i = y * map.width + x;
      map.elevation[i] = x >= 15 && x <= 48 ? 0 : 1;
      map.terrain[i] = x < 15 || x > 48 ? 'grass' : x === 15 || x === 48 ? 'sand'
        : x <= westShelf || x === 47 ? 'shallow_water' : 'deep_water';
    }
  }
  for (const owner of [0, 1]) {
    const west = owner === 0;
    place(map, 'dock', owner, west ? 15 : 46, 16);
    place(map, 'fishing_boat', owner, west ? 19 : 44, 18);
    place(map, 'deep_fish', GAIA_PLAYER_ID, west ? 21 : 42, 18);
    for (const [i, id] of warships.entries()) {
      place(map, id, owner, west ? 25 - i % 2 : 38 + i % 2, 26 + i * 3, west ? 0 : 180000);
    }
  }
  place(map, 'castle', 1, 48, 35);
  place(map, 'transport_ship', 0, 16, 45);
  for (let dy = -2; dy <= 2; dy++) {
    for (let dx = -2; dx <= 2; dx++) {
      const r2 = dx * dx + dy * dy;
      if (r2 > 0 && r2 <= 4) place(map, 'knight', 0, 16 + dx, 45 + dy);
    }
  }
  place(map, 'wild_boar', GAIA_PLAYER_ID, 8, 29);
  for (const y of [28, 30, 32]) place(map, 'gray_wolf', GAIA_PLAYER_ID, 57, y);
}

function navalOrders(engine: SimEngine): SimCommand[] {
  const orders: SimCommand[] = [];
  const fish = actors(engine, GAIA_PLAYER_ID, 'deep_fish').sort((a, b) => a.x - b.x);
  for (const playerId of [0, 1]) {
    orders.push({ type: 'debug_set_age', playerId, age: 'imperial' });
    orders.push({ type: 'gather', playerId, entityIds: actors(engine, playerId, 'fishing_boat').map(e => e.id),
      resourceEntityId: fish[playerId]!.id });
    orders.push({ type: 'attack_move', playerId,
      entityIds: actors(engine, playerId).filter(e => engine.getDefForEntity(e).tags.includes('ship') && engine.getDefForEntity(e).combat).map(e => e.id),
      target: { x: tileToMilliCenter(playerId === 0 ? 38 : 25), y: tileToMilliCenter(31) } });
  }
  orders.push({ type: 'garrison', playerId: 0, buildingId: actors(engine, 0, 'transport_ship')[0]!.id,
    entityIds: actors(engine, 0, 'knight').map(e => e.id) });
  return orders;
}

const ecoJobs = [
  // Each worker starts beside its resource or construction site.
  // [job, worker X, worker Y, target X, target Y]
  ['pine_tree', 19, 19, 18, 19], ['berry_bush', 27, 19, 27, 18],
  ['gold_mine', 29, 22, 30, 22], ['stone_mine', 27, 28, 28, 28],
  ['deer', 18, 24, 17, 24], ['sheep', 20, 18, 21, 18],
  ['farm', 22, 28, 20, 27], ['house', 27, 25, 28, 24],
] as const;

function ecoStress(map: MapDocument): void {
  place(map, 'town_center', 0, 22, 22);
  for (const [job, x, y, targetX, targetY] of ecoJobs) {
    place(map, 'villager', 0, x, y);
    if (job !== 'house') place(map, job, job === 'farm' ? 0 : GAIA_PLAYER_ID, targetX, targetY);
  }
  place(map, 'oak_tree', GAIA_PLAYER_ID, 17, 18);
  place(map, 'sheep', GAIA_PLAYER_ID, 24, 18);
  place(map, 'deer', GAIA_PLAYER_ID, 18, 29);
}

function ecoOrders(engine: SimEngine): SimCommand[] {
  const workers = actors(engine, 0, 'villager');
  return ecoJobs.map(([job, , , tileX, tileY], i): SimCommand => {
    const worker = workers[i]!;
    if (job === 'house') {
      return { type: 'build', playerId: 0, builderIds: [worker.id], buildingDefId: job, tileX, tileY };
    }
    const distance = (e: SimEntity) => (e.x - worker.x) ** 2 + (e.y - worker.y) ** 2;
    const node = actors(engine, job === 'farm' ? 0 : GAIA_PLAYER_ID, job).sort((a, b) => distance(a) - distance(b) || a.id - b.id)[0]!;
    return { type: 'gather', playerId: 0, entityIds: [worker.id], resourceEntityId: node.id };
  });
}

export function createSandboxScenario(scenarioId: SandboxScenarioId, registry: ContentRegistry, seed: number): SandboxScenario {
  const metadata = SANDBOX_SCENARIOS.find(s => s.id === scenarioId);
  if (!metadata) throw new Error(`Unknown sandbox scenario: ${scenarioId}`);
  const civIds = [...registry.civilizations.keys()].sort();
  if (!civIds.length) throw new Error('Sandbox scenarios require a registered civilization');
  const paradeMode = scenarioId === 'civ_parade';
  const watching = scenarioId === 'ai_watch';
  const duel = scenarioId === 'm10a_duel';
  const epicWar = scenarioId === 'epic_late_war';
  const playerCount = paradeMode ? Math.min(8, civIds.length) : watching || duel || epicWar || scenarioId === 'siege_battle' || scenarioId === 'naval_clash' ? 2 : 1;
  const seats = duel ? ['steppe_khanate', 'aurelian_empire'] : epicWar ? ['aurelian_empire', 'ironforge_guild'] : civIds.slice(0, playerCount);
  const players: MatchPlayerConfig[] = scenarioId === 'age_evolution' ? evolutionPlayers(registry) :
    scenarioId === 'material_calib' ? materialCalibPlayers() : Array.from({ length: playerCount }, (_, playerId) => {
    const civ = registry.getCivilization(seats[playerId % seats.length]!);
    return { playerId, civId: civ.id, name: civ.displayName, team: paradeMode ? 0 : playerId, colorIndex: playerId,
      isAI: watching || duel, aiDifficulty: duel ? 'grandmaster' : watching ? (playerId === 0 ? 'grandmaster' : 'hard') : undefined };
  });
  const size = epicWar ? EPIC_WAR_SIZE : scenarioId === 'slope_march' || scenarioId === 'eco_stress' ? 48 : 64;
  // The staged maps place their exact cast themselves. Player starts would
  // also generate normal TCs, villagers and scouts in the engine constructor.
  const map: MapDocument = watching ? generateFairMap({ templateId: 'open_plains', seed, width: size, height: size, playerCount }) : {
    formatVersion: 1, id: `sandbox_${scenarioId}_${seed}`, name: metadata.name, templateId: scenarioId, seed,
    width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(1),
    placements: [], playerStarts: [], triggers: [],
  };
  switch (scenarioId) {
    case 'civ_parade': parade(map, players, registry); break;
    case 'slope_march': slopeMarch(map); break;
    case 'siege_battle': siegeBattle(map); break;
    case 'epic_late_war': layOutEpicWar(map, registry); break;
    case 'naval_clash': navalClash(map); break;
    case 'eco_stress': ecoStress(map); break;
    case 'age_evolution': layOutEvolution(map, registry, players); break;
    case 'm10a_duel': layOutDuel(map); break;
    case 'golden_town': layOutGoldenTown(map); break;
    case 'material_calib': layOutMaterialCalib(map); break;
  }
  const initialDebugFlags: DebugFlags = { instantBuild: false, revealMode: 'visible' };
  return {
    map, players, initialDebugFlags,
    setup(engine) {
      if (scenarioId === 'age_evolution') return startEvolution(engine, initialDebugFlags);
      const orders: SimCommand[] = [{ type: 'debug_set_flags', playerId: 0, ...initialDebugFlags }];
      if (paradeMode) {
        // Keep parade seats peaceful without triggering instant allied-conquest game_over at 00:00.
        if (players.length > 1) {
          orders.push(
            { type: 'set_diplomacy', playerId: 0, targetPlayerId: 1, stance: 'neutral' },
            { type: 'set_diplomacy', playerId: 1, targetPlayerId: 0, stance: 'neutral' },
          );
        }
        for (const { playerId } of players) orders.push({ type: 'debug_set_age', playerId, age: 'imperial' });
      } else if (scenarioId === 'slope_march') startPatrol(engine);
      else if (scenarioId === 'siege_battle') orders.push(...siegeOrders(engine));
      else if (epicWar) orders.push(...epicWarOrders(engine));
      else if (scenarioId === 'naval_clash') orders.push(...navalOrders(engine));
      else if (scenarioId === 'eco_stress') orders.push(...ecoOrders(engine));
      else if (scenarioId === 'golden_town') orders.push(...goldenTownOrders(engine));
      else if (scenarioId === 'material_calib') orders.push(
        { type: 'debug_set_age', playerId: 0, age: 'castle' },
        // Neutral exhibits stay idle without claiming an allied-conquest victory.
        { type: 'set_diplomacy', playerId: 0, targetPlayerId: 1, stance: 'neutral' },
        { type: 'set_diplomacy', playerId: 1, targetPlayerId: 0, stance: 'neutral' },
      );
      engine.step(orders);
    },
  };
}
