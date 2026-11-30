// Record TypeScript's economy orders and every tick boundary for headless Rust playback.
import { mkdirSync, writeFileSync } from 'node:fs';
import { resolve, join } from 'node:path';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../../../packages/data/dist/index.js';
import { SimEngine, generateStarterMap } from '../../../../../packages/sim/dist/index.js';
import { StarterAIController } from '../../../../../packages/sim/dist/ai/starter-ai.js';

const output = resolve(process.argv[2] ?? 'tools/sim-parity/out/economy');
const limit = Number(process.argv[3] ?? 12_000);
const requestedCiv = process.argv[4];
const registry = new ContentRegistry([BASE_CONTENT_PACK]);
if (!Number.isSafeInteger(limit) || limit <= 0) throw new Error('Tick count must be a positive integer');
if (requestedCiv && !registry.civilizations.has(requestedCiv)) throw new Error('Civilization is absent from the base content pack');
mkdirSync(output, { recursive: true });

function economyOrder(sim, command) {
  const player = sim.players.get(command.playerId);
  const economicUnit = def => def?.gatherer || def?.tags.includes('trade') || def?.tags.includes('herdable');
  const actor = id => {
    const unit = sim.entities.get(id);
    return unit && unit.ownerId === command.playerId && economicUnit(sim.getDefForEntity(unit));
  };
  switch (command.type) {
    case 'build': {
      const def = player.resolvedDefs.get(command.buildingDefId);
      const available = def && (def.tags.includes('economic')
        || (def.populationProvided > 0 && !def.combat && !def.tags.includes('military'))
        || !!(def.buildingAura && (def.buildingAura.farmBonusPct || def.buildingAura.passiveGoldPer40Ticks
          || def.buildingAura.spawnEntityDefId || def.buildingAura.isDomesticTradeHub || def.buildingAura.buildSpeedPct)));
      if (!available) return;
      const builderIds = command.builderIds.filter(actor);
      return builderIds.length ? { ...command, builderIds } : undefined;
    }
    case 'train': return economicUnit(player.resolvedDefs.get(command.unitDefId)) ? command : undefined;
    case 'research': {
      const tech = registry.techs.get(command.techId);
      const economic = tech?.modifiers.some(m => m.stat.startsWith('gatherer.') || m.stat.startsWith('resourceNode.')
        || m.target.tags?.some(tag => ['economic', 'villager', 'farm', 'trade'].includes(tag))
        || m.target.defIds?.some(id => player.resolvedDefs.get(id)?.tags.includes('economic')))
        || tech?.researchedAtIds.some(id => player.resolvedDefs.get(id)?.tags.includes('economic'));
      return economic ? command : undefined;
    }
    case 'gather': case 'move': case 'repair': case 'trade': {
      const entityIds = command.entityIds.filter(actor);
      return entityIds.length ? { ...command, entityIds } : undefined;
    }
    case 'advance_age': case 'market_trade': case 'set_economic_policy':
    case 'set_trade_cargo': case 'toggle_auto_reseed': case 'set_rally': return command;
  }
}

for (const [index, civilization] of BASE_CONTENT_PACK.civilizations.entries()) {
  if (requestedCiv && requestedCiv !== civilization.id) continue;
  const civId = civilization.id;
  const seed = 231001 + index;
  const config = {
    seed,
    map: generateStarterMap({ templateId: 'open_plains', seed, width: 80, height: 80, playerCount: 2 }),
    players: [0, 1].map(playerId => ({
      playerId, name: 'Economy ' + (playerId + 1), team: playerId, colorIndex: playerId, civId,
      isAI: true, aiDifficulty: 'standard',
    })),
    treatyMinutes: 20,
  };
  const sim = new SimEngine(registry, config);
  for (const { playerId } of config.players) {
    const ai = new StarterAIController('standard', registry);
    sim.setAIController(playerId, {
      id: 'economy_fixture',
      shouldDecide: (tick, seat) => ai.shouldDecide(tick, seat),
      decide: view => ai.decide(view).map(command => economyOrder(sim, command)).filter(Boolean),
    });
  }
  const hashes = [sim.computeStateHash()];
  while (sim.tick < limit) {
    sim.step();
    hashes.push(sim.computeStateHash());
  }
  const replay = sim.exportReplay();
  writeFileSync(join(output, civId + '.json'), JSON.stringify({ config, hashes, commandLog: replay.commandLog }) + '\n');
  console.log([civId, 'seed=' + seed, 'ticks=' + limit, 'command-ticks=' + replay.commandLog.length, 'hash=' + hashes.at(-1)].join(' '));
}
