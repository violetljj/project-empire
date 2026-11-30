import { SIM_TPS, type MapDocument, type ReplayDocument, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine, createSandboxScenario, generateStarterMap } from '@empire/sim';
import { applyLobbyPreset, MIDGAME_TICKS } from '../../../packages/client/src/ui/lobby-roster.js';
import { restoreClassicMatchRules } from '../../../packages/client/src/ui/classic-match-rules.js';
import { replayRules } from '../../../packages/client/src/worker/replay-setup.js';
import { assignPlayerStarts, createRoster } from '../../../packages/client/src/worker/roster-builder.js';
import { epicWarOrders } from '../../../packages/sim/src/sandbox.js';

export type ScenarioId = 'blackwood' | 'six-kingdoms' | 'large-battle';

export interface Workload {
  id: ScenarioId;
  engine: SimEngine;
  viewer: number;
  start: number;
  end: number;
  commands: ReadonlyMap<number, SimCommand[]>;
  reference?: ReplayDocument['checksums'];
}

function blackwood(registry: ContentRegistry, tape: ReplayDocument): Workload {
  if (tape.mapTemplateId !== 'blackwood_pass' || tape.finalTick !== 7180 || tape.players.length !== 6) {
    throw new Error('Expected the Blackwood 3v3 fixture at tick 7180');
  }
  const { players, seed, mapTemplateId, mapSizeTiles, spawnLayout } = tape;
  const generated = generateStarterMap({ templateId: mapTemplateId, seed, width: mapSizeTiles,
    height: mapSizeTiles, playerCount: players.length });
  const map = spawnLayout ? assignPlayerStarts(generated, players, spawnLayout) : generated;
  const engine = new SimEngine(registry, { ...replayRules(tape), seed, map, players });
  const commands = new Map<number, SimCommand[]>();
  const manual = new Set(players.filter(player => !player.isAI).map(player => player.playerId));
  for (const bundle of tape.commandLog) {
    const input = bundle.commands.filter(command => manual.has(command.playerId));
    if (input.length) commands.set(bundle.tick, [...(commands.get(bundle.tick) ?? []), ...input]);
  }
  // AI is live on both sides of the archive boundary, so its whole cost is
  // represented. Report original checksums independently from the repeat check.
  const radius = 2 * 60 * SIM_TPS;
  return { id: 'blackwood', engine, viewer: 0, start: tape.finalTick - radius, end: tape.finalTick + radius,
    commands, reference: tape.checksums };
}

function sixKingdoms(registry: ContentRegistry): Workload {
  const config = applyLobbyPreset({
    ...restoreClassicMatchRules({}), lobbyMode: 'classic', matchFormat: '1v1', victoryMode: 'conquest',
    playerCivId: 'aegis_kingdom', enemyCivId: 'steppe_khanate', aiDifficulty: 'standard',
    templateId: 'open_plains', mapSize: 64, seed: 202611, spawnLayout: 'together', seats: [],
    maxPopulationCap: 200, diplomacyLocked: true,
  }, 'midgame');
  if (config.fastForwardTicks !== MIDGAME_TICKS) throw new Error('Midgame preset lost its fast-forward');
  const players = createRoster(registry, config);
  const { seed, templateId, mapSize: size, spawnLayout } = config;
  const generated = generateStarterMap({ templateId, seed, width: size, height: size, playerCount: players.length });
  const engine = new SimEngine(registry, { ...replayRules(config), seed,
    map: assignPlayerStarts(generated, players, spawnLayout), players });
  const commands = new Map<number, SimCommand[]>([
    [0, [{ type: 'set_player_autopilot', playerId: 0, enabled: true, mode: 'full', difficulty: config.aiDifficulty }]],
    [MIDGAME_TICKS - 1, [{ type: 'set_player_autopilot', playerId: 0, enabled: false }]],
  ]);
  return { id: 'six-kingdoms', engine, viewer: 0, start: MIDGAME_TICKS, end: MIDGAME_TICKS + 5 * 60 * SIM_TPS, commands };
}

const EXTRA_PER_SIDE = 384;

function addBattleReinforcements(map: MapDocument, registry: ContentRegistry): void {
  const occupied = new Set<number>();
  for (const place of map.placements) {
    const { tilesX = 1, tilesY = 1 } = registry.getEntity(place.defId).footprint;
    for (let y = place.tileY; y < place.tileY + tilesY; y++) {
      for (let x = place.tileX; x < place.tileX + tilesX; x++) occupied.add(y * map.width + x);
    }
  }
  const infantry = ['spearman', 'shield_swordsman', 'heavy_crossbowman', 'knight'] as const;
  // Place fresh reserves behind the stock bridge force, symmetric in both
  // armies, with distinct tiles outside existing town footprints.
  for (const ownerId of [0, 1]) {
    let added = 0;
    for (let x = 38; x >= 4 && added < EXTRA_PER_SIDE; x--) {
      const tileX = ownerId === 0 ? x : map.width - 1 - x;
      for (let dy = 0; dy < 68 && added < EXTRA_PER_SIDE; dy++) {
        const tileY = 48 + (dy % 2 ? -(dy + 1) / 2 : dy / 2);
        const i = tileY * map.width + tileX;
        if (occupied.has(i) || map.terrain[i] === 'deep_water' || map.terrain[i] === 'shallow_water') continue;
        map.placements.push({ defId: infantry[added % infantry.length]!, ownerId, tileX, tileY,
          facingMilliDeg: ownerId === 0 ? 0 : 180000 });
        occupied.add(i);
        added++;
      }
    }
    if (added !== EXTRA_PER_SIDE) throw new Error(`Only placed ${added} reinforcements for seat ${ownerId}`);
  }
}

function largeBattle(registry: ContentRegistry): Workload {
  const seed = 1024;
  const scenario = createSandboxScenario('epic_late_war', registry, seed);
  const { map, players } = scenario;
  addBattleReinforcements(map, registry);
  const engine = new SimEngine(registry, { map, players, seed });
  if (engine.entities.roster.units.length <= 1000) throw new Error('Large battle needs more than 1000 units');
  const orders: SimCommand[] = [{ type: 'debug_set_flags', playerId: 0, ...scenario.initialDebugFlags }, ...epicWarOrders(engine)];
  return { id: 'large-battle', engine, viewer: 0, start: 0, end: 90 * SIM_TPS, commands: new Map([[0, orders]]) };
}

export function createWorkload(id: ScenarioId, tape: ReplayDocument): Workload {
  const registry = new ContentRegistry([BASE_CONTENT_PACK]);
  switch (id) {
    case 'blackwood': return blackwood(registry, tape);
    case 'six-kingdoms': return sixKingdoms(registry);
    case 'large-battle': return largeBattle(registry);
  }
}
