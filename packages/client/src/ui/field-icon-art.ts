// Stamped brass and steel for the field console. The lit face is always upper left.
// Solid facets keep the marks crisp at tab size and need no per-instance SVG IDs.
const edge = '#514338', brass = '#c9a570', light = '#f1d9a5', bronze = '#997548';
const iron = '#8c9e9e', silver = '#d0d9cb', dark = '#48575a';

export function stamp(art: string): string {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" stroke-linejoin="round" stroke-linecap="round"><g fill="${brass}" stroke="${edge}" stroke-width="1.05">${art}</g></svg>`;
}

function face(d: string, fill: string): string {
  return `<path fill="${fill}" stroke="none" d="${d}"/>`;
}

function incision(d: string, ink: string, width = 1.6): string {
  return `<path fill="none" stroke="${ink}" stroke-width="${width}" d="${d}"/>`;
}

const blade = `<path fill="${iron}" d="M8 20 23 5l6-2-2 7-15 15z"/>` +
  face('M9 20 24 6l4-2-16 19z', silver) +
  `<path d="m6 17 10 9-2 2-4-3-5 5-3-3 5-5-3-3z"/>` + incision('m6 19 7 6', light, 1.25);
const shield = `<path d="m4 7 12-5 12 5-1 10q-2 7-11 13Q6 24 5 18z"/>` +
  `<path fill="${iron}" d="m7 9 9-4 9 4-1 9q-2 5-8 9-7-5-8-10z"/>` +
  face('m8 9 8-3v19q-5-4-7-9z', silver) + incision('m5.5 7.8 10-4.2', light, 1.25);
const openBook = `<path fill="${bronze}" d="m2 6 13-2 2 2 11-2 2 2v21l-12 1-2 2-3-2-11 1z"/>` +
  face('M4 7q7-2 11 0v17q-5-2-11 0z', '#d5bd8e') +
  face('M17 7q5-3 10-2v17q-5 0-10 3z', '#e9d4a4') + incision('m6 11 6-.4m7 .4 5-1m-18 6 6-.3', bronze, 1.3);
const militaryStandard = `<path d="m4 3 3-2 2 2-1 4v23H4V7z"/>` +
  face('M5 7h1.5v21H5z', light) + `<path fill="#a9654e" d="M8 5q5-3 11 0t11 0l-4 6 4 5q-5 3-11 0t-11 1z"/>` +
  face('M9 6q4-2 9 .1l-.6 2.4Q12 7 9 9z', '#e3b982') +
  incision('M10 14q4-1.5 8 .4', brass, 1.25);
const techBranches = incision('M7 9v6h18V9M16 15v9', bronze, 4) +
  incision('M7 9v5h18V9M16 15v7', light, 2.3) +
  `<path fill="${iron}" d="m2 3 8-.6 1 7-8 .6zm20 0 8-.4.4 7-8 .4z"/>` +
  face('m3 4 5.7-.4.1 2-5.8.4zm20 .1 5.8-.4v2l-5.8.4z', silver) +
  `<path d="m10 22 6-3 6 3v6l-6 3-6-3z"/>` + face('m11.2 22.5 4.8-2.4 4.7 2.4-4.7 2.3z', light);
const house = `<path fill="${brass}" d="m6 15 11-8 10 8v12H6z"/>` +
  face('m17 10 9 6v10h-9z', bronze) + face('M13 19h5v8h-5z', dark) +
  `<path fill="${iron}" d="m2 15 13-12 3-.5 13 11-4 3L16 8 5 18z"/>` +
  face('m3 15 13-11 1 3L5 17z', silver);
const tower = `<path fill="${iron}" d="M4 4h5v5h4V4h6v5h4V4h5v12l-3 3v9H7v-9l-3-3z"/>` +
  face('M5.5 5.5h2v5H14v-5h3v7H6zM8 17h7v10H9z', silver) +
  `<path d="M5 13h22v3H5z"/>` + face('M14 28v-6q2-4 5-1v7z', dark);
const horn = `<path fill="${brass}" d="m2 12 6-1q5-1 12-8l4 20q-9-4-17-5l-4 1z"/>` +
  face('m4 12.5 4-1q5-1 11-7l.8 4.5q-5 5-12 6l-3 .4z', light) +
  `<path fill="${bronze}" d="m19 3 3-1 4 21-3 1z"/>` + incision('m7 19 3 6 3-1-2-5', brass, 2);
const cog = `<path d="m13 2 6 0 1 4 3 1 3-2 4 5-3 3 .4 3 3.6 2-2 6-4-1-3 2-1 4h-6l-1-4-3-1-4 2-3-5 3-3v-3l-4-2 2-6 4 .5 3-2z"/>` +
  `<circle cx="16" cy="16" r="7" fill="${iron}"/><circle cx="16" cy="16" r="3.6" fill="${dark}"/>` + incision('M9.5 14q1-4.5 6-5.4', light, 1.6);
