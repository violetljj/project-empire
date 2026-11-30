// pnpm exec tsx --tsconfig tools/sim-profile/tsconfig.json tools/sim-parity/endgame-scenes.mjs [seed]
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../packages/data/dist/index.js';
import { ENDGAME_SEEDS, ENDGAME_TICKS, EndgameEvents, sixKingdoms } from '../balance-lab/src/endgame-audit.ts';
import { replayRules } from '../../packages/client/src/worker/replay-setup.ts';
import { commandTape } from './command-tape.mjs';

const seed = process.argv[2] === undefined ? undefined : Number(process.argv[2]);
if (seed !== undefined && !ENDGAME_SEEDS.includes(seed)) throw new Error('Choose an official sandbox-audit endgame seed');
const output = resolve('tools/sim-parity/out/endgame');
mkdirSync(output, { recursive: true });
const registry = new ContentRegistry([BASE_CONTENT_PACK]);

for (const current of seed === undefined ? ENDGAME_SEEDS : [seed]) {
  const { sim, opening, seats, mapHash } = sixKingdoms(registry, current);
  const start = sim.exportReplay();
  const config = { ...replayRules(start), seed: current, players: start.players, map: sim.map };
  const tape = commandTape(sim);
  const events = new EndgameEvents();
  let gameOver = null;
  const hashes = [sim.computeStateHash()];
  while (sim.tick < ENDGAME_TICKS && !sim.officialResult) {
    tape.step(sim.tick === 0 ? [opening] : undefined);
    for (const event of sim.drainRenderEvents(-1)) {
      events.observe(event);
      if (event.type === 'game_over') gameOver = event;
    }
    hashes.push(sim.computeStateHash());
    if (sim.tick % 6000 === 0) console.log(`${current} reached ${sim.tick}/${ENDGAME_TICKS}`);
  }
  const result = { config, hashes, commandLog: tape.commandLog, auditEndgame: true, gameOver,
    seats, mapHash, events, officialResult: sim.officialResult ?? null };
  writeFileSync(join(output, `${current}.json`), JSON.stringify(result) + '\n');
  console.log(`${current} ended at ${sim.tick}, ${tape.commandLog.length} command batches, hash ${hashes.at(-1)}`);
}
