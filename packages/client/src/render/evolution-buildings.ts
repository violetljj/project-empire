import type { ArchStyleId, EntityDef } from '@empire/contracts';
import type { Ink, Stamp } from './evolution-kits.js';

export type BuildingFamily = 'building' | 'tower' | 'farm' | 'wall' | 'gate' | 'wonder';
type Stonework = Record<'stone' | 'marble' | 'bronze' | 'gold', number>;

const limestone: Stonework = { stone: 0xa99c85, marble: 0xe0cfac, bronze: 0x98663c, gold: 0xf0bf62 };
export const BUILDING_PALETTES: Record<ArchStyleId, Stonework> = {
  generic: limestone,
  west_europe: limestone,
  east_asia:     { stone: 0x918e7c, marble: 0xc2d1ba, bronze: 0x559282, gold: 0xe8b65c },
  steppe_nomad:  { stone: 0x998e78, marble: 0xdac6a5, bronze: 0xa76d40, gold: 0xe6ab52 },
  desert_oasis:  { stone: 0xc39a69, marble: 0xf2dab0, bronze: 0xaf7c45, gold: 0xf6c665 },
  nordic_viking: { stone: 0x8a9290, marble: 0xc4caca, bronze: 0x967957, gold: 0xd0a664 },
  byzantine_med: { stone: 0xaa897b, marble: 0xf1d9c6, bronze: 0xae7550, gold: 0xf6c971 },
  meso_sun:      { stone: 0x9a9c7f, marble: 0xe1cfac, bronze: 0x548e79, gold: 0xe9b94e },
  ironforge_guild: { stone: 0x5d626a, marble: 0xc9c0b2, bronze: 0xb67b3c, gold: 0xebb954 },
};

export function buildingFamily(def: EntityDef): BuildingFamily {
  const tags = def.tags;
  if (def.footprint.isGate || tags.includes('gate')) return 'gate';
  if (tags.includes('wall')) return 'wall';
  if (def.resourceNode?.isFarm || tags.includes('farm')) return 'farm';
  if (tags.includes('wonder')) return 'wonder';
  if (tags.includes('tower') || tags.includes('outpost') || (def.footprint.tilesX ?? 2) <= 1) return 'tower';
  return 'building';
}

function cornerStones(put: Stamp, tier: number, tower: boolean): void {
  const corner = tower ? .31 : .38;
  for (const x of [-corner, corner]) for (const z of [-corner, corner]) {
    // Alternate the long face of each stone course at the return of the wall.
    put('box', 'stone', x, .032, z, .135, .063, .09);
    put('box', 'stone', x, .085, z, .09, .046, .12);
    if (tier >= 2) {
      put('box', 'marble', x, .123, z, .13, .035, .14);
      put('box', 'marble', x, .016, z, .16, .033, .15);
    }
    if (tier === 3) {
      put('box', 'stone', x, .159, z, .101, .047, .105);
      put('box', 'marble', x, .196, z, .148, .035, .146);
    }
  }
}

