import type { EntityDef } from '@empire/contracts';

export type UnitFamily = 'infantry' | 'spear' | 'ranged' | 'gunpowder' | 'cavalry' | 'siege' | 'villager' | 'cart' | 'support';
export type Socket = 'body' | 'roof' | 'head' | 'back' | 'left' | 'right' | 'hand' | 'horseHead' | 'saddle' | 'waist';
export type Ink = 'stone' | 'marble' | 'bronze' | 'steel' | 'gold' | 'iron' | 'lamp' | 'team' | 'leather';
export type Shape = 'box' | 'orb' | 'spire' | 'shaft' | 'banner' | 'pennant' | 'cape' | 'eagle';
export type Stamp = (shape: Shape, ink: Ink, x: number, y: number, z: number,
  width: number, height: number, depth: number, socket?: Socket, tilt?: number) => void;

export function unitFamily(def: EntityDef): UnitFamily | undefined {
  if (def.kind !== 'unit') return;
  const tags = def.tags;
  if (tags.includes('trade')) return 'cart';
  if (tags.includes('villager')) return 'villager';
  if (tags.includes('siege')) return 'siege';
  if (tags.includes('gunpowder') && !tags.includes('ship')) return 'gunpowder';
  // Horse archers and camel lancers keep their mount's barding.
  if (tags.includes('cavalry') || tags.includes('camel')) return 'cavalry';
  if (tags.includes('ranged') || tags.includes('archer')) return 'ranged';
  if (tags.includes('anti_cavalry')) return 'spear';
  if (tags.includes('infantry') || tags.includes('military')) return 'infantry';
  if (tags.includes('monk') || tags.includes('hero') || tags.includes('support')) return 'support';
}

// Human socket measurements are in shoulder widths. Stamp paired pauldrons
// on the same upper-body socket so both halves share a single metal batch.
function pauldrons(put: Stamp, width: number, metal: Ink): void {
  for (const side of [-1, 1]) {
    put('orb', metal, side * .49, -.06, .32, width, width * .56, width * .95, 'back', side * .21);
  }
}

function mantle(put: Stamp, width: number, length: number, edged: boolean): void {
  if (edged) put('cape', 'gold', 0, .008, -.033, width * 1.07, length * 1.06, .044, 'back');
  put('cape', 'team', 0, 0, -.012, width, length, .048, 'back');
}

function infantry(put: Stamp, tier: number): void {
  pauldrons(put, tier === 1 ? .50 : .68, 'steel');
  put('shaft', 'steel', 0, -.12, 0, .78, .11, .72, 'head');
  if (tier === 1) return;
  mantle(put, tier === 2 ? 1.03 : 1.34, tier === 2 ? .87 : 1.32, tier === 3);
  put('orb', 'team', 0, .16, -.08, .16, .40, .39, 'head', -.13);
  if (tier === 3) {
    put('shaft', 'gold', 0, -.10, 0, .80, .09, .74, 'head');
    for (const x of [-.26, 0, .26]) {
      put('spire', 'gold', x, .028, .20, .135, x === 0 ? .25 : .18, .10, 'head');
    }
    put('orb', 'gold', .16, -.04, .05, .25, .62, .56, 'hand');
    put('orb', 'steel', .22, -.04, .05, .22, .48, .42, 'hand');
  }
}

function spear(put: Stamp, tier: number): void {
  const metal = tier === 3 ? 'gold' : 'steel';
  put('shaft', metal, 0, -.09, .32, .92, .19, .73, 'back');
  put('shaft', 'steel', 0, -.13, .01, .33, .40, .35, 'hand', .13);
  if (tier === 1) return;
  put('box', 'team', .045, -.36, .66, .18, 1.03, .045, 'back', -.56);
  put('orb', 'steel', 0, .016, 0, .63, .32, .68, 'head');
  put('orb', 'team', 0, .306, -.076, .16, .56, .31, 'head', -.17);
  if (tier === 3) {
    pauldrons(put, .62, 'gold');
    put('shaft', 'gold', -.36, .43, -.12, .041, 1.52, .041, 'back');
    put('pennant', 'team', -.36, 1.08, -.13, .74, .50, .027, 'back');
    put('spire', 'gold', -.36, 1.24, -.12, .106, .19, .106, 'back');
  }
}

function ranged(put: Stamp, tier: number): void {
  put('orb', 'leather', 0, -.075, .04, .78, .30, .83, 'head');
  put('shaft', 'leather', .35, -.27, -.18, .23, .86, .24, 'back', -.30);
  put('box', 'leather', 0, -.34, .65, .15, 1.05, .054, 'back', .64);
  if (tier === 1) return;
  put('shaft', 'steel', 0, -.10, 0, .34, .39, .35, 'hand', .08);
  mantle(put, 1.03, tier === 3 ? .73 : .57, tier === 3);
  if (tier === 3) {
    put('spire', 'leather', 0, .095, 0, .67, .42, .67, 'head', -.12);
    put('shaft', 'gold', 0, -.055, .022, .78, .075, .76, 'head');
    put('orb', 'team', .29, .29, -.10, .105, .61, .22, 'head', -.47);
  }
}

