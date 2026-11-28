export const checkpoint = 13_000;
export const tps = 20;
export const viewport = { width: 1920, height: 1009, deviceScaleFactor: 1 };
export const civs = [
  'aegis_kingdom', 'ironforge_guild', 'aurelian_empire',
  'solaris_dominion', 'xuanyao_dynasty', 'crescent_sultanate',
];

// Keep seat 0 controllable until the recorded tick-zero handoff. The other
// five seats must set isAI, which is independent of specifying a difficulty.
export const opening = {
  type: 'init', seed: 1000, templateId: 'blackwood_pass', mapSize: 96,
  playerCivId: civs[0], enemyCivId: civs[1], matchFormat: 'ffa6', aiDifficulty: 'grandmaster',
  spawnLayout: 'together', maxPopulationCap: 200, victoryMode: 'standard', diplomacyLocked: false,
  startingAge: 'dark', startingResourcesMode: 'standard', revealMode: 'normal', treatyMinutes: 0, seasonsEnabled: false,
  players: civs.map((civId, playerId) => ({
    playerId, civId, colorIndex: playerId, team: playerId, name: civId,
    isAI: playerId !== 0, aiDifficulty: 'grandmaster',
  })),
};
export const replayCommands = [{
  tick: 0,
  command: { type: 'set_player_autopilot', playerId: 0, enabled: true, mode: 'full', difficulty: 'grandmaster' },
}];

export function schedule(targets, runs, alternate) {
  return alternate
    ? Array.from({ length: runs }, (_, i) => targets.map(target => ({ ...target, run: i + 1 }))).flat()
    : targets.flatMap(target => Array.from({ length: runs }, (_, i) => ({ ...target, run: i + 1 })));
}

export function checkHashes(hashes, actual) {
  let compared = 0;
  for (const [tick, hash] of actual) {
    if (!hashes.has(tick)) continue;
    if (hashes.get(tick) !== hash) {
      throw new Error(`stateHash diverged at tick ${tick}: expected ${hashes.get(tick)}, got ${hash}`);
    }
    compared++;
  }
  if (!hashes.has(checkpoint) || !actual.some(([tick]) => tick === checkpoint)) {
    throw new Error(`Both runs must present checkpoint ${checkpoint}`);
  }
  if (compared < 2) throw new Error('The live windows have no shared simulation tick beyond the checkpoint');
  return compared;
}
