// Small engraved frontispieces beside the map names. Deliberately not tactical
// previews: only the host knows the actual layout of the generated battlefield.
const fir = (x, y, h) => `
  <g transform="translate(${x} ${y}) scale(${h / 40})">
    <path d="M0 0v-38m-4 8 4-9 4 9-3-1 5 9-4-2 7 10-5-2 7 10-11-3-11 3 7-10-5 2 7-10-4 2 5-9Z"/>
    <path d="m1-28 3 5m-3 1 5 7m-5 0 6 7M-4-13l3-2"/>
  </g>`;

const mountain = `
  <path d="M7 63 34 46l5 2 15-13 9 3 27-23 6 5 5-1 13 12 12 8 18 16m-84-18L35 59m43-32 12-12-5 15-5 1-12 18m26-28 2 13 14 6 10 13m-18-30 15 17m-13-9 27 22M88 32l-8 16m-1-11-8 14m-3-10-14 15m3-17L43 56"/>
  <path d="m123 38 16-12 6 1 17-12 14 14 5-1 28 23m-47-34-4 13-8 7-8 13m20-27 6 13 15 10m-36-17-8 7-2 5m21-8-9 11m38-11 14 14" opacity=".65"/>`;

const pass = `
  <path d="M4 71Q27 73 61 58t62 2m-10-3 25-6 16 3q40-5 78 14M24 79q32-10 62-8t36-12m-65 25 23-7 15-1m44-17c-22 11 40 4 49 21m-65-15 18 7-13 5 42 7m5-21 26 9m-7-11 24 10"/>
  ${[[31,70,20],[49,64,27],[58,63,18],[78,61,31],[70,68,19],[89,62,15],
     [151,61,18],[164,62,36],[178,59,28],[191,65,42],[205,68,23],[221,69,16]].map(p=>fir(...p)).join('')}`;

const river = `
  <path d="M9 49q40 5 56 0l21-2m87-1 21 4 35-1M26 54l39 2m125-1 26 2M63 63l-43 3m13 3h27m-10 4h30m17-15h25m-11 4h18m-25 6h13m22 0h32m-18-5h17m26-4h24m-40 12h28M61 78h67m-22 4h55m-14-7h28"/>
  <path d="M37 47c40-2 35-14 84-14s46 14 82 14m-148 2c32-3 28-11 66-11s41 9 67 11m-27-3q14 1 16 15h10l-2-12m-24 4q7 1 7 8h-12c0-23-70-23-70 0H74q0-8 7-9l-1-6q-12 3-16 15h-8l1-12"/>
  <path d="M81 61c0-27 80-27 80 0m-73-17 5 6m-1-8 5 6m5-8 3 5m8-7 1 6m8-7v6m9-5-1 6m10-4-3 6m13-4-3 5m8-2-4 5M75 39v-9h5v8m83 1v-9h5v10M71 30l7-6 6 6H71m89 0 6-6 6 6h-12"/> ${fir(29,49,27)}${fir(42,47,17)}${fir(204,48,27)}${fir(215,48,18)}`;

const basin = `
  <path d="M9 57l20-9 15-1 8-10 14 2 24-17 11 6 27-15 11 10 9 2 32 22 12-1 11 6 25 5M91 25 79 41l7-5m27-10 14-12-8 16-12 10m24-20 13 17m-1-12 18 21m-22-15 8 11m-30-11-9 12"/>
  <path d="M6 62h34l18-7h15l11-7q29-12 64-2l18 9 21 6 45 1M49 62l26-3 18-8 22-3 20 3 20 9h19l19 6-31 3-25-2-10-8-18-3-30 8-21 2-18 9m24-6 22-1 18-5 17 1 9 5 13 2 65 4M33 80l44-6 19 1 18-5 23 6 41 4m-95 1 25-5 23 4"/>
  <path d="M32 57V43h5v5h5v-5h6v11m-13 4v-5h3v5m152-1V37h5v6h6v-6h5v20m-10-2v-6h4v7"/>`;

const meadow = `
  <path d="M5 53c22-3 41-19 74-15s42 9 63 5 45-15 87 5M6 61c38-12 67-10 108 2s60-20 117-5M20 67q36-12 73-3m-37 2q34 0 59 8m-31-5 38-3 40-11 27 1m-44 7 31-3 41 5m-99 12 39-10 47 5m-80 10 36-10 27 3"/>
  <path d="M58 55V39q17-19 34 1v17m-39-16 15-12h14l15 12m-41 0h39M69 55V45h10v11M68 29v-6h13v6m26 33V50q14-14 28 0v8m-32-8 13-9h10l13 9h-36m13 11v-8h6v7"/>
  <path d="M39 78q-4-15-17-22m17 22q0-27-7-35m8 34q7-20 11-18m-8 16 11-6m139-15q4-10 3-26m-1 28q5-15 11-19m-8 19 12-9m-15 11-7-15"/>`;

export function landscape(id) {
  const scenes = { blackwood_pass: mountain + pass, twin_river_crossings: river,
    golden_basin_highlands: basin, grass_sea: meadow };
  return `<svg viewBox="0 0 238 89" fill="none" stroke="currentColor" stroke-width="1.15"
      stroke-linejoin="round" stroke-linecap="round">
    <g opacity=".72"><path d="M20 29h33l8-3h6M151 25h58m-12-4h23M24 21h19m87 0h18M8 76h19m176 3h21"/>
      <path d="M105 13q5-2 8 3 3-5 9-5m10-3q4 0 5 3 3-4 7-3"/></g>
    ${Object.hasOwn(scenes,id) ? scenes[id] : mountain}
  </svg>`;
}

// Both tail seams and gilt corner knots are sewn on the same continuous
// bit of cloth. The stitches follow the same five points as its CSS cut.
export const brocade = `<svg class="brocade" viewBox="0 0 200 460" preserveAspectRatio="none"
    stroke="currentColor" fill="none" aria-hidden="true">
  <path d="M6 13H194V450L100 414 6 450Z" stroke-width="1.4"/>
  <path d="M10 15H190V443L100 409 10 443Z" stroke-dasharray="1 3"/>
  <path d="M13 16 33 16 13 36ZM187 16H167L187 36ZM13 433L13 408 27 425ZM187 433V408L173 425Z"/>
  <path d="M9 412 15 418 21 412 15 406ZM191 412 185 418 179 412 185 406ZM92 399 100 392 108 399 100 407Z"/>
  <path d="M30 421 80 402H89M170 421 120 402H111"/>
</svg>`;

// A blind impression in the tablecloth. Adjacent survey lines follow the
// same ridge, with local spacing widening near the saddle.
export function chart() {
  const ridges = [
    'M-140 505C66 470 78 660 238 594S330 457 519 507 674 328 796 394 955 236 1112 300 1282 96 1512 216',
    'M-80 450C44 335 140 494 156 341S257 255 274 137 469 143 502 33 660 43 692 -182',
    'M705 904C708 730 847 829 861 713S971 632 1031 582 1049 451 1156 445 1292 303 1487 375',
  ];
  const folds = ridges.map((d, k) => Array.from({ length: 24 }, (_, i) => {
    const x = k ? i * 7 : -i * 4;
    const y = i * (k ? 5 : 8) + Math.sin(i * .5) * 3;
    return `<path d="${d}" transform="translate(${x} ${y.toFixed(1)})" stroke-width="${i % 6 ? .84 : 1.6}"/>`;
  }).join('')).join('');
  return `<svg class="chart" viewBox="0 0 1440 900" fill="none" stroke="currentColor" preserveAspectRatio="xMidYMid slice">${folds}</svg>`;
}
