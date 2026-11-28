import type { MapGeneratorConfig, PlayerStartSlot } from '@empire/contracts';
import { cosDegMilli, sinDegMilli, type SeededRng } from '@empire/math';

export function needsForestBanks(width: number, height: number, seats: number): boolean {
  return seats >= 5 && width * height < seats * 512;
}

function opposingBanks(config: MapGeneratorConfig, rng: SeededRng, forest = false): PlayerStartSlot[] {
  const { width, height, playerCount } = config;
  // Forest villages use the west and east margins: even the southernmost
  // villager exits remain on the map while the central north–south strip is wild.
  const rhine = config.templateId === 'rhine_castles';
  const vertical = forest || rhine || height >= width;
  const across = vertical ? width : height;
  const along = vertical ? height : width;
  const bank = forest ? 3 : Math.floor(across / 5) + rng.nextInt(-1, 1);
  const flipped = rng.nextInt(0, 1);
  const slots: PlayerStartSlot[] = [];
  const firstBankCount = Math.ceil(playerCount / 2);
  const margin = forest ? 4 : 6;
  const drift = rng.nextInt(-Math.floor(along / (playerCount * 12)), Math.floor(along / (playerCount * 12)));
  for (let i = 0; i < playerCount; i++) {
    // Headless callers use slot indices directly. Default team rosters put allies
    // in consecutive seats; in FFA the same two banks differ by at most one town.
    const half = Number(i >= firstBankCount);
    const rank = half ? i - firstBankCount : i;
    const side = half ^ flipped;
    const count = half ? playerCount - firstBankCount : firstBankCount;
    const room = along - 1 - 2 * margin;
    // Prefer disjoint six-tile home clearings. On a tiny custom map reserve
    // an equal share of the available frontage for each remaining neighbour.
    const gap = count > 1 ? Math.min(13, Math.floor(room / (count - 1))) : 0;
    const middle = forest && count > 1 ? margin + Math.round(rank * room / (count - 1)) :
      Math.floor((2 * rank + 1) * along / (2 * count)) + drift;
    let v = Math.max(margin + rank * gap, Math.min(along - 1 - margin - (count - 1 - rank) * gap, middle));
    if (half) v = along - 1 - v;
    const baseline = side ? across - 1 - bank : bank;
    // Follow the slant of the Rhine, keeping room on the outer bank for the village.
    const u = rhine ? Math.max(7, Math.min(across - 8, baseline +
      Math.trunc(31 * (2 * v + 1 - along) * across / (100 * along)))) : baseline;
    slots.push({ playerIndex: i, tileX: vertical ? u : v, tileY: vertical ? v : u });
  }
  return slots;
}

/** Space seats around the outer valleys, leaving both the summit and caravan gates neutral. */
function valleyRing(config: MapGeneratorConfig, rng: SeededRng): PlayerStartSlot[] {
  const { width, height, playerCount } = config;
  const insetX = Math.max(7, Math.floor(width / 9));
  const insetY = Math.max(7, Math.floor(height / 9));
  // The bays cut diagonally between headlands; the older two- and four-seat maps open in corner valleys.
  const angle = (config.templateId === 'highland_fjords' ? 20 : 43) + rng.nextInt(-5, 5) + 90 * rng.nextInt(0, 3);
  const slots: PlayerStartSlot[] = [];
  for (let i = 0; i < playerCount; i++) {
    const opposite = playerCount % 2 === 0 && i >= playerCount / 2 ? slots[i - playerCount / 2] : undefined;
    const bearing = (angle + Math.trunc(i * 360 / playerCount)) % 360;
    slots.push({ playerIndex: i,
      tileX: opposite ? width - 1 - opposite.tileX : Math.floor(((width - 1) * 1000 + (width - 1 - 2 * insetX) * cosDegMilli(bearing)) / 2000),
      tileY: opposite ? height - 1 - opposite.tileY : Math.floor(((height - 1) * 1000 + (height - 1 - 2 * insetY) * sinDegMilli(bearing)) / 2000),
    });
  }
  return slots;
}

/** Equal arc lengths on a seeded rectangular ring, with antipodal pairs for even seat counts. */
export function startingSlots(config: MapGeneratorConfig, rng: SeededRng): PlayerStartSlot[] {
  if (config.templateId === 'twin_rivers' || config.templateId === 'rhine_castles') return opposingBanks(config, rng);
  if (config.templateId === 'black_forest_maze' && needsForestBanks(config.width, config.height, config.playerCount)) {
    return opposingBanks(config, rng, true);
  }
  if (['silk_road_oasis', 'frostspine_highlands', 'imperial_crown', 'highland_fjords'].includes(config.templateId)) {
    return valleyRing(config, rng);
  }
  const { width, height, playerCount } = config;
  // Rim villages leave the interior beyond wolf range even with eight TCs at 80².
  const inset = config.templateId === 'black_forest_maze' && width * height <= 96 ** 2 ? 10 : 6;
  // Leave a navigable sea lane beyond each fjord harbour, even on a 64-tile map.
  const margin = config.templateId === 'valhalla_fjord' ? 12 : 6;
  const mx = Math.max(margin, Math.min(24, Math.floor(width / inset)));
  const my = Math.max(margin, Math.min(24, Math.floor(height / inset)));
  const w = width - 1 - 2 * mx;
  const h = height - 1 - 2 * my;
  const perimeter = 2 * (w + h);
  // Small fjords need opposing headlands for the mirrored harbours and ridge
  // treasures. For odd rosters one berth on that symmetric ring stays neutral.
  const ringSeats = config.templateId === 'valhalla_fjord' && width * height < playerCount * 384
    ? playerCount + playerCount % 2 : playerCount;
  const start = rng.nextInt(0, perimeter - 1);
  const direction = rng.nextInt(0, 1) ? 1 : -1;
  let best: PlayerStartSlot[] = [];
  let bestSpacing = -1;
  // Crossing a corner shortens Euclidean distance despite equal arc lengths.
  // Select the most evenly separated rotation in a small seeded set.
  for (let phase = 0; phase < 12; phase++) {
    const slots: PlayerStartSlot[] = [];
    let spacing = Number.MAX_SAFE_INTEGER;
    for (let i = 0; i < ringSeats; i++) {
      const arc = Math.floor(i * perimeter / ringSeats);
      const t = (start + Math.floor(phase * perimeter / (12 * ringSeats)) + direction * arc + perimeter) % perimeter;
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
    if (spacing > bestSpacing) { bestSpacing = spacing; best = slots.slice(0, playerCount); }
  }
  return best;
}
