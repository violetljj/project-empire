// Compile authoring controls to the existing skeleton contract. Never
// move entities after the economy and movement floor have certified them.
import { BASE_MAP_SKELETONS } from '../skeletons.mjs';
const { MapSkeletonDefSchema } = await import('../../../packages/contracts/dist/skeleton.js');

const base = BASE_MAP_SKELETONS.find((s) => s.id === 'blackwood_pass');
const kinds = {
  gold: ['extra_gold', 'gold_mine'],
  stone: ['stone', 'stone_mine'],
  deer: ['hunt', 'deer'],
  // Berries need the level growing plot (including a one-cell collar)
  // supplied by the generator's oasis site, not just a treeless pasture.
  berries: ['oasis', 'berry_bush'],
};
const zones = {
  basin: [
    [46, 55],
    [40, 53],
    [54, 40],
    [35, 57],
    [58, 35],
    [43, 48],
  ],
  wing: [
    [27, 63],
    [63, 27],
    [15, 57],
    [57, 15],
    [35, 64],
    [64, 35],
    [8, 69],
    [69, 8],
  ],
  home: [
    [32, 19],
    [19, 32],
    [6, 37],
    [37, 6],
    [26, 26],
    [13, 41],
    [41, 13],
  ],
};
const distance = ([x, y], [u, v]) =>
  Math.min((x - u) ** 2 + (y - v) ** 2, (x + u - 100) ** 2 + (y + v - 100) ** 2);

function integer(value, min, max) {
  if (!Number.isSafeInteger(value) || value < min || value > max) throw Error(`参数范围：${min} – ${max}`);
  return value;
}

function survey(skeleton, recipe) {
  // The protected opening economy and the territorial market are separate
  // grants. Only replace the corresponding wild lots, not the other rolls.
  skeleton.sites = skeleton.sites.filter((s) => !['centre_gold', 'deep_gold', 'deer_glades'].includes(s.id));
  const occupied = [
    [50, 50],
    [39, 39],
    [7, 55],
    [13, 51],
    ...(recipe.seats === 2
      ? [[17, 17]]
      : [
          [12, 33],
          [33, 12],
        ]),
  ];
  const all = Object.values(zones).flat();
  const lots = [];
  for (const [id, [kind, defId]] of Object.entries(kinds)) {
    const { amount, group, region } = recipe[id];
    integer(amount, 0, 12);
    integer(group, 1, 6);
    if (region !== 'scatter' && !Object.hasOwn(zones, region)) throw Error('未知分布');
    let index = 0;
    for (let left = amount; left > 0; left -= group) {
      const count = Math.min(group, left);
      // Reserve a primary site in each requested zone before filling
      // secondary claims. Neighbouring zones take overflow, never lower the count.
      lots.push({ id, kind, defId, index: index++, count, region });
    }
  }
  const pinned = (lot) => recipe.pins?.[lot.id + '_' + lot.index];
  lots.sort((a, b) => Number(!!pinned(b)) - Number(!!pinned(a)) || a.index - b.index);
  for (const { id, kind, defId, index, count, region } of lots) {
    const pin = pinned({ id, index });
    const available = all.filter((p) => occupied.every((q) => distance(p, q) >= 25));
    if (!pin && !available.length) throw Error('矿点和猎场过密，请增大每簇数量或减少总量。');
    const score = (p) =>
      region === 'scatter'
        ? -Math.min(...occupied.map((q) => distance(p, q)))
        : Math.min(...zones[region].map((q, i) => distance(p, q) + i * 4));
    const [x, y] = pin
      ? [integer(pin[0], 4, 96), integer(pin[1], 4, 96)]
      : available.sort((a, b) => score(a) - score(b))[0];
    if (occupied.some((q) => distance([x, y], q) < 25)) throw Error('资源簇离另一落点、出生地或关口太近。');
    occupied.push([x, y]);
    skeleton.sites.push({
      id: `lot_${id}_${index}`,
      kind,
      candidates: [{ x: x / 100, y: y / 100 }],
      // Routes have priority; leave room for the full grant alongside a
      // four-tile trail, even for a small cluster on the survey line.
      radiusTiles: kind === 'hunt' ? 3 : 4,
      contents: [{ defId, count: { min: count, max: count } }],
    });
  }
}

export function compileRecipe(recipe) {
  const { seed, seats, competitive, forest, pass, range, trail, custom } = recipe;
  integer(seed, -2147483648, 2147483647);
  if (![2, 4].includes(seats) || typeof competitive !== 'boolean' || typeof custom !== 'boolean')
    throw Error('对局参数不合法');
  const skeleton = structuredClone(base);
  skeleton.forestCover = integer(forest, 0, 100);
  for (const line of skeleton.lines) {
    if (line.kind === 'ridge') {
      line.widthTiles = integer(range, 3, 6);
      line.gaps[0].widthTiles = integer(pass, 4, 8);
    }
    if (line.kind === 'trail') line.widthTiles = integer(trail, 2, 4);
  }
  if (custom) survey(skeleton, recipe);
  return {
    skeleton: MapSkeletonDefSchema.parse(skeleton),
    seats,
    competitive,
    desktop: true,
    from: seed,
    to: seed,
    document: true,
  };
}
