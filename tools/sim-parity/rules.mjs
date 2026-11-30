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

const { SimCommandSchema } = await import('../../packages/contracts/dist/index.js');
const { BASE_CONTENT_PACK, ContentRegistry } = await import('../../packages/data/dist/index.js');
const { SimEngine, generateStarterMap } = await import('../../packages/sim/dist/index.js');
const { stepAbilityEdictTimers } = await import('../../packages/sim/dist/systems/abilities-edicts.js');
const { stepTreaty } = await import('../../packages/sim/dist/engine/match-setup.js');
const { stepCivHooks } = await import('../../packages/sim/dist/systems/civ-hooks.js');
const { stepVictorySystem } = await import('../../packages/sim/dist/systems/victory.js');
const { creditHarvest, noteWarContact, stepWarWeariness } = await import('../../packages/sim/dist/systems/war-weariness.js');
const { compiledRegistry } = await import('./content.mjs');

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const trackedEvents = new Set(['diplomacy_changed', 'tribute_sent', 'map_flare', 'terms_offered', 'terms_resolved',
  'vassal_rebelled', 'player_defeated', 'game_over', 'victory_countdown_started', 'sacred_site_captured',
  'civ_bonus_triggered', 'ability_activated', 'edict_enacted', 'treaty_ended']);
const terms = (from, to, kind) => ({ type: 'propose_terms', playerId: from, targetPlayerId: to, kind, subjectId: from });
const respond = (id, offerId, accept = true) => ({ type: 'respond_terms', playerId: id, offerId, accept });
const stance = (from, to, relation) => ({ type: 'set_diplomacy', playerId: from, targetPlayerId: to, stance: relation });

function seatRoster(count) {
  return [...registry.civilizations.keys()].slice(0, count).map((civId, playerId) => ({
    playerId, name: `Seat ${playerId}`, civId, team: playerId + 1, colorIndex: playerId, isAI: false,
  }));
}

function capture(engine) {
  const players = [...engine.players.values()].map(p => ({
    id: p.playerId, resources: { ...p.resources }, defeated: p.defeated, prestige: p.prestige ?? 0,
    weariness: p.warWeariness ?? 0, overlord: p.overlordId ?? null,
    stances: [...p.diplomacy].sort((a, b) => a[0] - b[0]), truces: [...(p.truces ?? [])].sort((a, b) => a[0] - b[0]),
    edict: p.activeEdictId ?? null, edictTicks: p.activeEdictTicks ?? 0, edictCooldown: p.edictCooldownTicks ?? 0,
  }));
  const { state } = engine;
  return { players, countdown: state.victoryCountdown ?? null, result: engine.officialResult ?? null,
    offers: [...state.termsOffers.values()], allDefeated: !!state.allPlayersDefeated,
    treaty: state.treatyRemainingTicks };
}

function run(name, config, ticks, commandEntries, operations = []) {
  const engine = new SimEngine(registry, config);
  const state = engine.state;
  const commands = new Map(commandEntries.map(([tick, batch]) => [tick, batch.map(cmd => SimCommandSchema.parse(cmd))]));
  state.pendingEvents.length = 0;
  engine.pipeline.step = () => {
    stepCivHooks(engine);
    if (engine.tick % 2 === 0) engine.fog.update(engine.entities.roster.sightSources, engine.players, registry);
    stepWarWeariness(engine);
    if (!state.gameOver) stepVictorySystem(engine, state);
    state.regicideKills.clear();
    stepAbilityEdictTimers(engine);
    stepTreaty(engine, state);
  };
  const events = [];
  for (let tick = 0; tick < ticks; tick++) {
    for (const op of operations.filter(op => op.tick === tick)) {
      if (op.type === 'harvest') creditHarvest(engine.players, engine.players.get(op.seat), op.resource, op.amount);
      else if (op.type === 'warContact') noteWarContact(engine.players.get(op.seat), engine.players.get(op.other), tick);
      else if (op.type === 'prestige') engine.players.get(op.seat).prestige = op.amount;
      else if (op.type === 'weariness') engine.players.get(op.seat).warWeariness = op.amount;
    }
    engine.step(commands.get(tick) ?? []);
    events.push(...state.pendingEvents.splice(0).filter(event => trackedEvents.has(event.type)));
  }
  return { name, config, ticks, commands: [...commands], operations, events, expected: capture(engine) };
}

function config(seed, count) {
  const players = seatRoster(count);
  const map = generateStarterMap({ templateId: 'open_plains', seed, width: 80, height: 80, playerCount: count });
  return { seed, map, players };
}

