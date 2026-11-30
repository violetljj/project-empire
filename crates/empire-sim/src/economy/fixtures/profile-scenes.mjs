// Record the same workloads used by the TypeScript stage profiler.
// pnpm exec tsx --tsconfig tools/sim-profile/tsconfig.json crates/empire-sim/src/economy/fixtures/profile-scenes.mjs
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { replayRules } from '../../../../../packages/client/src/worker/replay-setup.ts';
import { createWorkload } from '../../../../../tools/sim-profile/src/scenarios.ts';
import { commandTape } from '../../../../../tools/sim-parity/command-tape.mjs';

const output = resolve(process.argv[2] ?? 'tools/sim-parity/out/economy-profile-scenes');
const requested = process.argv[3];
const scenes = ['blackwood', 'six-kingdoms', 'large-battle'];
if (requested && !scenes.includes(requested)) throw new Error('Unknown profile scene: ' + requested);
const tapePath = new URL('../../../../../empire-native/bench/fixtures/forest-t7180.replay.json', import.meta.url);
const tape = JSON.parse(readFileSync(tapePath, 'utf8'));
mkdirSync(output, { recursive: true });

for (const scene of scenes) {
  if (requested && requested !== scene) continue;
  const { engine, commands, viewer, start, end } = createWorkload(scene, tape);
  const replay = engine.exportReplay();
  const config = { ...replayRules(replay), seed: replay.seed, map: engine.map, players: replay.players };
  const recorded = commandTape(engine);
  const hashes = [engine.computeStateHash()];
  let minUnits = Infinity;
  let maxUnits = 0;
  while (engine.tick < end) {
    const tick = engine.tick;
    if (tick >= start) {
      const population = engine.entities.roster.units.length;
      minUnits = Math.min(minUnits, population);
      maxUnits = Math.max(maxUnits, population);
    }
    recorded.step(commands.get(tick));
    if (engine.tick === start) {
      engine.getIncrementalRenderSnapshot(viewer, false, true, true);
    } else if (engine.tick > start && engine.tick % 8 === 0) {
      engine.getIncrementalRenderSnapshot(viewer, false, false, true);
    } else if (engine.tick < start && engine.tick % 160 === 0) {
      engine.drainRenderEvents(-1);
    }
    hashes.push(engine.computeStateHash());
  }
  const result = { config, hashes, commandLog: recorded.commandLog, sampleStart: start, sampleEnd: end, tsMinUnits: minUnits, tsMaxUnits: maxUnits };
  writeFileSync(join(output, scene + '.json'), JSON.stringify(result) + '\n');
  console.log([scene, 'samples=' + (end - start), 'units=' + minUnits + '-' + maxUnits,
    'command-ticks=' + recorded.commandLog.length, 'final hash=' + hashes.at(-1)].join(' '));
}