const stop = `<path fill="${bronze}" d="m10 2 12 .2 8 8v12l-8 8H10l-8-8V10z"/>` +
  face('M10.5 3.4h11L28.4 11l-2.5.8-6-6h-8.4l-6 6-2.4-.8z', light) +
  `<path d="M9 10h14v13H9z"/>` + face('M10 11h11l-2 2h-7v8l-2 1z', light);
const target = `<circle cx="16" cy="16" r="11.5" fill="${brass}"/><circle cx="16" cy="16" r="8.4" fill="${dark}"/>` +
  `<circle cx="16" cy="16" r="3.2" fill="${silver}"/>` + incision('M6.2 13q1.5-6 8-7.2', light) +
  incision('M16 3v5m0 16v5M3 16h5m16 0h5', brass, 2);

function rankMarker(x: number, y: number, scattered: boolean): string {
  const body = scattered ? 'm0 0 4-4 4 4-4 5z' : 'M0 0h7v9l-3.5 2L0 9z';
  const facet = scattered ? 'm1 0 3-3v7z' : 'M1 1h2.5v8.3L1 8z';
  return `<g transform="translate(${x} ${y})"><path d="${body}"/>${face(facet, light)}</g>`;
}

export const fieldIcons = {
  stop: stamp(stop),
  attackMove: stamp(`<path fill="${iron}" d="m3 25 13-14-5-2 17-6-5 18-2-5L7 30z"/>` +
    face('m4.5 25.5 13.2-14.4-3.5-1.2 12-5.6L6.5 27z', silver) +
    face('m19 13 7-8.5-3.4 12.7-1-3.8z', brass) + incision('m3 19 6-6', brass, 2.4)),
  attackGround: stamp(`<ellipse cx="18.7" cy="25" rx="12" ry="4.6" fill="${bronze}"/>` +
    `<ellipse cx="18.7" cy="24.6" rx="8.8" ry="2.6" fill="${dark}"/>` +
    incision('M8 23.9q1.4-1.6 5-2.4m9.8 1 2.6-4m.5 5.6 3.3-1.7', light, 1.8) +
    `<path fill="${iron}" d="M3 4 7 2l6 3-2 2 8 10 2 7-6-4L7.5 9 5 10z"/>` +
    face('M4.8 4.3 7 3l3.7 1.8-2.2 2.3 9.3 12.6-3.1-2.5z', silver)),
  formationBox: stamp([3, 12.5, 22].map(x => rankMarker(x, 4.5, false) + rankMarker(x, 17, false)).join('')),
  formationStaggered: stamp(([[2,7],[22,7],[12,16],[2,25],[22,25]] as const).map(([x, y]) => rankMarker(x, y, true)).join('')),
  formationFlank: stamp(`<path d="M16 29Q3 23 3 13v-2H0l5-9 6 9H7v3q0 6 9 11 9-5 9-11v-3h-4l6-9 5 9h-3v2q0 10-13 16z"/>` +
    face('M2 10 5 4v6H4v4q0 5 4 9-5-3-5-10v-3zm20 0 5-6v6h-1v5q0 6-6 10 4-6 4-11v-4z', light)),
  ecoTab: stamp(house), techTab: stamp(openBook), milTab: stamp(militaryStandard), shield: stamp(shield), stopTab: stamp(stop),
  policy: stamp(`<path fill="#d6bb88" d="M5 3h18q3 0 3 3v15l-5 4H7q-3 0-3-3V6z"/>` +
    face('M6 4.3h15l-1 3H6z', '#f3deb2') + incision('M8 10h11m-11 4h8', bronze, 1.7) +
    `<path d="m20 20-2 10 4-2 2.5 2 1-11z"/><circle cx="22" cy="19" r="6.1" fill="#a5644e"/>` +
    incision('m19 18 2.2-2.1 3.1.5', '#e4bb83', 1.5)),
  diplomacy: stamp(`<path fill="${iron}" d="m.7 13 6-8 6.1 3-5.3 11.3z"/><path fill="${brass}" d="m31.3 12-5.5-7.6-6.2 2.8 5.3 12z"/>` +
    face('m2.3 12.8 4.7-6.1 2.2 1.1-5.3 7.5z', silver) + face('m23.4 7.7 2.1-1.3 4.3 6.1-2 2z', light) +
    `<path fill="#cf9c70" d="m6.6 17.8 4.5-9.1 5.2.7 8.9 8q2.2 2.2-.4 3.4l-1.4.2q.2 2.3-2.6 2.7-.3 2-3.4 1.9-.8 2-3 .6l-6.9-5.3z"/>` +
    `<path fill="#dfbb85" d="m20.5 7.7 4.8 9.8-2 .4-6.8-5.2-3.1 2.6q-2.4 1.6-3.5-.5-.4-.8.4-2l4.4-4.5z"/>` +
    incision('m14.4 20.6 3 2.6m.3-5.4 3.8 3.1', bronze, 1.3)),
  home: stamp(tower), techTree: stamp(techBranches), statAtk: stamp(blade), statRange: stamp(target),
  pierceShield: stamp(`<g transform="translate(-.8 6) scale(.81)">${shield}</g>` +
    `<path fill="${dark}" d="m12 22 2-8 2 2 7-8-.1-3.6 5-3 .3 4 3.2.4-3.7 4.7-3.2-.4-7.6 8.7 2.5 1.4z"/>` +
    face('m13.9 20.5 1-4.5 1.4 1.1 8.2-9.5.2-2 2.6-2.1.1 3-2.2 1.8-8.5 10-1-1z', silver)),
  speed: stamp(`<path fill="#b78c64" d="m6 3 14 .4-.7 4.1-2 7.8 3.7 4.5 7 .9q4.3 1.5 2.8 6.3l-4 2H4l-1.1-5L6.2 19l1.3-10z"/>` +
    face('M8 4.4h10l-.6 3.4-9 .1z', light) + face('m8.5 9.1 4.7-.1-1.9 9.3L6.5 22l.5-3.2z', '#d3ae7f') +
    `<path fill="${dark}" d="M3.3 24q9.7 1.3 13.7 1.4 8 .8 13.8-2.2l.1 3.4-4.2 2.4h-22z"/>` +
    incision('m4.5 24.7 11.7 1m2.8-7.7 2.6-2.1', light, 1.5)),
  carry: stamp(`<path fill="#b58b63" d="m9 3 7 2 7-2-3 7q10 9 9 16-4 5-14 4-15 1-12-9 2-8 9-11z"/>` +
    face('m7 17 6-6 2 .3q-6 11-4 16-8 0-6-5z', '#dfbf87') + incision('m10 10 11 1.5', brass, 2.3)),
  pop: stamp(`<path fill="${iron}" d="M3 21Q2 6 15 4q14 0 14 17l-3 1-2 7-5-5H12l-5 5-2-7z"/>` +
    face('M5 17Q6 7 15 5l-2 12z', silver) + `<path d="m4 17 12-2 13 3-1 3-10-2-1 6-3-2-.5-4-9 1z"/>`),
  soundOn: stamp(horn + incision('M26 7q3 3 2.6 6M28 4q4 4 3.4 10', silver, 1.5)),
  soundOff: stamp(horn + incision('M26 3 7 27', dark, 4.4) + incision('M26 3 7 27', '#e09f86', 2.5)),
  pause: stamp(`<path d="M6 4h7v24H6zM19 4h7v24h-7z"/>` + face('M7 5h4v20l-4 2zm13 0h4v20l-4 2z',light)),
  helpBar: stamp(`<path fill="${iron}" d="m7 11 1-5q7-6 15-2 6 4 3 11-1 2-7 6l-1 3h-6l.4-5q1-3 6-6 4-3 2-5-4-3-7 1l-.7 3z"/>` +
    face('m8.5 9 1-2.2q5.4-5.2 12-2.2-8-1.3-10 5.3z', silver) + `<path d="m12 26 6-.5.3 5.2-6.2.2z"/>`),
  lobbyBar: stamp(`<path fill="${brass}" d="M2 3 8 5l17 18 4 4-3 3-5-5L4 9z"/>` + blade),
  gearBar: stamp(cog),
  boltSmall: stamp(`<path d="m19 1-15 18h9l-2 12 17-20h-9z"/>` + face('m18 4-11 13h8L13 26l7-13h-5z',light)),
  compass: stamp(`<circle cx="16" cy="16" r="13" fill="${bronze}"/><circle cx="16" cy="16" r="10.5" fill="${dark}"/>` +
    face('m22 7-3 12-10 6 5-12z',silver) + face('m22 7-3 12-4-4z',light) + incision('M4.5 12Q7 5 14 4',light)),
  dice: stamp(`<path fill="${brass}" d="m3 8 12-6 14 6v16l-13 6-13-6z"/>` +
    face('m4.5 8.4 10.5-5 11.7 5L16 13.6z',light) + face('m17 15 10.5-5v13L17 28z',bronze) +
    `<g fill="${dark}" stroke="none"><ellipse cx="15.5" cy="8.3" rx="2.3" ry="1.3"/><circle cx="8" cy="14" r="1.6"/><circle cx="12" cy="22" r="1.6"/><circle cx="20" cy="22" r="1.4"/><circle cx="25" cy="14" r="1.4"/></g>`),
  close: stamp(`<path fill="${iron}" d="m5 8 3-3 8 8 8-8 3 3-8 8 8 8-3 3-8-8-8 8-3-3 8-8z"/>` +
    face('m6 8 2-2 8 8-1.5 2zm11 6 7-8 1 .8-7.5 8.4zM6 24l8-8 1.1 1-8.2 8z',silver)),
  palette: stamp(`<path fill="${brass}" d="M4 16Q5 3 18 3q10 1 12 11 1 6-7 7-4 0-4 3 1 5-4 6Q2 29 4 16z"/>` +
    face('M5 15Q7 3.5 18 4.5q6 .8 9 5Q15 3 7 13z',light) +
    `<circle cx="10" cy="13" r="2.5" fill="#9ea9a0"/><circle cx="17" cy="9" r="2.4" fill="#b16f54"/><circle cx="23" cy="13" r="2.3" fill="#718c80"/><ellipse cx="13" cy="22" rx="2.2" ry="3.2" fill="${dark}"/>`),
};