function entrance(put: Stamp, tier: number, tower: boolean, style: ArchStyleId): void {
  const side = tower ? .20 : .295;
  const width = (tier === 3 ? .19 : .145) * (tower ? 1.14 : 1);
  const top = (tower ? .54 : .46) + (tier > 1 ? .105 : 0);
  const drop = tier === 3 ? .305 : tier === 2 ? .255 : .19;
  const z = .408;
  const gilded = tier === 3;

  // Each banner and lantern shares one footed standard. This also seats them
  // on open-sided lumber yards and keeps the doorway between standards clear.
  for (const sign of tier === 1 ? [1] : [-1, 1]) {
    const x = sign * side;
    put('box', 'stone', x, .052, z, .083, .105, .085);
    put('shaft', 'bronze', x, top * .50, z, .022, top, .022);
    put('box', 'bronze', x, top, z, width * 1.20, .019, .030);
    if (gilded) {
      put('banner', 'gold', x, top, z + .010, width * 1.14, drop * 1.09, .013);
    }
    put('banner', 'team', x, top - .003, z + .023, width, drop, .011);
    if (gilded) {
      if (style === 'generic' || style === 'west_europe' || style === 'byzantine_med') {
        put('eagle', 'gold', x, top - drop * .37, z + .032, width * .63, drop * .33, .004);
      } else {
        // An open lozenge leaves the player's cloth colour visible in the centre.
        for (const dir of [-1, 1]) {
          put('box', 'gold', x + dir * width * .103, top - drop * .31, z + .032,
            .010, width * .38, .004, 'body', -dir * .67);
          put('box', 'gold', x + dir * width * .103, top - drop * .31 - width * .29, z + .032,
            .010, width * .38, .004, 'body', dir * .67);
        }
      }
    }
    if (tier < 2 || (tier === 2 && sign < 0)) continue;
    const lx = x - sign * (width * .70);
    put('box', 'bronze', (x + lx) * .5, top - .032, z, Math.abs(x - lx) + .014, .012, .022);
    put('shaft', 'bronze', lx, top - .057, z, .010, .05, .010);
    put('spire', 'bronze', lx, top - .087, z, .067, .041, .067);
    put('shaft', 'lamp', lx, top - .124, z, .044, .047, .044);
    put('shaft', 'bronze', lx, top - .150, z, .051, .009, .051);
  }
}

function roofCrown(put: Stamp, tier: number, tower: boolean, style: ArchStyleId): void {
  const w = tower ? 1.55 : 1;
  const ink: Ink = tier === 3 ? 'gold' : 'bronze';
  // The lowest ring passes through the picked ridge; the other pieces stack on it.
  put('shaft', 'bronze', 0, .010, 0, w * .080, .033, w * .080, 'roof');
  if (tier === 1) {
    put('spire', 'bronze', 0, .057, 0, w * .055, .077, w * .055, 'roof');
    return;
  }
  put('spire', 'bronze', 0, .039, 0, w * .091, .063, w * .091, 'roof');
  put('shaft', ink, 0, .080, 0, w * .018, .11, w * .018, 'roof');
  put('orb', 'bronze', 0, .093, 0, w * .081, .058, w * .081, 'roof');
  if (tier === 2) return;
  put('shaft', 'gold', 0, .132, 0, w * .049, .018, w * .049, 'roof');
  switch (style) {
    case 'east_asia':
      for (const [y, radius] of [[.151, .096], [.181, .066]] as const) {
        put('spire', 'bronze', 0, y, 0, radius*w, .039, radius*w, 'roof');
        put('shaft', 'gold', 0, y - .014, 0, radius*w, .009, radius*w, 'roof');
      }
      put('orb', 'gold', 0, .207, 0, w*.035, .038, w*.035, 'roof');
      break;
    case 'steppe_nomad':
      put('box', 'gold', 0, .146, 0, w*.139, .014, w*.016, 'roof');
      for (const side of [-1, 1]) put('banner', 'team', side*w*.055, .140, 0, w*.033, .061, w*.011, 'roof');
      put('spire', 'gold', 0, .170, 0, w*.033, .062, w*.033, 'roof');
      break;
    case 'desert_oasis':
      put('orb', 'gold', 0, .155, 0, w*.059, .055, w*.059, 'roof');
      put('orb', 'bronze', 0, .188, 0, w*.030, .026, w*.030, 'roof');
      put('spire', 'gold', 0, .215, 0, w*.024, .047, w*.024, 'roof');
      break;
    case 'nordic_viking':
      for (const side of [-1, 1]) {
        put('box', 'bronze', side*w*.026, .158, 0, w*.018, .100, w*.023, 'roof', -side*.76);
        put('spire', 'gold', side*w*.059, .202, 0, w*.021, .048, w*.025, 'roof', side*.22);
      }
      break;
    case 'byzantine_med':
      put('shaft', 'gold', 0, .178, 0, w*.016, .092, w*.016, 'roof');
      put('box', 'gold', 0, .190, 0, w*.082, .015, w*.016, 'roof');
      put('box', 'gold', 0, .209, 0, w*.045, .009, w*.012, 'roof');
      break;
    case 'meso_sun':
      put('box', 'bronze', 0, .146, 0, w*.117, .020, w*.047, 'roof');
      for (const n of [-2, -1, 0, 1, 2]) {
        put('orb', n % 2 ? 'bronze' : 'gold', n*w*.025, .177 - Math.abs(n)*.008, 0,
          w*.026, .073, w*.016, 'roof', -n*.27);
      }
      put('orb', 'gold', 0, .163, w*.012, w*.075, .066, w*.018, 'roof');
      break;
    case 'ironforge_guild':
      put('shaft', 'iron', 0, .168, 0, w*.052, .086, w*.052, 'roof');
      put('box', 'bronze', 0, .186, 0, w*.096, .022, w*.096, 'roof');
      put('orb', 'gold', 0, .218, 0, w*.044, .042, w*.044, 'roof');
      break;
    default:
      put('spire', 'gold', 0, .161, 0, w*.046, .057, w*.046, 'roof');
      put('eagle', 'gold', 0, .195, 0, w*.153, .096, w*.019, 'roof');
  }
}

