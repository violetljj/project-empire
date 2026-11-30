import { writeFileSync } from 'node:fs';
import { StateHasher } from '../../../../../packages/math/dist/index.js';
import { FogOfWarSystem, VersionedDiplomacy } from '../../../../../packages/sim/dist/systems/fog.js';

const width = 40;
const height = 31;
const scout = (id, ownerId, x, y, radius) => ({ id, ownerId, tileX: x, tileY: y, radius });
const digest = values => {
  const h = new StateHasher();
  for (const value of values) h.writeInt(value);
  return h.digest();
};

function fixture(mode, stress = false) {
  const players = [0, 1, 2, 3, 4, 5].map(playerId => ({
    playerId, team: Math.floor(playerId / 2), defeated: false, diplomacy: new VersionedDiplomacy(), resolvedDefs: new Map(),
  }));
  const definitions = new Map([1, 2, 3, 4].map(radius => [`radius${radius}`, { visionRadiusTiles: radius }]));
  const registry = { entities: definitions };
  const byId = new Map(players.map(p => [p.playerId, p]));
  const system = new FogOfWarSystem(width, height, players);
  system.setInitialReveal(mode);
  const seed = [scout(1, 0, 2, 2, 2), scout(2, 1, 11, 5, 3), scout(3, 2, 29, 27, 3),
    scout(4, 3, 20, 12, 4), scout(5, 4, 37, 7, 3), scout(6, 5, 0, 0, 2)];
  const ally = (a, b) => {
    byId.get(a).diplomacy.set(b, 'ally');
    byId.get(b).diplomacy.set(a, 'ally');
  };
  const changes = [
    () => {},
    () => { ally(1, 2); ally(3, 4); },
    () => { ally(0, 1); ally(2, 3); },
    () => { byId.get(1).diplomacy.set(0, 'enemy'); },
    () => { byId.get(1).defeated = true; },
    () => { byId.get(3).defeated = true; ally(0, 4); },
    () => {},
  ];

  const frames = changes.map((change, tick) => {
    change();
    let sources = seed.map(source => ({ ...source, tileX: (source.tileX + tick * source.id) % width }));
    if (stress) {
      for (let i = 0; i < 270; i++) {
        sources.push(scout(i + 10, i % players.length, (i * 11 + tick) % width, (i * 17 + tick * 3) % height, i % 4 + 1));
      }
    }
    if (tick === 4) sources[4] = { ...sources[4], ownerId: 2 };
    if (tick === 6) sources.length = 0;
    sources = sources.filter(source => !byId.get(source.ownerId).defeated);
    const entities = sources.map(source => ({
      id: source.id, ownerId: source.ownerId, x: 1000 * source.tileX + 500, y: 1000 * source.tileY + 500,
      z: 0, action: 'idle', defId: `radius${source.radius}`,
    }));
    system.update(entities, byId, registry);
    const seats = players.map(p => ({ id: p.playerId, team: p.team, defeated: p.defeated,
      mutualAllies: players.filter(other => p.diplomacy.get(other.playerId) === 'ally' &&
        other.diplomacy.get(p.playerId) === 'ally').map(other => other.playerId) }));
    const grid = players.map(p => digest(system.getPlayerGrid(p.playerId)));
    const explored = players.map(p => digest(system.getPlayerExploredTiles(p.playerId)));
    const teams = [0, 1, 2].map(team => digest(system.getTeamGrid(team)));
    return { seats, sources, grid, explored, teams };
  });
  return { width, height, mode, frames };
}

const fixtures = [fixture('normal'), fixture('explored'), fixture('visible'), fixture('normal', true)];
writeFileSync(new URL('fog.json', import.meta.url), JSON.stringify(fixtures) + '\n');
