import { mkdir, writeFile } from 'node:fs/promises';
import { dirname, isAbsolute, relative, resolve, sep } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { gzipSync } from 'node:zlib';
import type { ReplayDocument } from '../../../packages/contracts/dist/index.js';

/** Embed the recording and use only the same public package entry points as the game. */
export async function emitTest(replay: ReplayDocument, path: string): Promise<void> {
  const output = resolve(path);
  function entry(name: string): string {
    const absolute = fileURLToPath(new URL(`../../../packages/${name}/dist/index.js`, import.meta.url));
    const specifier = relative(dirname(output), absolute).split(sep).join('/');
    if (isAbsolute(specifier)) return JSON.stringify(pathToFileURL(absolute).href);
    return JSON.stringify(specifier.startsWith('.') ? specifier : './' + specifier);
  }
  const payload = gzipSync(JSON.stringify(replay)).toString('base64');
  const source = `import { gunzipSync } from 'node:zlib';
import { expect, it } from 'vitest';
import { ReplayDocumentSchema, type SimCommand } from ${entry('contracts')};
import { BASE_CONTENT_PACK, ContentRegistry } from ${entry('data')};
import { createSandboxScenario, generateStarterMap, SANDBOX_SCENARIOS, SimEngine } from ${entry('sim')};

const recording = '${payload}';

it('reproduces every recorded state checksum', () => {
  const replay = ReplayDocumentSchema.parse(JSON.parse(gunzipSync(Buffer.from(recording, 'base64')).toString('utf8')));
  const registry = new ContentRegistry([BASE_CONTENT_PACK]);
  expect(replay.packIds, 'content packs').toEqual([...registry.packIds]);
  expect(replay.checksums.length, 'recorded checksums').toBeGreaterThan(0);
  const sandbox = SANDBOX_SCENARIOS.find(s => s.id === replay.mapTemplateId);
  expect(sandbox || registry.mapTemplates.has(replay.mapTemplateId), 'known map template').toBeTruthy();
  // Sandbox setup orders, including debug flags, are already present in the command log.
  const map = sandbox ? createSandboxScenario(sandbox.id, registry, replay.seed).map : generateStarterMap({
    templateId: replay.mapTemplateId, seed: replay.seed, width: replay.mapSizeTiles,
    height: replay.mapSizeTiles, playerCount: replay.players.length,
  });
  expect([map.width, map.height], 'recorded dimensions').toEqual([replay.mapSizeTiles, replay.mapSizeTiles]);
  const engine = new SimEngine(registry, { seed: replay.seed, players: replay.players, map });
  engine.aiControllers.clear(); // The log already contains the AI's commands.

  const checkpoints = [...replay.checksums].sort((a, b) => a.tick - b.tick);
  for (const checkpoint of checkpoints) {
    expect(Number.isSafeInteger(checkpoint.tick) && checkpoint.tick >= 0, 'valid checkpoint tick').toBe(true);
  }
  let lastTick = checkpoints.at(-1)!.tick;
  const commands = new Map<number, SimCommand[]>();
  for (const bundle of replay.commandLog) {
    expect(Number.isSafeInteger(bundle.tick), 'valid command tick').toBe(true);
    const batch = commands.get(bundle.tick);
    if (batch) {
      for (const command of bundle.commands) batch.push(command);
    } else commands.set(bundle.tick, [...bundle.commands]);
    lastTick = Math.max(lastTick, bundle.tick);
  }

  let verified = 0;
  while (engine.tick <= lastTick) {
    const tick = engine.tick;
    engine.step(commands.get(tick));
    if (checkpoints[verified]?.tick !== tick) continue;
    // A recording hashes the completed step just before the simulation increments its clock.
    const nextTick = engine.tick;
    try {
      engine.tick = tick;
      const hash = engine.computeStateHash();
      while (checkpoints[verified]?.tick === tick) {
        expect(hash, 'stateHash at tick ' + tick).toBe(checkpoints[verified]!.stateHash);
        verified++;
      }
    } finally {
      engine.tick = nextTick;
    }
  }
  expect(verified).toBe(checkpoints.length);
});
`;
  await mkdir(dirname(output), { recursive: true });
  await writeFile(output, source, { encoding: 'utf8', flag: 'wx' });
}