const diplomacy = config(233001, 5);
const edict = [...registry.edicts.values()].find(e => !e.spawnUnitsAtTc.length);
if (!edict) throw new Error('Rules fixture needs a grant-only edict');
const fixtures = [run('peace, tribute, fealty, release, surrender and expiration', diplomacy, 635, [
  [0, [{ type: 'debug_grant_resources', playerId: 0, resources: { food: 0, wood: 0, gold: 475, stone: 0 } }]],
  [1, [terms(0, 1, 'peace')]], [2, [terms(1, 0, 'peace')]], [3, [respond(1, 1)]], [4, [stance(0, 1, 'enemy')]],
  [5, [terms(0, 2, 'vassalage')]], [6, [respond(2, 2)]], [7, [{ type: 'tribute', playerId: 0, targetPlayerId: 2, resource: 'gold', amount: 51 }]],
  [8, [{ type: 'map_flare', playerId: 2, target: { x: 2_500, y: 3_500 }, intent: 'attack', note: '进攻' }]], [9, [stance(2, 0, 'neutral')]],
  [11, [terms(3, 2, 'surrender')]], [12, [respond(2, 3)]], [20, [terms(0, 4, 'peace')]],
  [31, [{ type: 'enact_edict', playerId: 1, edictId: edict.id }]],
], [
  ...Array.from({ length: 7 }, () => ({ type: 'harvest', tick: 8, seat: 0, resource: 'food', amount: 1 })),
  { type: 'prestige', tick: 30, seat: 1, amount: 100 },
  { type: 'weariness', tick: 190, seat: 4, amount: 60 },
  { type: 'warContact', tick: 192, seat: 4, other: 1 },
])];

const conquest = config(233002, 2);
conquest.victoryMode = 'conquest';
const staged = new SimEngine(registry, conquest);
const defeat = [...staged.entities.values()].filter(entity => entity.ownerId === 1).map(entity => entity.id);
fixtures.push(run('conquest after ordered casualties', conquest, 5, [
  [2, [{ type: 'debug_kill_entities', playerId: 0, entityIds: defeat }]],
]));

const regicide = config(233003, 2);
regicide.victoryMode = 'regicide';
const royal = [...new SimEngine(registry, regicide).entities.values()].find(entity => entity.defId === 'king' && entity.ownerId === 1);
if (!royal) throw new Error('Regicide match did not place a royal for seat 1');
fixtures.push(run('regicide while the opponent still has an army', regicide, 8, [
  [3, [{ type: 'debug_kill_entities', playerId: 0, entityIds: [royal.id] }]],
]));

const sacred = config(233004, 2);
const siteDef = [...registry.entities.values()].find(def => def.tags.includes('sacred_site'));
const monkDef = [...registry.entities.values()].find(def => def.kind === 'unit' && def.tags.includes('monk'));
const guardDef = [...registry.entities.values()].find(def => def.kind === 'unit' && def.tags.includes('military'));
if (!siteDef || !monkDef || !guardDef) throw new Error('Sacred-site trace needs a site, monk, and guard');
sacred.map.placements = sacred.map.placements.filter(p => p.defId !== siteDef.id);
const near = sacred.map.playerStarts[0];
const x = near.tileX + 8;
const y = near.tileY;
sacred.map.placements.push(
  { defId: siteDef.id, ownerId: -1, tileX: x, tileY: y, facingMilliDeg: 0 },
  { defId: monkDef.id, ownerId: 0, tileX: x + 1, tileY: y, facingMilliDeg: 0 },
  { defId: guardDef.id, ownerId: 1, tileX: x + 1, tileY: y + 1, facingMilliDeg: 0 },
);
const placedGuard = [...new SimEngine(registry, sacred).entities.values()].find(entity => entity.defId === guardDef.id && entity.ownerId === 1);
if (!placedGuard) throw new Error('Sacred-site trace did not place the contesting guard');
fixtures.push(run('contested sacred site through the victory countdown', sacred, 5_020, [
  [110, [{ type: 'debug_kill_entities', playerId: 0, entityIds: [placedGuard.id] }]],
]));

fixtures.push(run('treaty expires at the last tick stage', { ...config(233005, 2), treatyMinutes: 1 }, 1_203, []));

mkdirSync(out, { recursive: true });
writeFileSync(resolve(out, 'registry.json'), JSON.stringify(compiledRegistry()) + '\n');
writeFileSync(resolve(out, 'rules.json'), JSON.stringify(fixtures) + '\n');
console.log(`${fixtures.length} isolated rules traces, ${fixtures.reduce((count, fixture) => count + fixture.events.length, 0)} domain events`);
