// Metres per second of the authored take before visual scaling, not the
// unit's simulation speed. Keep these in sync with vat/{stride,saddle}.rs
// and actors/motion/ride.rs. Measure vertex movement, not animation names.
const SADDLE = new Map([
  ['Knight', [2.79, 2.60]], ['Cavalier', [2.79, 2.60]], ['Paladin', [2.64, 2.60]],
  ['Scout', [2.90, 2.90]], ['Hussar', [3.24, 3.24]],
]);
const FOOT = new Map([
  ['Regent', 2.90], ['Friar', 1.44], ['Skirmisher', 1.92], ['Arbalest', 1.84],
  ['Pavise', 1.58], ['Gunner', 1.92], ['Petard', 2.24], ['Order', 2.10],
  ['Pioneer', 2.06], ['Repeater', 1.92], ['Warden', 1.84], ['Levy', 1.84],
  ['Civic', 1.84], ['Archer', 1.92], ['HeraldBow', 1.92],
]);

export function guardSpeed(rig, assetId, take, names) {
  const saddle = SADDLE.get(rig);
  if (saddle) return saddle[Number(take === 'charge')];
  if (assetId === 'v2_ward_official_east_asia' || assetId === 'v2_hospitaller_standard_east_asia') return 2.04;
  // A two-handed axe uses the pike's arms, not its planted-pike step.
  if (rig === 'Spear' || rig === 'HeraldPike') return names.has('brace') ? 2 : 1.92;
  const speed = FOOT.get(rig);
  if (speed === undefined) throw new Error('Unmeasured ground speed for rig ' + rig);
  return speed;
}

// Find the sole in a reference frame. Track the SAME vertex on consecutive
// frames: subtracting independent minima would count a leg swap as a step.
// The eight millimetre band excludes swing and toe-off. A median rejects
// heel rolls, boot trim and isolated bits of equipment near the floor.
export function checkGuardTravel(rig, meta, positions, scale) {
  const { assetId, vertices, atlas, frames, clips, bounds: { min } } = meta;
  const names = new Set(clips.map(c => c.name));
  const mounted = SADDLE.has(rig);
  if (mounted !== names.has('charge')) throw new Error('Mounted clock and takes disagree for ' + rig);
  // A prisoner's idle contacts are the knees, not the sandals.
  const stance = clips.find(c => c.name === (assetId === 'v2_captive' ? 'walk' : 'idle')).firstFrame;
  const row = atlas.width * 3;
  const soles = [];
  for (let v = 0; v < vertices; ++v) {
    const base = Math.floor(v / atlas.width) * row * frames + (v % atlas.width) * 3;
    const i = base + stance * row;
    if (min[1] + positions[i + 1] * scale[1] < .037 &&
        (mounted || Math.abs(min[0] + positions[i] * scale[0]) < .131)) soles.push(base);
  }
  for (const clip of clips) {
    if (!['walk', 'run', 'charge'].includes(clip.name)) continue;
    const seconds = clip.durationSeconds;
    const expected = guardSpeed(rig, assetId, clip.name, names);
    const intervals = clip.frameCount - 1;
    const rates = [];
    let contacts = 0;
    for (let f = 0; f < intervals; ++f) {
      const start = (clip.firstFrame + f) * row;
      const before = rates.length;
      for (const base of soles) {
        const i = base + start;
        const height = Math.max(positions[i + 1], positions[i + row + 1]) * scale[1] + min[1];
        if (height < .008) rates.push((positions[i + 2] - positions[i + row + 2]) * scale[2] * intervals / seconds);
      }
      if (before !== rates.length) ++contacts;
    }
    if (!rates.length || contacts * 2 < intervals) {
      throw new Error(`${assetId}/${clip.name}: insufficient ground contact (${contacts}/${intervals})`);
    }
    rates.sort((a, b) => a - b);
    const median = (rates[(rates.length - 1) >> 1] + rates[rates.length >> 1]) / 2;
    if (!(Math.abs(median / expected - 1) < .015)) {
      throw new Error(`${assetId}/${clip.name}: sole speed ${median.toFixed(3)}, client clock ${expected}`);
    }
  }
}
