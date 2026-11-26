import type { MapGeneratorConfig, PlayerStartSlot } from '@empire/contracts';
import type { SeededRng } from '@empire/math';

function riverBanks(config: MapGeneratorConfig, rng: SeededRng): PlayerStartSlot[] {
  const { width, height, playerCount } = config;
  const vertical = height >= width;
  const across = Math.min(width, height);
  const along = Math.max(width, height);
  const bank = Math.floor(across / 5) + rng.nextInt(-1, 1);
  const flipped = rng.nextInt(0, 1);
  const slots: PlayerStartSlot[] = [];
  const drift = rng.nextInt(-Math.floor(along / (playerCount * 12)), Math.floor(along / (playerCount * 12)));
  for (let i = 0; i < playerCount; i++) {
    const half = i % 2;
    const side = half ^ flipped;
    const count = half ? Math.floor(playerCount / 2) : Math.ceil(playerCount / 2);
    let v = Math.floor((2 * Math.floor(i / 2) + 1) * along / (2 * count)) + drift;
    v = Math.max(6, Math.min(along - 7, v));
    if (half) v = along - 1 - v;
    const u = side ? across - 1 - bank : bank;
    slots.push({ playerIndex: i, tileX: vertical ? u : v, tileY: vertical ? v : u });
  }
  return slots;
}

/** Equal arc lengths on a seeded rectangular ring, with antipodal pairs for even seat counts. */
export function startingSlots(config: MapGeneratorConfig, rng: SeededRng): PlayerStartSlot[] {
  if (config.templateId === 'twin_rivers') return riverBanks(config, rng);
  const { width, height, playerCount } = config;
  if ((config.templateId === 'silk_road_oasis' || config.templateId === 'frostspine_highlands')
    && (playerCount === 2 || playerCount === 4)) {
    // Corner valleys leave both caravan termini and all four mountain approaches neutral.
    const x = Math.floor(width / 5) + rng.nextInt(-1, 1);
    const y = Math.floor(height / 5) + rng.nextInt(-1, 1);
    const first = rng.nextInt(0, 3);
    return [0, 3, 1, 2].slice(0, playerCount).map((corner, playerIndex) => ({
      playerIndex,
      tileX: (corner ^ first) & 1 ? width - 1 - x : x,
      tileY: (corner ^ first) & 2 ? height - 1 - y : y,
    }));
  }
  const mx = Math.max(6, Math.min(24, Math.floor(width / 6)));
  const my = Math.max(6, Math.min(24, Math.floor(height / 6)));
  const w = width - 1 - 2 * mx;
  const h = height - 1 - 2 * my;
  const perimeter = 2 * (w + h);
  const start = rng.nextInt(0, perimeter - 1);
  const direction = rng.nextInt(0, 1) ? 1 : -1;
  let best: PlayerStartSlot[] = [];
  let bestSpacing = -1;
  // Crossing a corner shortens Euclidean distance despite equal arc lengths.
  // Select the most evenly separated rotation in a small seeded set.
  for (let phase = 0; phase < 12; phase++) {
    const slots: PlayerStartSlot[] = [];
    let spacing = Number.MAX_SAFE_INTEGER;
    for (let i = 0; i < playerCount; i++) {
      const arc = Math.floor(i * perimeter / playerCount);
      const t = (start + Math.floor(phase * perimeter / (12 * playerCount)) + direction * arc + perimeter) % perimeter;
      let x: number;
      let y: number;
      if (t < w) { x = t; y = 0; }
      else if (t < w + h) { x = w; y = t - w; }
      else if (t < 2 * w + h) { x = 2 * w + h - t; y = h; }
      else { x = 0; y = perimeter - t; }
      const slot = { playerIndex: i, tileX: mx + x, tileY: my + y };
      for (const other of slots) spacing = Math.min(spacing, (slot.tileX - other.tileX) ** 2 + (slot.tileY - other.tileY) ** 2);
      slots.push(slot);
    }
    if (spacing > bestSpacing) { bestSpacing = spacing; best = slots; }
  }
  return best;
}
