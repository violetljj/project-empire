import type { FoleyVoices } from './foley-voices.js';

type Gesture = (v: FoleyVoices, t: number, pitch: number) => void;

const anvil: Gesture = (v, t, p) => {
  v.tone(t, 184 * p, .062, .066, 127 * p);
  v.tone(t, 786 * p, .255, .068);
  v.tone(t + .002, 1283 * p, .31, .037);
  v.friction(t, .026, 3820, 1420, .105);
};

const purse: Gesture = (v, t, p) => {
  v.friction(t, .17, 860, 2240, .115, 'bandpass', .029);
  for (const [offset, hz, level] of [[.041, 1438, .044], [.099, 1792, .033], [.151, 1318, .021]] as const) {
    v.tone(t + offset, hz * p, .129, level);
    v.tone(t + offset, hz * p * 2.36, .057, level * .33);
  }
};

const wedge: Gesture = (v, t, p) => {
  v.timber(t, 142 * p, .11);
  v.friction(t + .013, .08, 2460, 710, .12);
  v.timber(t + .096, 257 * p, .035);
};

const pick: Gesture = (v, t, p) => {
  v.tone(t, 338 * p, .085, .075, 286 * p);
  v.tone(t, 1579 * p, .194, .049);
  v.friction(t + .043, .135, 2580, 530, .141);
  v.tone(t + .113, 907 * p, .053, .016);
};

const wheel: Gesture = (v, t, p) => {
  v.timber(t, 93 * p, .073);
  v.friction(t + .016, .196, 390, 1120, .126, 'bandpass', .045);
  v.tone(t + .038, 228 * p, .109, .039, 319 * p);
  v.timber(t + .143, 128 * p, .045);
};

const mill: Gesture = (v, t, p) => {
  wheel(v, t, p);
  v.friction(t + .144, .151, 2560, 1180, .103, 'bandpass', .038);
};

const hoof: Gesture = (v, t, p) => {
  // First the softer heel meets earth, then the hollow shell catches a harder patch.
  v.tone(t, 138 * p, .081, .102, 71 * p);
  v.friction(t, .048, 1170, 270, .15, 'lowpass');
  v.timber(t + .082, 183 * p, .067);
  v.tone(t + .103, 1460 * p, .092, .014);
};

const blade: Gesture = (v, t, p) => {
  v.friction(t, .163, 1180, 3740, .118, 'bandpass', .046);
  v.tone(t + .078, 1040 * p, .153, .042, 1080 * p);
  v.tone(t + .083, 1637 * p, .104, .022);
};

const bow: Gesture = (v, t, p) => {
  v.friction(t, .068, 2160, 1220, .083, 'bandpass', .012);
  v.pluck(t + .042, 277 * p, .071, .247);
};

const chapel: Gesture = (v, t, p) => {
  v.tone(t, 315 * p, .333, .083);
  v.tone(t + .001, 637 * p, .296, .034);
  v.tone(t, 851 * p, .204, .022);
  v.friction(t, .035, 1710, 680, .047);
};

const gate: Gesture = (v, t, p) => {
  v.tone(t, 107 * p, .148, .097, 64 * p);
  v.friction(t, .13, 550, 210, .205, 'lowpass');
  v.horn(t + .032, 164.8 * p, .279, .071);
};

// IDs name the workshops whose data has only general "building" / "economic" tags.
// New regional variants inherit the sound of the workshop named by their tags.
const workshops: Readonly<Record<string, Gesture>> = {
  blacksmith: anvil, arsenal: anvil, steam_foundry: anvil,
  market: purse, guild_hall: purse, trade_post: purse, trade_waystation: purse, caravanserai_palace: purse,
  lumber_camp: wedge, mining_camp: pick, mill, granary: mill,
  stable: hoof, chapter_house: hoof, ovoo_pasture: hoof,
  barracks: blade, mead_hall: blade, archery_range: bow,
  monastery: chapel, religious: chapel, sun_pyramid: chapel,
  castle: gate, wonder: gate, town_center: gate, age_landmark: gate,
};

export function buildingFoley(v: FoleyVoices, t: number, p: number, id: string | undefined, tags: readonly string[]): void {
  const key = id && Object.hasOwn(workshops, id) ? id : tags.find(tag => Object.hasOwn(workshops, tag));
  if (key) workshops[key]!(v, t, p);
  else v.timber(t, 206 * p, .083);
}

export function unitFoley(v: FoleyVoices, t: number, p: number, tags: readonly string[], moving: boolean): void {
  // An order has a second, lighter footfall or tool movement in the same acoustic space.
  const pitch = p * (moving ? .91 : 1);
  if (tags.includes('siege') || tags.includes('trade')) {
    wheel(v, t, pitch);
    if (moving) v.timber(t + .187, 112 * p, .039);
  } else if (tags.includes('monk')) {
    chapel(v, t, pitch * 1.37);
    if (moving) v.tone(t + .091, 653 * p, .19, .027);
  } else if (tags.includes('cavalry') || tags.includes('camel')) {
    hoof(v, t, pitch);
    if (moving) v.tone(t + .182, 128 * p, .089, .066, 66 * p);
  } else if (tags.includes('archer')) {
    bow(v, t, pitch);
    if (moving) v.friction(t + .114, .084, 1490, 540, .075);
  } else if (tags.includes('villager')) {
    v.timber(t, 247 * pitch, .063);
    v.tone(t + .024, 815 * pitch, .112, .031);
    if (moving) v.timber(t + .116, 178 * p, .045);
  } else if (tags.includes('infantry') || tags.includes('military')) {
    v.friction(t, .074, 2930, 1020, .103);
    v.tone(t + .014, 389 * pitch, .126, .058);
    v.tone(t + .027, 974 * pitch, .086, .032);
    if (moving) v.timber(t + .115, 152 * p, .046);
  } else {
    v.pluck(t, 390 * pitch, .067, .236);
    if (moving) v.timber(t + .078, 261 * p, .044);
  }
}
