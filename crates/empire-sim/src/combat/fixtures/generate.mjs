import { readFileSync, writeFileSync } from 'node:fs';
import { readyToFire, holdSiegePosition } from '../../../../../packages/sim/dist/systems/siege-deployment.js';

const root = new URL('../../../../../', import.meta.url);
const combat = new URL('packages/sim/dist/systems/combat.js', root);
// The reference helpers are private in the runtime. Expose them in this fixture process.
const source = readFileSync(combat, 'utf8').replace(/from '([^']+)'/g, (_match, specifier) => {
  const url = specifier.startsWith('@empire/')
    ? new URL(`packages/${specifier.slice(8)}/dist/index.js`, root)
    : new URL(specifier, combat);
  return `from '${url.href}'`;
});
const { armorClassDamage, attackDamage, veteranHitPoints } = await import(
  `data:text/javascript;base64,${Buffer.from(`${source}\nexport { armorClassDamage, attackDamage };`).toString('base64')}`
);

const channels = ['melee', 'pierce', 'fire', 'building', 'cavalry', 'unit', 'infantry'];
let rng = 0x232a8;
function int(n) {
  rng = (Math.imul(rng, 1664525) + 1013904223) >>> 0;
  return (rng >>> 10) % n;
}
function profile(range, offset = 0) {
  return Object.fromEntries(channels.filter(() => int(3)).map(key => [key, int(range) - offset]));
}
const damage = Array.from({ length: 128 }, () => {
  const attack = profile(28), armor = profile(11, 2);
  const source = int(4), target = int(4), melee = int(7) - 2, pierce = int(7) - 2, crew = int(3) * 20;
  const rank = int(4), buff = int(36) - 10, hp = int(201);
  return { attack, armor, source, target, melee, pierce, crew, rank, buff, hp,
    result: armorClassDamage(attack, armor, source, target, melee, pierce, crew),
    attackResult: attackDamage(attack, rank, buff), hpResult: veteranHitPoints(hp, rank) };
});
const siegeEntity = {};
const siege = [];
for (let tick = 0; tick < 145; tick++) {
  const wantsMove = (tick >= 31 && tick <= 47) || (tick >= 58 && tick <= 76) || tick >= 112;
  const fires = tick % 7 !== 0 && !wantsMove;
  const ready = fires && readyToFire(siegeEntity, tick);
  const held = siegeEntity.siegeDeployment ? holdSiegePosition(siegeEntity, tick, wantsMove) : false;
  siege.push({ tick, wantsMove, fires, ready, held, state: siegeEntity.siegeDeployment ?? null,
    transition: siegeEntity.siegeTransitionTick ?? null });
}

writeFileSync(new URL('pure.json', import.meta.url), `${JSON.stringify({ damage, siege })}\n`);