function fieldMarker(put: Stamp, tier: number): void {
  // Field margins stay low and open. These markers follow the field's existing
  // slope and remain outside the crop rows, including when a plot is harvested.
  for (const x of [-.459, .459]) {
    put('box', 'stone', x, .18, .458, .029, .36, .031);
    put('box', 'stone', x, .366, .458, .038, .040, .039);
    if (tier >= 2) put('box', 'iron', x, .302, .458, .033, .041, .035);
  }
  if (tier === 3) {
    put('shaft', 'gold', .459, .505, .458, .005, .25, .005);
    for (const side of [-1, 1]) for (let row = 0; row < 3; row++) {
      put('orb', 'gold', .459 + side * .006, .464 + row * .055, .458,
        .008, .081, .009, 'body', -side * .10);
    }
  }
}

function pierCaps(put: Stamp, tier: number, gate: boolean): void {
  // In both authored gate GLBs the moving leaves hang between x = ±.32.
  // Fixed dressings sit on the outer piers, wholly outside that opening.
  const side = gate ? .415 : .365;
  const bottom = gate ? .58 : .50;
  const z = .32;
  for (const x of [-side, side]) {
    put('box', 'stone', x, .5 * bottom, z, .130, bottom, .356);
    put('box', 'bronze', x, bottom, z, .142, .040, .389);
    if (tier >= 2) {
      put('box', 'marble', x, bottom + .052, z, .157, .062, .433);
      put('box', 'bronze', x, bottom + .093, z, .128, .026, .371);
    }
    if (tier === 3) {
      put('spire', 'gold', x, bottom + .152, z, .096, .103, .304);
      if (gate) put('banner', 'team', x, bottom - .024, .508, .104, .200, .012);
    }
  }
}

export function stampBuilding(put: Stamp, family: BuildingFamily, tier: number, style: ArchStyleId): void {
  if (tier < 1) return;
  if (family === 'farm') return fieldMarker(put, tier);
  if (family === 'wall' || family === 'gate') return pierCaps(put, tier, family === 'gate');
  if (family === 'wonder') {
    cornerStones(put, tier, false);
    // Leave the wonder's authored, culture-specific roof silhouette intact.
    put('shaft', tier === 3 ? 'gold' : 'bronze', 0, .008, 0, .057, .021, .057, 'roof');
    if (tier >= 2) put('orb', 'bronze', 0, .031, 0, .044, .041, .044, 'roof');
    if (tier === 3) put('spire', 'gold', 0, .070, 0, .029, .060, .029, 'roof');
    return;
  }
  const tower = family === 'tower';
  cornerStones(put, tier, tower);
  entrance(put, tier, tower, style);
  roofCrown(put, tier, tower, style);
}