function gunpowder(put: Stamp, tier: number): void {
  // The cross-belt sits on the chest; the flattened flask and stopper hang at the hip.
  put('box', 'leather', .02, -.32, .64, .16, 1.08, .07, 'back', -.59);
  put('orb', 'bronze', -.43, -.16, .20, .35, .43, .17, 'waist', -.22);
  put('shaft', 'leather', -.39, .054, .20, .11, .12, .10, 'waist', -.22);
  put('orb', 'steel', 0, -.062, .01, .77, .33, .78, 'head');
  if (tier === 1) return;
  put('shaft', 'steel', 0, -.11, .018, .87, .07, .83, 'head');
  for (let i = 0; i < 3; i++) {
    put('shaft', 'bronze', .12-i*.12, -.24-i*.16, .71, .091, .18, .092, 'back', -.15);
  }
  put('cape', 'team', .22, -.04, -.06, .80, tier === 3 ? .76 : .52, .045, 'back', .13);
  if (tier === 3) {
    put('box', 'gold', .16, -.12, .71, .18, .12, .045, 'back', -.59);
    put('orb', 'team', .24, .17, -.07, .13, .52, .24, 'head', -.37);
    put('orb', 'gold', .21, -.006, -.055, .14, .13, .14, 'head');
  }
}

function cavalry(put: Stamp, tier: number): void {
  const metal = tier === 3 ? 'gold' : 'steel';
  put('orb', metal, 0, -.04, 0, .56, .80, .175, 'horseHead');
  pauldrons(put, tier === 1 ? .47 : .60, 'steel');
  if (tier === 1) return;
  for (const side of [-1, 1]) {
    // Paired saddle skirts show from either flank; leave legs and reins free.
    put('box', 'team', side * .77, -.36, -.15, .065, .78, 1.50, 'saddle', side * .09);
    if (tier === 3) {
      put('box', 'gold', side * .81, -.73, -.15, .074, .092, 1.54, 'saddle');
    }
  }
  put('orb', 'team', 0, .20, -.10, .17, .53, .35, 'head', -.18);
  // A short lance standard on the weapon side also works with mounted bows.
  put('shaft', metal, -.11, .32, .15, .040, 1.5, .040, 'right');
  put('pennant', 'team', -.11, 1.00, .16, .78, .45, .027, 'right');
  if (tier === 3) {
    put('orb', 'gold', 0, -.52, 1.02, 1.37, .67, .38, 'saddle');
    put('eagle', 'gold', -.10, 1.17, .15, .40, .34, .044, 'right');
    mantle(put, 1.16, 1.12, true);
  }
}

function siege(put: Stamp, tier: number): void {
  for (const x of [-.35, .35]) for (const z of [-.26, .26]) {
    put('box', 'bronze', x, .33, z, .14, .16, .12);
    put('orb', 'steel', x * 1.13, .34, z, .065, .064, .069);
  }
  if (tier === 1) return;
  const metal = tier === 3 ? 'gold' : 'bronze';
  put('shaft', metal, -.31, .62, -.24, .035, .74, .035);
  put('spire', metal, -.31, 1.00, -.24, .065, .048, .062);
  if (tier === 2) {
    put('pennant', 'team', -.31, .96, -.24, .47, .22, .018);
  } else {
    put('banner', 'gold', -.31, .96, -.24, .37, .39, .022);
    put('banner', 'team', -.31, .945, -.223, .33, .35, .019);
    put('eagle', 'gold', -.31, .78, -.207, .23, .17, .016);
  }
}

function villager(put: Stamp, tier: number): void {
  // Wear the pouch at the hip so the labourer's existing tools and back load remain readable.
  put('shaft', 'leather', 0, 0, 0, .91, .135, .76, 'waist');
  put('box', 'leather', .40, -.12, .16, .28, .39, .31, 'waist', -.07);
  if (tier === 1) return;
  for (const x of [-.35, -.17]) {
    put('shaft', 'steel', x, -.03, .32, .082, .27, .085, 'waist', .09);
    put('orb', 'steel', x, .10, .32, .135, .074, .12, 'waist');
  }
  if (tier === 3) {
    put('box', 'team', .12, .36, .39, .22, 1.01, .063, 'waist', -.48);
    put('box', 'gold', .40, -.16, .327, .21, .105, .045, 'waist', -.07);
    put('orb', 'gold', .18, .49, .425, .20, .20, .070, 'waist');
  }
}

function cart(put: Stamp, tier: number): void {
  for (const side of [-1, 1]) {
    put('box', 'leather', side * .43, .14, -.045, .064, .085, .88);
    for (const z of [-.40, .33]) {
      put('box', 'bronze', side * .435, .095, z, .067, .16, .066);
    }
    if (tier < 2) continue;
    put('box', 'team', side * .49, .47, -.065, .041, .12, .64);
    for (const z of [-.31, -.09, .17]) {
      put('spire', 'gold', side * .502, .365, z, .045, .145, .045);
    }
  }
  if (tier === 3) {
    put('banner', 'gold', 0, .42, -.47, .50, .35, .028);
    put('banner', 'team', 0, .405, -.487, .43, .29, .018);
    put('eagle', 'gold', 0, .27, -.504, .27, .15, .018);
  }
}

function support(put: Stamp, tier: number): void {
  // Kings and monks already carry their own regalia. A stole leaves their staff and crown exposed.
  for (const side of [-1, 1]) {
    put('banner', 'team', side * .25, -.035, .64, .15, .72 + tier * .12, .025, 'back');
    if (tier >= 2) put('box', 'gold', side * .25, -.68, .66, .15, .065, .022, 'back');
  }
  if (tier === 3) mantle(put, 1.18, 1.12, true);
}

const kits: Record<UnitFamily, (put: Stamp, tier: number) => void> = {
  infantry, spear, ranged, gunpowder, cavalry, siege, villager, cart, support,
};

export function stampUnit(put: Stamp, family: UnitFamily, tier: number): void {
  if (tier > 0) kits[family](put, tier);
}
