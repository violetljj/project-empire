import { spawnSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../../', import.meta.url));
const out = resolve(root, process.argv[2] ?? 'tools/sim-parity/out');
const tsc = resolve(root, 'node_modules/typescript/bin/tsc');
const build = spawnSync(process.execPath, [tsc, '-b', 'packages/sim'], { cwd: root, stdio: 'inherit' });
if (build.error) throw build.error;
if (build.status !== 0) throw new Error(`TypeScript build exited with ${build.status}`);

const { BASE_CONTENT_PACK, ContentRegistry } = await import('../../packages/data/dist/index.js');
const { SimCommandSchema } = await import('../../packages/contracts/dist/index.js');
const { SimEngine, generateStarterMap } = await import('../../packages/sim/dist/index.js');
const { stepGarrisonOrders } = await import('../../packages/sim/dist/engine/unit-orders.js');
const { compiledRegistry } = await import('./content.mjs');

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const seed = 229001;
const map = generateStarterMap({ templateId: 'open_plains', seed, width: 80, height: 80, playerCount: 2 });
const players = [...registry.civilizations.keys()].slice(0, 2).map((civId, playerId) => ({
  playerId, name: `Seat ${playerId}`, civId, team: playerId + 1, colorIndex: playerId, isAI: false,
}));
const config = { seed, map, players };
const engine = new SimEngine(registry, config);
// Keep the responsibilities owned by the engine core while the remaining systems are absent.
engine.pipeline.step = () => {
  const { state } = engine;
  stepGarrisonOrders(engine, state);
  if (engine.tick % 2 === 0) engine.fog.update(engine.entities.roster.sightSources, engine.players, registry);
  state.analytics?.observeTick(engine, state.pendingEvents);
};
const townCenter = [...engine.entities.values()].find(e => e.ownerId === 0 && e.defId === 'town_center');
const unit = [...engine.entities.values()].find(e => e.ownerId === 1 && e.defId === 'villager');
const start = map.playerStarts[0];
if (!townCenter || !unit || !start) throw new Error('Starter roster differs from the fixture');

const commandsByTick = new Map([
  [0, [{ type: 'debug_grant_resources', playerId: 0, resources: { food: 20, wood: 80, gold: 0, stone: 15 } }]],
  [67, [{ type: 'set_rally', playerId: 0, buildingIds: [townCenter.id],
    target: { x: (start.tileX + 4) * 1_000 + 500, y: (start.tileY + 4) * 1_000 + 500 } }]],
  [160, [{ type: 'debug_spawn_entity', playerId: 0, ownerId: 0, defId: 'villager', tileX: start.tileX, tileY: start.tileY }]],
  [280, [{ type: 'debug_kill_entities', playerId: 1, entityIds: [unit.id, unit.id] }]],
  [412, [{ type: 'debug_set_age', playerId: 0, age: 'feudal' }]],
]);
const initial = engine.computeStateHash();
const boundaryHashes = [initial];
for (let tick = 0; tick < 600; tick++) {
  engine.step((commandsByTick.get(tick) ?? []).map(command => SimCommandSchema.parse(command)));
  boundaryHashes.push(engine.computeStateHash());
}
const { commandLog, checksums } = engine.exportReplay();
const analytics = engine.getMatchAnalytics();
const playerViews = Object.fromEntries(players.map(({ playerId }) => [playerId, engine.getPlayerView(playerId)]));
if (commandLog.length !== commandsByTick.size || checksums.length !== 6 || initial === boundaryHashes.at(-1)) {
  throw new Error('Empty-pipeline trace failed its command, checkpoint, or state-change sanity check');
}
mkdirSync(out, { recursive: true });
writeFileSync(resolve(out, 'registry.json'), JSON.stringify(compiledRegistry()) + '\n');
writeFileSync(resolve(out, 'engine-config.json'), JSON.stringify(config) + '\n');
const trace = { config, commandLog, boundaryHashes, checksums, analytics, playerViews };
const orderedLists = (_, value) => value instanceof Map || value instanceof Set ? [...value] : value;
writeFileSync(resolve(out, 'engine-empty.json'), JSON.stringify(trace, orderedLists) + '\n');
console.log(`TS empty pipeline ${boundaryHashes.length} boundaries, ${commandLog.length} command batches, ${checksums.length} replay checkpoints`);
